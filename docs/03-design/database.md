---
id: DOC-DATABASE
title: Database Design
version: 0.4
status: draft
owner: team
last_updated: 2026-12-23
---

# Database Design

## Database
PostgreSQL 18 in the local Docker Compose container (SQLAlchemy 2.x typed `Mapped[...]` + Alembic in `backend/alembic/`). The hosted setup later uses Supabase Postgres.

## Precision, Timezones & Relationship Loading (D1)
- **Price OHLC** (`price_bars.open`, `high`, `low`, `close`): `NUMERIC(28, 8)` since migration `0013` (`Decimal`, never `float`); fit is validated before insert so the database never silently rounds.
- **Metrics & peer statistics** (`metric_results.value`, `peer_comparisons.peer_median`/`peer_min`/`peer_max`): `NUMERIC(38, 12)` since migration `0013`. The producing module quantizes deterministically (ROUND_HALF_UP, 12 fractional digits) before building the result and its Evidence, so displayed value = evidence result = stored value; persistence validates exact fit and fails closed for direct callers. This replaces `NUMERIC(20, 6)`, which silently rounded 28-digit computed Decimals and drifted from evidence. M6/M7 still compare at legacy 6-digit precision only as a tolerance for pre-0013 rows.
- **Volume:** `BIGINT` non-negative integer.
- **Timestamps:** All `datetime` columns use `DateTime(timezone=True)` storing UTC.
- **ORM loading behavior:** Relationships use `lazy="raise"` to prevent hidden N+1 queries.
- **Immutability:** ORM `before_update` **and** `before_delete` guards cover statements, snapshots, evidence, metrics, risk findings, peer comparisons, reports, assistant history and filing-event rows. On Postgres, migration `0013` adds triggers blocking UPDATE/DELETE on those evidence-bearing tables unless the transaction sets `aidss.immutable_bypass = 'on'` via `SET LOCAL` (see `app.core.db.allow_immutable_mutation`; used by account deletion and empty-8-K pruning, and available for migration/recovery). The two referential `SET NULL` actions (snapshot user, statement supersedes) are allowed when nothing else changes. SQLite has no trigger in `0013`; ORM guards cover application writes there. **Postgres execution of `0013` was not verified in the RM-04 environment (no Docker/Postgres binaries); verify on disposable Postgres 18 before release — SQLite results do not claim Postgres safety.**

## Implemented Tables (M11 — `0001_m11_accounts.py`)
- **`users`**: `id` (PK), `name`, `email` (UNIQUE), `password_hash` (Argon2id), `role` (`User` | `Admin`), `bio`, `language_preference` (`en` | `ur`), `email_verified`, `is_active` (D3 — flag for SRS table update), `failed_login_count`, `locked_until`, `created_at`.
- **`user_sessions`**: `id` (PK), `token_hash` (SHA-256, UNIQUE), `user_id` (FK → `users.id` ON DELETE CASCADE), `expires_at`, `revoked_at`, `created_at`.
- **`one_time_tokens`**: `id` (PK), `token_hash` (SHA-256, UNIQUE), `user_id` (FK → `users.id` ON DELETE CASCADE), `purpose` (`password_reset` | `email_verify`, CHECK-enforced since `0013`), `expires_at`, `used_at`, `created_at`.
- **`login_audit`**: `id` (PK), `user_id` (indexed, retained on account deletion with no personal data), `event`, `time`, `result`. API-key issue/revoke are recorded here (`api_key_create` / `api_key_revoke`, no key material).
- **`api_keys`** (migration `0010_m11_api_keys`, FR-22.4): `id` (PK), `user_id` (FK → `users.id` ON DELETE CASCADE, indexed), `name` (user label), `key_prefix` (short display prefix, cannot authenticate), `key_hash` (SHA-256, UNIQUE — the plaintext is shown once at creation and never stored or logged), `created_at`, `last_used_at` (refreshed at most every 5 minutes), `revoked_at` (null while active). Downgrading past `0010` drops the table and revokes every key.

## Implemented Tables (Step 1 / M2 — `0002_m2_canonical_model.py`)
- **`markets`**: `code` (PK), `name`, `currency`, `created_at`.
- **`exchanges`**: `mic` (PK), `name`, `market_code` (FK → `markets.code`), `created_at`.
- **`companies`**: `id` (PK), `name`, `sector`, `market_code` (FK → `markets.code`), `fiscal_year_end_month` (`1..12`), `external_ids` (JSON), `created_at`.
- **`instruments`**: `id` (PK), `company_id` (FK → `companies.id`), `ticker`, `exchange_mic` (FK → `exchanges.mic`), `currency`, `created_at`; `UNIQUE(ticker, exchange_mic)`.
- **`financial_statements`**: `id` (PK), `company_id` (FK → `companies.id`), `filing_type`, `period_end`, `period_type`, `currency`, `provider`, `filing_reference`, `filed_at`, `items` (JSON Decimal strings), `item_sources` (JSON, nullable, migration `0007_statement_item_sources`: exact XBRL concept per canonical item, e.g. `us-gaap:GrossProfit`; NULL on pre-0007 rows = provenance unknown), `item_durations` (JSON, nullable, migration `0014_rm06_item_durations`: per-item duration kind/start/end/derivation, RM-06; NULL on legacy rows = duration unknown, never assumed standalone; downgrade refuses while any row carries durations), `created_at`; `filing_family` (`10-K`/`10-Q`/`8-K`; amendments map to their family), `period_start`/`acceptance_at`/`retrieved_at` (nullable explicit provenance — NULL means the source did not state it, never fabricated), `version` (≥1), `supersedes_id` (self-FK ON DELETE SET NULL), `created_at`; `UNIQUE(company_id, filing_family, period_type, period_end, provider, version)`. Restatements/amendments insert a new versioned row; identical re-ingest is idempotent; history is never overwritten.
- **`price_bars`**: `id` (PK), `instrument_id` (FK → `instruments.id`), `company_id` (FK → `companies.id`), `trade_date`, `currency`, `open`/`high`/`low`/`close` (`NUMERIC(28, 8)`), `volume` (`BIGINT`), `provider`, `adjustment` (basis vocabulary CHECK), `retrieved_at`, `version` (≥1 correction counter), `created_at`; `UNIQUE(instrument_id, trade_date, provider, adjustment)` plus an OHLC-envelope CHECK. A provider correction updates the same identity row and bumps `version`, dropping its validation status; prior bar values are not retained row-wise (snapshot evidence retains displayed figures).
- **`analysis_snapshots`**: `id` (PK), `company_id` (FK → `companies.id`), `created_by_user_id` (FK → `users.id` ON DELETE SET NULL since `0013`; account deletion retains snapshots/evidence with ownership nulled; composite indexes `(company_id, created_at DESC, id DESC)` and `(created_by_user_id, created_at DESC)`), `schema_version`, `contract_version`, `created_at` (immutable).
- **`evidence_records`**: `id` (PK), `snapshot_id` (FK → `analysis_snapshots.id`), `source` (≤1000), `filing_or_field` (≤1000), `formula`, `inputs` (JSON), `timestamp`, `version` (≤256), `result`, `output_label`, `contract_version`, `created_at` (immutable). Widths aligned to the Evidence contract by migration `0011`; over-limit values fail explicitly before insert. Index `(snapshot_id, output_label)`.
- **`metric_results`**: `id` (PK), `snapshot_id` (FK → `analysis_snapshots.id`), `company_id` (FK → `companies.id`), `evidence_id` (FK → `evidence_records.id`), `metric_id`, `name`, `period_end`, `status`, `value` (`NUMERIC(38, 12)` nullable), `unit`, `reason`, `version`, `period_type` (`annual`|`quarterly`|NULL legacy-unknown, migration `0012`), `duration_kind` (`annual`|`quarterly`|`cumulative`|`point_in_time`|NULL, migration `0013`), `created_at` (immutable); `UNIQUE(snapshot_id, metric_id, period_end, period_type, duration_kind, version)`. Trends never mix period types/durations; ambiguous legacy rows stay NULL (unknown is never assumed annual) and never trend against known rows.
- **`risk_findings`**: `id` (PK), `snapshot_id` (FK → `analysis_snapshots.id`), `company_id` (FK → `companies.id`), `evidence_id` (FK → `evidence_records.id`), `rule_id`, `name`, `period_end`, `label`, `triggered`, `threshold_version`, `affected_periods` (JSON), `threshold_distances` (JSON, nullable — T10A per-leg distance entries, migration `0009_threshold_distances`; NULL on pre-T10A rows, never back-filled), `reason`, `period_type` (nullable, `0013`), `created_at`; `UNIQUE(snapshot_id, rule_id, period_end, period_type, threshold_version)`, index `(snapshot_id, rule_id)`.
- **`peer_comparisons`**: `id` (PK), `snapshot_id` (FK → `analysis_snapshots.id`), `target_company_id` (FK → `companies.id`), `evidence_id` (FK → `evidence_records.id`), `metric_id`, `name`, `target_position`, `peer_median`/`peer_min`/`peer_max` (`NUMERIC(38, 12)` nullable), `status`, `reason`, `fiscal_year_mismatch_flagged`, `peer_company_ids` (JSON), `peer_values` (JSON), `created_at`; `UNIQUE(snapshot_id, target_company_id, metric_id)`, index `(snapshot_id, metric_id)`.

## Implemented Tables (Step 8 / M6 — `0004_m6_reports.py`)
- **`reports`**: `id` (PK, = report id = snapshot id, FK → `analysis_snapshots.id`), `company_id` (FK → `companies.id`), `report_json` (JSON: the assembled `CompanyReport`, Decimals stored as strings), `created_at` (immutable).

## Implemented Tables (Step 10 / M8 — `0005_m8_assistant_history.py`)
- **`assistant_history`**: `id` (PK), `user_id` (FK → `users.id` ON DELETE CASCADE), `company_id` (FK → `companies.id` ON DELETE CASCADE), `question`, `input_method` (`typed` | `spoken`), `language` (`en` | `ur`), `answer_json` (JSON: the full `VerifiedExplanation`, Decimals as strings), `created_at` (immutable, append-only).

## Implemented Tables (Night T5 / M1 — `0008_filing_event_evidence.py`)
- **`filing_event_checks`**: `id` (PK), `company_id` (FK → `companies.id` ON DELETE CASCADE), `observation_id` (`OBS-001`), `observation_version` (config version), `status` (`events_found` | `none_found` | `not_available`, CHECK-enforced since `0013`), `checked_from`/`checked_to` (DATE, null only for `not_available`), `checked_at` (UTC, nullable), `source` (`SEC_EDGAR`), `created_at` (immutable, append-only — one row per ingestion feed check).
- **`filing_events`**: `id` (PK), `check_id` (FK → `filing_event_checks.id` ON DELETE CASCADE), `company_id` (FK → `companies.id` ON DELETE CASCADE), `kind` (`late_filing_notice` | `auditor_change` | `non_reliance_restatement`), `form`, `item` (`4.01`/`4.02`, null for NT forms), `filing_date`, `report_date` (nullable), `accession_number`, `filing_url` (SEC Archives link), `source`, `created_at`; unique (`check_id`, `accession_number`, `kind`); kind/item pairing CHECK (`late_filing_notice`/NULL, `auditor_change`/`4.01`, `non_reliance_restatement`/`4.02`) and index `(company_id, filing_date DESC)` since `0013`. Feed fields only; no score column exists by design.

## Persistence Flows (Step 3 / M1 Ingestion)
- M1 (`m1_acquisition/repository.py`) persists ingested data idempotently into `markets`, `exchanges`, `companies`, `instruments`, `financial_statements`, and `price_bars` via SQLAlchemy Core table reflection (respecting `import-linter` direction `m2 -> m1`).
- Re-running identical ingestion creates zero duplicate rows. A changed/restated filing for the same lineage `(company_id, filing_family, period_type, period_end, provider)` inserts `version = max+1` with `supersedes_id` pointing at the prior latest; cutoff selection returns the latest version filed at or before the cutoff (no future leakage). Price identity is `(instrument_id, trade_date, provider, adjustment)`; different provider/basis/instrument bars are legitimate, not duplicates.

> **Step 4 / M2 validation outcome persistence (`0003_m2_validation_outcomes`):** Adds `validation_runs` (stored serialized `DataQualityReport` history per company) and `record_validation_statuses` (fail-closed `is_valid` status keyed by `(record_type, record_id)`). Canonical source rows (`companies`, `instruments`, `financial_statements`, `price_bars`) are never mutated during validation.

> **Step 8 / M6 report persistence (`0004_m6_reports`):** Adds `reports` (one immutable row per report run: `id` = report id = snapshot id, `company_id`, `report_json`, `created_at`). A report is pure assembly from the latest persisted M3/M4/M5/M2 runs; a second run writes new rows under a new snapshot id, never an edit. Read-back selects the latest snapshot holding report rows (EXISTS pattern).

> **Step 10 / M8 assistant history (`0005_m8_assistant_history`):** Adds `assistant_history` (one immutable, append-only row per ask: `user_id` FK → `users.id` ON DELETE CASCADE, `company_id` FK → `companies.id` ON DELETE CASCADE, `question`, `input_method`, `language`, `answer_json` holding the full `VerifiedExplanation` with Decimals as strings, `created_at`). History rows are keyed by user, not by snapshot, so the snapshot EXISTS read-back pattern does not apply here; an interleave regression test proves other modules' snapshot writes never affect the history listing.

> **Human verification note (still owed):** Visual field-list cross-check against binary Fig 3.6 (class diagram) and Fig 3.7 (ERD) in the external Google Drive SRS Word file (`15OKkJGtAsU7qRi57VGucTQ4caPXgLFOz`) has not happened yet. It was originally a gate before Step 3, but Step 3 (and Steps 4–5) already built on these tables, so the check is now overdue rather than a gate — do it next and record the result in `STATUS.md`.


## RM-04 integrity migration (`0013_rm04_integrity_versioning`, 2026-12-23)

- Preflight checks fail the upgrade closed with counts when existing data would violate a new constraint (orphan snapshot users, duplicate peer groups, OHLC-envelope violations, unknown basis/token-purpose/filing-event vocabularies, price version < 1). Nothing is deleted or rewritten to make the migration pass.
- Downgrade refuses any step that would lose versioned/amended statements, supersession links, date provenance, duration/period-type values, precision beyond the old scale, or collide multi-basis price bars on the old unique key.
- Verified on SQLite only in the RM-04 environment: fresh upgrade to head, upgrade from `0010` with representative data, ambiguous metric backfill staying NULL, clean downgrade/re-upgrade, preflight-blocker and downgrade-refusal paths. Postgres trigger/FK/varchar/Numeric behaviour remains **unverified** until run on disposable Postgres 18.
