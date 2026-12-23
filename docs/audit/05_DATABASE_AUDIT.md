# 05 — Database & Persistence Audit

See ER diagram: [database_er_diagram.mmd](file:///Users/canopus/FYP/siftly/docs/audit/database_er_diagram.mmd).

## Migrations Chain (`backend/alembic/versions/`)
10 linear, reversible migrations (`0001` → `0010`), all using `sa.DateTime(timezone=True)`:
- `0001_m11_accounts` (`users`, `user_sessions`, `one_time_tokens`, `login_audit`)
- `0002_m2_canonical_model` (`markets`, `exchanges`, `companies`, `instruments`, `financial_statements`, `price_bars`, `analysis_snapshots`, `evidence_records`, `metric_results`, `risk_findings`, `peer_comparisons`)
- `0003_m2_validation_outcomes` (`validation_runs`, `record_validation_statuses`)
- `0004_m6_reports` (`reports`)
- `0005_m8_assistant_history` (`assistant_history`)
- `0006_price_bar_provenance` (adds `adjustment`, `retrieved_at`, `version` to `price_bars`)
- `0007_statement_item_sources` (adds nullable `item_sources` JSON to `financial_statements`)
- `0008_filing_event_evidence` (`filing_event_checks`, `filing_events`)
- `0009_threshold_distances` (adds nullable `threshold_distances` JSON to `risk_findings`)
- `0010_m11_api_keys` (`api_keys`)

Clean-database upgrade `0001 → 0010` succeeded empirically during this audit on SQLite (via `run_deterministic.py` & `pytest` integration tests). **Postgres 18 migration & concurrency tests were NOT executed locally** (all local pytest runs use SQLite).

## Confirmed Schema & Integrity Defects
| ID | Sev | Table / Column | Finding |
|---|---|---|---|
| `AUD-012` | P1 | `evidence_records.{source,filing_or_field,version}` | DB widths `String(120)` / `String(255)` / `String(64)` vs `Evidence` contract `max_length` `1000` / `1000` / `256` (`contracts/evidence.py:34-48`). Valid contract payloads will raise `StringDataRightTruncation` on Postgres. |
| `AUD-008` | P1 | `metric_results` | **Missing `period_type` column** (`0002_m2_canonical_model.py:194-213`). Repository trend re-derivation (`m3/repository.py:175-182,216-247`) mixes annual and quarterly rows. |
| `AUD-024` | P2 | `reports`, `evidence_records`, `metric_results`, `risk_findings`, `peer_comparisons`, `assistant_history`, `filing_event_*`, `financial_statements` | **Zero DB-level immutability triggers.** Guards are ORM `before_update` listeners only (bypassed by Core/raw SQL `UPDATE`/`DELETE`, no `before_delete`). `m1/repository.py:322-375` updates `financial_statements` **in place** when `items`/`item_sources` change, destroying prior versions. |
| `AUD-025` | P2 | `financial_statements` | Unique constraint `(company_id, filing_type, period_end, provider)` omits `period_type` and `filing_reference` — restatements/amendments collide or overwrite. |
| `AUD-025` | P2 | `analysis_snapshots` | `created_by_user_id` lacks FK to `users.id`; missing composite index `(company_id, created_at)` for latest-snapshot queries. |
| `AUD-025` | P2 | `risk_findings`, `peer_comparisons` | Missing unique constraints `(snapshot_id, rule_id, period_end, threshold_version)` and `(snapshot_id, target_company_id, metric_id)`. |
| `AUD-025` | P2 | `metric_results.value`, `peer_comparisons.*` | `Numeric(20,6)` rounds 28-digit `Decimal` values (creating precision drift vs `evidence_records.result`) and risks overflow on weak-currency monetary items (`MET-014`/`MET-015`). |
| `AUD-025` | P2 | `price_bars`, `one_time_tokens`, `filing_event_checks`, `filing_events` | `price_bars` CHECK omits `high >= open/close` and `low <= open/close`; `one_time_tokens.purpose`, `filing_event_checks.status`, and `filing_events.kind/item` lack CHECK constraints. |
| `AUD-040` | P2 | `m1..m4/repository.py` | Four permanent `_TABLE_CACHE` dicts never refresh after live migrations. |

## Backup, Restore & SQLite/Postgres Differences
- **Scripts:** `scripts/db_backup.py` (shared core), `backup_db.py`, `restore_db.py` (CLI). Uses atomic temp+rename, `0600` perms, `PGPASSWORD` env var, SQLite online backup API.
- **Gaps (`AUD-036`):** Missing checksum manifest only logs a warning and proceeds; Postgres restore takes no pre-restore safety backup; `_scrub` ignores URL-encoded passwords; no automated schedule, encryption at rest, or off-site storage.
- **SQLite vs Postgres:** `JSON` (not `JSONB`) used everywhere; SQLite drops tzinfo on `DateTime(timezone=True)` (code compensates with `_ensure_utc`); `prune_empty_8k_statements` uses `length(cast(items as text)) <= 2`; `ON DELETE CASCADE` requires `PRAGMA foreign_keys=ON` on SQLite.
- **Concurrency:** `m2_validation/repository.py:378` computes `max(validated_at)+1us` without a row lock (race under concurrent validation runs for one company).
- **Performance:** `m4_risk/repository.py:65-106` inserts row-by-row instead of bulk executemany (unlike M3).
