# 00 — Executive Summary

**Audit Date:** 2026-12-23  
**Audited Revision:** `main` @ `e32e7b5` (cleanly rebased onto `origin/main` `4a096db`; working tree clean; not pushed)  
**Product Name:** Siftly (temporary; AI-Based Investment Analysis and Decision Support System — AIDSS, IIUI BSCS F-23-020)  
**Phase:** AUDIT-ONLY (no production code, formulas, or schemas modified)

## Pre-Audit Git Sync
An interactive rebase was in progress onto `4a096db` with two conflicts in:
- [prompt_builder.py](file:///Users/canopus/FYP/siftly/backend/app/modules/m7_explain_verify/adapters/prompt_builder.py) — preserved both the refined style/strict verification rules from `b71fe12` and the exact-period-copy guard from `e9d661e`.
- [api.py](file:///Users/canopus/FYP/siftly/backend/app/modules/m8_assistant/api.py) — preserved both `query_guard` / LLM-backed handlers from `b71fe12` and `line_item` / `premise` handlers from `ef18f1f`, removing the duplicate `question` parameter.

Rebase completed cleanly: `4a096db` → `c6a1a03` → `e32e7b5`.

## Key Measured Results
- **Backend (`make check` subset):** `ruff format` (421 files), `ruff check`, `import-linter` (3 kept, 0 broken), `mypy` (385 files; `tests/integration` excluded), `pytest` (**1,507 passed, 0 failed, 4 DeprecationWarnings**, 152.85s), golden (`-m golden`: **12 passed**, 9.21s), M3/M4/M5 coverage (**96%**, 1,818 stmts, 64 missed).
- **Frontend & Mobile (after `npm ci` fixed stale `node_modules`):** `tsc` passed both; Vitest frontend **60 files / 380 passed**; Vitest mobile **28 files / 111 passed** (jsdom mock, not real Hermes); Vite production build passed (4.34s, chunks >500 kB warning); Playwright smoke **11 passed** (40.3s, mocked API); `make drift` clean; `gitleaks` **409 commits, 0 leaks**.
- **Docker Compose:** `docker compose config --quiet` **FAILED** (exit 1) even without `--profile staging` due to missing `STAGING_POSTGRES_PASSWORD`. `staging-db` also mounts `/var/lib/postgresql/data` with `postgres:18` (**P0** guaranteed startup crash).
- **Benchmark:** Committed deterministic results report **62/62 (100.0%)** automatic pass, **10/10** false-premise caught, **0/51** refusals, **15/15** Urdu consistency (manual C03/C06/C08 pending human sign-off). However, executing `run_deterministic.py` live revealed it ignores `--out` and **hits real `.env` LLM keys** (`A04–A11, A13–A14, A16–A19`) under the label `deterministic-assistant`, exposing semantic drift on `A10` (operating margin described as "costs of production"). The overwritten CSV was restored cleanly via `git checkout`.

## Issue Summary (from [issues.json](file:///Users/canopus/FYP/siftly/docs/audit/issues.json))
| Severity | Count | Key Themes |
|---|---:|---|
| **P0 Critical** | **1** | `staging-db` Postgres 18 mount path crash (`AUD-001`) |
| **P1 High** | **19** | Quota bypass, dropped LLM premise corrections, `query_guard` bypass, benchmark LLM leak, missing Financials SIC map, 10-Q YTD cash flow mixing, missing `metric_results.period_type`, gap-year trends/RULE-005, RULE-007 leg suppression, negative denominator/equity math, `evidence_records` truncation, BLS quota drain, DUPLICATE_PRICE_BAR/VAL-015, token brute-force key, unauthenticated M1–M7 routes, nginx 1 MB cap vs 5 MB voice, mobile runtime/native blockers, broken default Compose config, hardcoded `market_code="US"` |
| **P2 Medium** | **23** | M5 currency/all-or-nothing, live M2 join in export, ORM-only immutability, DB constraint/precision gaps, EDGAR float/cap/amendments, RULE-008 false findings, hardcoded thresholds, Urdu/multilingual gaps, semantic verifier limit, auth/API key/email gaps, CSV `-` injection, in-memory limiters, backup hardening, Compose port binding, client gating/download/no-sample gaps, doc drift |
| **P3 Low** | **10** | OpenAPI security metadata, minor M8/M7/M11/M6 hygiene, pytest warnings, frontend/mobile duplication, `ANSWER/CONFLICT/ABSTAIN` enum, doc headers, master-scope gap tracker (`AUD-053`) |
| **Total** | **53** | 52 defects/gaps/env + 1 new master-scope gap tracker |

## Top 10 Issues to Fix First
1. `AUD-001` (P0) — Fix `staging-db` Postgres 18 volume mount (`/var/lib/postgresql`).
2. `AUD-019` (P1) — Fix `docker-compose.yml` inactive-profile `STAGING_POSTGRES_PASSWORD` interpolation & `.env.example`.
3. `AUD-002` (P1) — Enforce `_llm_quota.try_acquire()` on `explain_evidence` default-adapter calls.
4. `AUD-003` (P1) — Preserve false-premise corrections & missing-metric notes when LLM responds.
5. `AUD-004` (P1) — Move `query_guard` before financial intent routing and stop unmatched fallback from dumping company summary.
6. `AUD-005` (P1) — Isolate `run_deterministic.py` from `.env` LLM keys and honor `--out`.
7. `AUD-007` (P1) — Separate 10-Q standalone 3m vs 6m/9m YTD cash flows in `edgar_parser.py` / M3 / M4.
8. `AUD-006` (P1) — Populate `config/sic_sectors.yaml` for all target sectors (especially `Financials`).
9. `AUD-008` (P1) — Add `period_type` column to `metric_results` so DB trend reloads never mix annual & quarterly.
10. `AUD-015` (P1) — Fix `allow_token_attempt` rate-limit key (remove `hash_token(token)` from bucket key).

## Master-Scope Gap Note
The approved master scope (equal US & Pakistan/PSX markets, full web/mobile voice parity, `FR-25`–`FR-30`, separate `RS-1`) is **not yet represented in repository specs or code**. All existing docs describe a US-first, SEC-EDGAR-only prototype. No new features were implemented during this audit.

## Unverifiable / Not Run Areas
- `pip-audit` and `npm audit` (networked CI checks).
- Live `docker compose up --build`, `frontend-prod`, and `staging` runtime execution.
- Native Android/iOS builds (`android/` and `ios/` directories do not exist).
- Real PostgreSQL 18 migration & concurrency test run (local tests use SQLite).
- Live smoke tests against SEC EDGAR, Twelve Data, Massive, BEA, BLS, Treasury.
- NFR-3 leg 3 open-LLM baseline (`D60`) and NFR-6 human user study (`D61`).
