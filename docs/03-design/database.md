---
id: DOC-DATABASE
title: Database Design
version: 0.3
status: draft
owner: team
last_updated: 2026-12-06
---

# Database Design

## Database
PostgreSQL 18 in the local Docker Compose container (SQLAlchemy 2.x typed `Mapped[...]` + Alembic in `backend/alembic/`). The hosted setup later uses Supabase Postgres.

## Precision, Timezones & Relationship Loading (D1)
- **Monetary amounts** (`price_bars.open`, `high`, `low`, `close`, statement amounts): `NUMERIC(20, 4)` (`Decimal`, never `float`).
- **Ratios, metrics & peer statistics** (`metric_results.value`, `peer_comparisons.peer_median`/`peer_min`/`peer_max`): `NUMERIC(20, 6)` (`Decimal`, never `float`).
- **Volume:** `BIGINT` non-negative integer.
- **Timestamps:** All `datetime` columns use `DateTime(timezone=True)` storing UTC.
- **ORM loading behavior:** Relationships use `lazy="raise"` to prevent hidden N+1 queries.
- **Immutability:** `analysis_snapshots`, `evidence_records`, `metric_results` and `reports` block in-place `UPDATE` via SQLAlchemy `before_update` listener (`ImmutabilityError` for the Step 1 tables; the module-local `ReportImmutabilityError` for `reports`).

## Implemented Tables (M11 — `0001_m11_accounts.py`)
- **`users`**: `id` (PK), `name`, `email` (UNIQUE), `password_hash` (Argon2id), `role` (`User` | `Admin`), `bio`, `language_preference` (`en` | `ur`), `email_verified`, `is_active` (D3 — flag for SRS table update), `failed_login_count`, `locked_until`, `created_at`.
- **`user_sessions`**: `id` (PK), `token_hash` (SHA-256, UNIQUE), `user_id` (FK → `users.id` ON DELETE CASCADE), `expires_at`, `revoked_at`, `created_at`.
- **`one_time_tokens`**: `id` (PK), `token_hash` (SHA-256, UNIQUE), `user_id` (FK → `users.id` ON DELETE CASCADE), `purpose` (`password_reset` | `email_verify`), `expires_at`, `used_at`, `created_at`.
- **`login_audit`**: `id` (PK), `user_id` (indexed, retained on account deletion with no personal data), `event`, `time`, `result`. API-key issue/revoke are recorded here (`api_key_create` / `api_key_revoke`, no key material).
- **`api_keys`** (migration `0010_m11_api_keys`, FR-22.4): `id` (PK), `user_id` (FK → `users.id` ON DELETE CASCADE, indexed), `name` (user label), `key_prefix` (short display prefix, cannot authenticate), `key_hash` (SHA-256, UNIQUE — the plaintext is shown once at creation and never stored or logged), `created_at`, `last_used_at` (refreshed at most every 5 minutes), `revoked_at` (null while active). Downgrading past `0010` drops the table and revokes every key.

## Implemented Tables (Step 1 / M2 — `0002_m2_canonical_model.py`)
- **`markets`**: `code` (PK), `name`, `currency`, `created_at`.
- **`exchanges`**: `mic` (PK), `name`, `market_code` (FK → `markets.code`), `created_at`.
- **`companies`**: `id` (PK), `name`, `sector`, `market_code` (FK → `markets.code`), `fiscal_year_end_month` (`1..12`), `external_ids` (JSON), `created_at`.
- **`instruments`**: `id` (PK), `company_id` (FK → `companies.id`), `ticker`, `exchange_mic` (FK → `exchanges.mic`), `currency`, `created_at`; `UNIQUE(ticker, exchange_mic)`.
- **`financial_statements`**: `id` (PK), `company_id` (FK → `companies.id`), `filing_type`, `period_end`, `period_type`, `currency`, `provider`, `filing_reference`, `filed_at`, `items` (JSON Decimal strings), `item_sources` (JSON, nullable, migration `0007_statement_item_sources`: exact XBRL concept per canonical item, e.g. `us-gaap:GrossProfit`; NULL on pre-0007 rows = provenance unknown), `created_at`; `UNIQUE(company_id, filing_type, period_end, provider)`.
- **`price_bars`**: `id` (PK), `instrument_id` (FK → `instruments.id`), `company_id` (FK → `companies.id`), `trade_date`, `currency`, `open`/`high`/`low`/`close` (`NUMERIC(20, 4)`), `volume` (`BIGINT`), `provider`, `created_at`; `UNIQUE(instrument_id, trade_date, provider)`.
- **`analysis_snapshots`**: `id` (PK), `company_id` (FK → `companies.id`), `created_by_user_id` (indexed nullable string), `schema_version`, `contract_version`, `created_at` (immutable).
- **`evidence_records`**: `id` (PK), `snapshot_id` (FK → `analysis_snapshots.id`), `source`, `filing_or_field`, `formula`, `inputs` (JSON), `timestamp`, `version`, `result`, `output_label`, `contract_version`, `created_at` (immutable).
- **`metric_results`**: `id` (PK), `snapshot_id` (FK → `analysis_snapshots.id`), `company_id` (FK → `companies.id`), `evidence_id` (FK → `evidence_records.id`), `metric_id`, `name`, `period_end`, `status`, `value` (`NUMERIC(20, 6)` nullable), `unit`, `reason`, `version`, `created_at` (immutable); `UNIQUE(snapshot_id, metric_id, period_end, version)`.
- **`risk_findings`**: `id` (PK), `snapshot_id` (FK → `analysis_snapshots.id`), `company_id` (FK → `companies.id`), `evidence_id` (FK → `evidence_records.id`), `rule_id`, `name`, `period_end`, `label`, `triggered`, `threshold_version`, `affected_periods` (JSON), `threshold_distances` (JSON, nullable — T10A per-leg distance entries, migration `0009_threshold_distances`; NULL on pre-T10A rows, never back-filled), `reason`, `created_at`.
- **`peer_comparisons`**: `id` (PK), `snapshot_id` (FK → `analysis_snapshots.id`), `target_company_id` (FK → `companies.id`), `evidence_id` (FK → `evidence_records.id`), `metric_id`, `name`, `target_position`, `peer_median`/`peer_min`/`peer_max` (`NUMERIC(20, 6)` nullable), `status`, `reason`, `fiscal_year_mismatch_flagged`, `peer_company_ids` (JSON), `peer_values` (JSON), `created_at`.

## Implemented Tables (Step 8 / M6 — `0004_m6_reports.py`)
- **`reports`**: `id` (PK, = report id = snapshot id, FK → `analysis_snapshots.id`), `company_id` (FK → `companies.id`), `report_json` (JSON: the assembled `CompanyReport`, Decimals stored as strings), `created_at` (immutable).

## Implemented Tables (Step 10 / M8 — `0005_m8_assistant_history.py`)
- **`assistant_history`**: `id` (PK), `user_id` (FK → `users.id` ON DELETE CASCADE), `company_id` (FK → `companies.id` ON DELETE CASCADE), `question`, `input_method` (`typed` | `spoken`), `language` (`en` | `ur`), `answer_json` (JSON: the full `VerifiedExplanation`, Decimals as strings), `created_at` (immutable, append-only).

## Implemented Tables (Night T5 / M1 — `0008_filing_event_evidence.py`)
- **`filing_event_checks`**: `id` (PK), `company_id` (FK → `companies.id` ON DELETE CASCADE), `observation_id` (`OBS-001`), `observation_version` (config version), `status` (`events_found` | `none_found` | `not_available`), `checked_from`/`checked_to` (DATE, null only for `not_available`), `checked_at` (UTC, nullable), `source` (`SEC_EDGAR`), `created_at` (immutable, append-only — one row per ingestion feed check).
- **`filing_events`**: `id` (PK), `check_id` (FK → `filing_event_checks.id` ON DELETE CASCADE), `company_id` (FK → `companies.id` ON DELETE CASCADE), `kind` (`late_filing_notice` | `auditor_change` | `non_reliance_restatement`), `form`, `item` (`4.01`/`4.02`, null for NT forms), `filing_date`, `report_date` (nullable), `accession_number`, `filing_url` (SEC Archives link), `source`, `created_at`; unique (`check_id`, `accession_number`, `kind`). Feed fields only; no score column exists by design.

## Persistence Flows (Step 3 / M1 Ingestion)
- M1 (`m1_acquisition/repository.py`) persists ingested data idempotently into `markets`, `exchanges`, `companies`, `instruments`, `financial_statements`, and `price_bars` via SQLAlchemy Core table reflection (respecting `import-linter` direction `m2 -> m1`).
- Re-running ingestion for the same `(company_id, filing_type, period_end, provider)` or `(instrument_id, trade_date, provider)` creates zero duplicate rows.

> **Step 4 / M2 validation outcome persistence (`0003_m2_validation_outcomes`):** Adds `validation_runs` (stored serialized `DataQualityReport` history per company) and `record_validation_statuses` (fail-closed `is_valid` status keyed by `(record_type, record_id)`). Canonical source rows (`companies`, `instruments`, `financial_statements`, `price_bars`) are never mutated during validation.

> **Step 8 / M6 report persistence (`0004_m6_reports`):** Adds `reports` (one immutable row per report run: `id` = report id = snapshot id, `company_id`, `report_json`, `created_at`). A report is pure assembly from the latest persisted M3/M4/M5/M2 runs; a second run writes new rows under a new snapshot id, never an edit. Read-back selects the latest snapshot holding report rows (EXISTS pattern).

> **Step 10 / M8 assistant history (`0005_m8_assistant_history`):** Adds `assistant_history` (one immutable, append-only row per ask: `user_id` FK → `users.id` ON DELETE CASCADE, `company_id` FK → `companies.id` ON DELETE CASCADE, `question`, `input_method`, `language`, `answer_json` holding the full `VerifiedExplanation` with Decimals as strings, `created_at`). History rows are keyed by user, not by snapshot, so the snapshot EXISTS read-back pattern does not apply here; an interleave regression test proves other modules' snapshot writes never affect the history listing.

> **Human verification note (still owed):** Visual field-list cross-check against binary Fig 3.6 (class diagram) and Fig 3.7 (ERD) in the external Google Drive SRS Word file (`15OKkJGtAsU7qRi57VGucTQ4caPXgLFOz`) has not happened yet. It was originally a gate before Step 3, but Step 3 (and Steps 4–5) already built on these tables, so the check is now overdue rather than a gate — do it next and record the result in `STATUS.md`.
