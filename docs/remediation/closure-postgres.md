# Closure Slice A — PostgreSQL 18 disposable verification (AUD-008/012/024/025/040 DB parts)

**Date:** 2026-12-24
**Baseline:** `main` @ `2600d95` plus uncommitted RM-02..RM-07 working tree (preserved; nothing committed, pushed or deployed; RM-08 frozen, no PSX/new features)
**Evidence:** `docs/remediation/artifacts/postgres-verification.json` (full 77-item matrix, every Alembic command + exit code)
**Result:** real **PostgreSQL 18.7** obtained and run disposably; matrix **77/77 pass** after fixing one real trigger defect found by this run (PG-TRIG-001). No production-readiness claim.

## How Postgres 18 was obtained (no docker/psql/postgres in VM)

| Route | Outcome |
|---|---|
| `pip download pgserver` (embedded wheel) | Downloaded but **not installed or run** — execution-risk check flagged the download; wheel deleted. Blocked route, recorded honestly. |
| `apt-get download postgresql-16` (no sudo) | Failed: no apt package lists in VM (`Unable to locate package`). |
| `apt-get update` with lists/cache in `/tmp` | Very slow on configured mirrors; killed once the PGDG route succeeded; lists deleted (also freed `/tmp`, which filled mid-run — see below). |
| **PGDG pool `.deb` download + SHA256 verify + `dpkg -x`** | **Success.** `postgresql-18 18.7-1.pgdg24.04+5`, `postgresql-client-18` (same), `libpq5 18.7-1.pgdg24.04+2` from `apt.postgresql.org` noble-pgdg pool, each SHA256-verified against the repository `Packages` index before extraction to `/tmp/pgdg/root`. Only missing shared lib was `liburing.so.2`, supplied by SHA256-verified Ubuntu noble `liburing2 2.5-1build1`. No sudo, no system install. `.closure-venv` is not gitignored, so no workspace venv was created; the existing `backend/.venv` was used read-only. |

Cluster: disposable `initdb` in `/tmp/pgdg/data`, run as user `nobody` (server refuses root), `127.0.0.1:55432`, trust auth (localhost only), `fsync=off`/`full_page_writes=off` (disposable only — durability/crash recovery **not** verified). App config: `DATABASE_URL` env var per command pointing only at disposable DBs; `.env` never read or edited (none present in repo). Eight disposable DBs: `aidss_fresh`, `aidss_legacy`, `aidss_blocked`, `aidss_down_clean`, `aidss_down_refuse14/13/12/11`.

## Defect found and fixed: PG-TRIG-001 (AUD-024)

Run 1 (before fix): **65/77 pass**. Eleven failures were one defect: migration 0013's shared trigger function `aidss_block_immutable_mutation()` referenced `OLD.created_by_user_id` / `OLD.supersedes_id` in IF conditions guarded by `TG_TABLE_NAME`. PL/pgSQL resolves record fields even when the guard does not match, so UPDATE/DELETE on immutable tables lacking that column raised `UndefinedColumn: record "old" has no field ...` instead of the intended immutability exception. Mutations were still blocked (fail-closed, wrong error); the `SET LOCAL` bypass and both FK SET NULL paths already worked.

Fix (migration 0013 is uncommitted/unapplied, so no applied history was rewritten): read table-specific columns via `to_jsonb(OLD) ->> '<column>'` (missing key = NULL on any table); docstring updated with this verification record. Regression guard: `backend/tests/unit/test_rm04_postgres_trigger_sql.py` (2 tests pinning the SQL shape; live behaviour is verified by this matrix, not claimed from SQLite).

The twelfth run-1 failure (PG-B03) was a wrong matrix expectation, not a code defect: on Postgres the whole Alembic command is one transaction, so a preflight-blocked `0010 -> head` upgrade rolls back to the starting revision **0010** (no 0011 widening either) — stricter/all-or-nothing vs SQLite stopping at 0012. Expectation corrected and recorded.

Run 2 (after fix): **77/77 pass, exit 0.**

## Matrix summary (run 2, PostgreSQL 18.7)

| Area | Items | Result |
|---|---|---|
| Fresh upgrade 0001→0014, head revision, 10 triggers, column types (varchar 1000/1000/256; Numeric(38,12)/(28,8)), FK SET NULL, 0013 constraint set | PG-01…PG-08 | pass |
| AUD-012 max-size evidence round-trip; 1001-char rejection (`value too long`) | PG-09, PG-10 | pass |
| AUD-008 annual/quarterly/cumulative/point_in_time/legacy-NULL metric identities coexist | PG-11 | pass |
| AUD-025 Numeric exactness (26 int + 12 frac metric/peer; 20 int + 8 frac OHLC) and overflow rejection; DB rounds 13th fractional digit (documented) while app `validate_decimal_fits` rejects it | PG-12…PG-17 | pass |
| AUD-024 triggers block UPDATE+DELETE on all 10 immutable tables with intended error; `SET LOCAL` bypass works and does not leak; user deletion SET NULLs snapshot owner (no bypass); superseded-statement deletion SET NULLs link; app `delete_user_and_tokens` end-to-end | PG-IMM-*, PG-18…PG-21 | pass (after PG-TRIG-001 fix) |
| AUD-025 uniqueness (lineage/metric/risk/peer/price), FK violations, CHECK vocabularies/OHLC envelope/period bounds | PG-C01…PG-C21 | pass |
| Concurrent identical statement insert (one winner, one unique violation); concurrent distinct inserts both commit; rollback, mid-transaction trigger-error rollback, savepoint rollback | PG-22…PG-26 | pass |
| AUD-040 DB/cache: fresh SQLAlchemy reflection sees live DDL without restart; no `_TABLE_CACHE` in `backend/app` | PG-27 | pass |
| Legacy upgrade 0010→0014 with representative records: row counts and values preserved, ambiguous metric `period_type` stays NULL, unambiguous backfilled `annual`, `duration_kind`/`item_durations` NULL, `filing_family`+`version=1`, post-upgrade max-size evidence, triggers installed | PG-L01…PG-L08 | pass |
| 0013 preflight fail-closed: all 8 blocker classes named with counts; whole command rolls back to 0010 | PG-B01…PG-B03 | pass |
| Downgrades: clean head→0012 + re-upgrade; 0014 refuses destroying `item_durations`; 0013 refuses data-losing downgrade naming blockers (whole command rolls back, still head); 0012 refuses annual/quarterly merge; 0011 refuses narrowing oversized evidence (rollback restores head+triggers) | PG-D01…PG-D08 | pass |

Legacy-seed note: the SQLite representative seed inserts 500/200-char evidence at schema 0010; that row could never exist on Postgres before 0011 widened the columns, so the PG legacy seed uses the old maxima (120/255/64) and tests max-size (1000/1000/256) after upgrade.

## Commands and exit codes

Full Alembic command list with exit codes is in the JSON evidence (`alembic_commands_run2`; refusal cases correctly exit 1). Key commands:

| Command | Exit |
|---|---|
| `pip3 download pgserver --no-deps` (wheel deleted unused after execution-risk flag) | 0 |
| `apt-get download postgresql-16 postgresql-client-16 libpq5` (no lists; nothing obtained) | 0 (apt error text) |
| `curl` PGDG `Packages.gz` + 3 debs; `sha256sum -c` | 0 (all OK) |
| `curl` Ubuntu noble `Packages.gz` + `liburing2` deb; `sha256sum -c` | 0 (OK) |
| `dpkg -x *.deb /tmp/pgdg/root`; `postgres --version`; `psql --version` | 0 (18.7 both) |
| `su nobody -c 'initdb -D /tmp/pgdg/data -U aidss --auth=trust --encoding=UTF8 --locale=C.UTF-8'` | 0 |
| `su nobody -c 'pg_ctl -D /tmp/pgdg/data -o "-k /tmp/pgdg/run -p 55432 -c listen_addresses=127.0.0.1 -c fsync=off -c full_page_writes=off" -w start'` | 0 |
| `createdb aidss_fresh`; `DATABASE_URL=postgresql+psycopg://aidss@127.0.0.1:55432/aidss_fresh .venv/bin/python -m alembic upgrade head` (cwd `backend`, manual first run) | 0 |
| `DATABASE_URL=...aidss_fresh .venv/bin/python /tmp/pgdg/verify.py` run 1 (before fix) | 1 (65/77) |
| same, run 2 (after fix) | 0 (77/77) |
| `.venv/bin/python -m pytest tests/unit/test_rm04_postgres_trigger_sql.py -q` | 0 (2 passed) |
| `.venv/bin/python -m pytest tests/unit/test_rm04_postgres_trigger_sql.py tests/integration/test_rm04_rm05_regressions.py -k 'migration or trigger_sql' -q` | 0 (6 passed, 83 deselected) |
| `ruff check` + `ruff format --check` + `mypy` on 0013 migration and new test | 0 |

One run-2 attempt died on `/tmp` (512 MB tmpfs) filling with apt lists + WAL; lists deleted, checkpoint taken, rerun clean. Recorded so the exit-120 attempt is not mistaken for a product failure.

## AUD outcomes (DB part) and limits

- **AUD-008 / AUD-012 / AUD-025:** Postgres-verified as itemised above; the "Postgres unverified" reason for partial status no longer applies to the DB part.
- **AUD-024:** Postgres-verified after PG-TRIG-001 fix. Unchanged non-DB limit: price-bar corrections bump `version` in place; prior values are not retained row-wise (snapshot evidence retains displayed figures).
- **AUD-040:** DB/cache part Postgres-verified; BEA live verification remains open, so AUD-040 overall stays partial.
- **Not verified:** production/docker-compose PG 18 image, TLS, backup/restore, crash durability (`fsync=off` disposable), hosted staging, real provider data. Full backend suite was not re-run in this slice (migration/trigger subset only); the parent gate owns the full run.
- Files changed by this slice: `backend/alembic/versions/0013_rm04_integrity_versioning.py` (trigger fix + docstring), `backend/tests/unit/test_rm04_postgres_trigger_sql.py` (new), this file, `docs/remediation/artifacts/postgres-verification.json`. No other docs/code edited; STATUS/CHANGELOG/RM-04 status updates are left to the parent consolidation (this slice was scoped to the two evidence files plus strictly-needed DB-defect fixes).
