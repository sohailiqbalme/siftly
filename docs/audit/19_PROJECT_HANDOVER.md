# 19 — Project Handover

## Current State Snapshot
- **Repository:** `https://github.com/sohailiqbalme/siftly`
- **Branch / HEAD:** `main` @ `e32e7b5` (cleanly rebased onto `origin/main` `4a096db`; working tree clean except newly created `docs/audit/`; **not pushed**)
- **Local Commits Ahead of `origin/main`:**
  - `c6a1a03` — `feat: add query guard and enhance m7 explanation prompts and parsing`
  - `e32e7b5` — `feat: add management script and update docker compose for postgres 18 and nginx unprivileged user`

## Verified Working Foundations
- Strict modular monolith (`import-linter`: 3 kept, 0 broken; AST boundary tests clean).
- 26 deterministic financial formulas (`MET-001..026`), 10-company golden suite (**12/12 passed**), M3/M4/M5 coverage **96%**.
- 8 deterministic risk rules (`RULE-001..008`) + `threshold_distances` + `OBS-001` filing events (thresholds intentionally `null` pending `D103`).
- Neutral peer comparison (median/range only; zero ranking/advice).
- Immutable snapshot design, `Evidence` contract withholding `share_price`, `recompute_from_bundle.py`.
- Full EN/UR parity (**1,538 keys each**, 0 missing/empty) and zero AI icons/XSS/`localStorage` auth tokens.
- Clean `gitleaks` scan (409 commits, 0 leaks) and clean OpenAPI/TS drift (`make drift`).
- Full test suites pass after `npm ci`: backend **1,507**, frontend **380**, mobile **111**, Playwright **11**.

## Critical Warnings for the Next Engineer
1. **Do NOT run `docs/benchmark/run_deterministic.py` with live keys in `.env`** until `AUD-005` is fixed — it hits real Gemini/Groq APIs and overwrites `docs/benchmark/results/deterministic_answer_sheet.csv`.
2. **Do NOT run `staging-db` on Postgres 18** until `AUD-001` (`docker-compose.yml:127`) is fixed.
3. **Do NOT rebuild the external SRS `.docx` from `.src/build_srs.py`** until synced (`AUD-042`).
4. **Do NOT trust SQLite timings or jsdom mobile tests as production proof** — run real Postgres 18 and real Android/iOS builds once unblocked.
5. **Re-run `make setup` / `npm ci`** after pulls touching `package-lock.json` (`AUD-043`).

## Decisions Required From Supervisor / Owner Before Later Stages
- `D103`: Numeric values for all 7 `config/risk_rules.yaml` thresholds.
- `B2`: Price provider licensing for multi-user/public demo display.
- `D54`: Exact authentication policy for M1–M7 compute/read/LLM endpoints.
- `D102`: Approve `OBS-001` filing-event observation scope & `lookback_days`.
- `D60` / `D61` / `D62` / `D63`: Open-LLM baseline run, human user study recruitment, production TLS, hosted staging/backups.
- Master-scope specs: Approve formal specs/ADRs for Pakistan/PSX equal support, `FR-25`–`FR-30`, and separate `RS-1`.

## All Audit Deliverables (`docs/audit/`)
- Reports: `00_EXECUTIVE_SUMMARY.md` through `19_PROJECT_HANDOVER.md`
- Machine-readable: `issues.json`, `test_results.json`, `api_inventory.json`
- Diagrams: `module_dependency_diagram.mmd`, `data_flow_diagram.mmd`, `database_er_diagram.mmd`

**Audit phase complete. Stop here for review before implementing fixes.**
