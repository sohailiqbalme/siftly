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
- **Immutability:** `analysis_snapshots`, `evidence_records`, and `metric_results` block in-place `UPDATE` via SQLAlchemy `before_update` listener (`ImmutabilityError`).

## Implemented Tables (M11 — `0001_m11_accounts.py`)
- **`users`**: `id` (PK), `name`, `email` (UNIQUE), `password_hash` (Argon2id), `role` (`User` | `Admin`), `bio`, `language_preference` (`en` | `ur`), `email_verified`, `is_active` (D3 — flag for SRS table update), `failed_login_count`, `locked_until`, `created_at`.
- **`user_sessions`**: `id` (PK), `token_hash` (SHA-256, UNIQUE), `user_id` (FK → `users.id` ON DELETE CASCADE), `expires_at`, `revoked_at`, `created_at`.
- **`one_time_tokens`**: `id` (PK), `token_hash` (SHA-256, UNIQUE), `user_id` (FK → `users.id` ON DELETE CASCADE), `purpose` (`password_reset` | `email_verify`), `expires_at`, `used_at`, `created_at`.
- **`login_audit`**: `id` (PK), `user_id` (indexed, retained on account deletion with no personal data), `event`, `time`, `result`.

## Implemented Tables (Step 1 / M2 — `0002_m2_canonical_model.py`)
- **`markets`**: `code` (PK), `name`, `currency`, `created_at`.
- **`exchanges`**: `mic` (PK), `name`, `market_code` (FK → `markets.code`), `created_at`.
- **`companies`**: `id` (PK), `name`, `sector`, `market_code` (FK → `markets.code`), `fiscal_year_end_month` (`1..12`), `external_ids` (JSON), `created_at`.
- **`instruments`**: `id` (PK), `company_id` (FK → `companies.id`), `ticker`, `exchange_mic` (FK → `exchanges.mic`), `currency`, `created_at`; `UNIQUE(ticker, exchange_mic)`.
- **`financial_statements`**: `id` (PK), `company_id` (FK → `companies.id`), `filing_type`, `period_end`, `period_type`, `currency`, `provider`, `filing_reference`, `filed_at`, `items` (JSON Decimal strings), `created_at`; `UNIQUE(company_id, filing_type, period_end, provider)`.
- **`price_bars`**: `id` (PK), `instrument_id` (FK → `instruments.id`), `company_id` (FK → `companies.id`), `trade_date`, `currency`, `open`/`high`/`low`/`close` (`NUMERIC(20, 4)`), `volume` (`BIGINT`), `provider`, `created_at`; `UNIQUE(instrument_id, trade_date, provider)`.
- **`analysis_snapshots`**: `id` (PK), `company_id` (FK → `companies.id`), `created_by_user_id` (indexed nullable string), `schema_version`, `contract_version`, `created_at` (immutable).
- **`evidence_records`**: `id` (PK), `snapshot_id` (FK → `analysis_snapshots.id`), `source`, `filing_or_field`, `formula`, `inputs` (JSON), `timestamp`, `version`, `result`, `output_label`, `contract_version`, `created_at` (immutable).
- **`metric_results`**: `id` (PK), `snapshot_id` (FK → `analysis_snapshots.id`), `company_id` (FK → `companies.id`), `evidence_id` (FK → `evidence_records.id`), `metric_id`, `name`, `period_end`, `status`, `value` (`NUMERIC(20, 6)` nullable), `unit`, `reason`, `version`, `created_at` (immutable); `UNIQUE(snapshot_id, metric_id, period_end, version)`.
- **`risk_findings`**: `id` (PK), `snapshot_id` (FK → `analysis_snapshots.id`), `company_id` (FK → `companies.id`), `evidence_id` (FK → `evidence_records.id`), `rule_id`, `name`, `period_end`, `label`, `triggered`, `threshold_version`, `affected_periods` (JSON), `reason`, `created_at`.
- **`peer_comparisons`**: `id` (PK), `snapshot_id` (FK → `analysis_snapshots.id`), `target_company_id` (FK → `companies.id`), `evidence_id` (FK → `evidence_records.id`), `metric_id`, `name`, `target_position`, `peer_median`/`peer_min`/`peer_max` (`NUMERIC(20, 6)` nullable), `status`, `reason`, `fiscal_year_mismatch_flagged`, `peer_company_ids` (JSON), `peer_values` (JSON), `created_at`.

## Persistence Flows (Step 3 / M1 Ingestion)
- M1 (`m1_acquisition/repository.py`) persists ingested data idempotently into `markets`, `exchanges`, `companies`, `instruments`, `financial_statements`, and `price_bars` via SQLAlchemy Core table reflection (respecting `import-linter` direction `m2 -> m1`).
- Re-running ingestion for the same `(company_id, filing_type, period_end, provider)` or `(instrument_id, trade_date, provider)` creates zero duplicate rows.

> **Step 4 / M2 validation outcome persistence (`0003_m2_validation_outcomes`):** Adds `validation_runs` (stored serialized `DataQualityReport` history per company) and `record_validation_statuses` (fail-closed `is_valid` status keyed by `(record_type, record_id)`). Canonical source rows (`companies`, `instruments`, `financial_statements`, `price_bars`) are never mutated during validation.

> **Human verification note (still owed):** Visual field-list cross-check against binary Fig 3.6 (class diagram) and Fig 3.7 (ERD) in the external Google Drive SRS Word file (`15OKkJGtAsU7qRi57VGucTQ4caPXgLFOz`) has not happened yet. It was originally a gate before Step 3, but Step 3 (and Steps 4–5) already built on these tables, so the check is now overdue rather than a gate — do it next and record the result in `STATUS.md`.
