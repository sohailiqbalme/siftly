# 14 — Test Execution Report

Machine-readable record: [test_results.json](file:///Users/canopus/FYP/siftly/docs/audit/test_results.json).  
**Environment:** macOS (darwin) · Python `3.12.16` · `uv 0.13.10` · Node `v26.13.1` · npm `11.20.0` · Docker `29.10.1` · `gitleaks 8.30.1`.  
*(Note: `.nvmrc` specifies Node 24; this machine ran Node v26.13.1.)*

| Suite | Command | Exit | Passed | Failed | Warn | Duration | Deps (Real vs Simulated) |
|---|---|---:|---:|---:|---:|---:|---|
| `make check` (initial) | `make check` | **2** | Backend OK | FE/Mob TS+Vitest | 4 | 3m16s | **Failed on stale `node_modules` missing `@siftly/shared`** (`AUD-043`) |
| Ruff format | `uv run ruff format --check app tests` | 0 | 421 files | 0 | 0 | — | Static |
| Ruff lint | `uv run ruff check app tests` | 0 | All | 0 | 0 | — | Static |
| import-linter | `uv run lint-imports` | 0 | 3 kept (239 files / 657 deps) | 0 | 0 | — | Static |
| mypy (strict) | `uv run mypy app tests/{arch,unit,sec,inv,fix,gold,eval}` | 0 | 385 files | 0 | 0 | — | Static (`tests/integration` excluded by Makefile/CI) |
| Backend pytest | `uv run pytest -q` | 0 | **1,507** | 0 | **4** | 152.85s | SQLite + MockTransport/fakes (`AUD-049`: 4 `cookies=` warnings) |
| Golden subset | `uv run pytest -q -m golden` | 0 | **12** | 0 | 0 | 9.21s | 10-company committed 10-K fixtures |
| M3/M4/M5 coverage | `pytest --cov=m3,m4,m5 ...` | 0 | 277 | 0 | 0 | 66.32s | **96%** (1,818 stmts, 64 miss) |
| Frontend typecheck* | `npm run typecheck --workspace=frontend` | 0 | — | 0 | 0 | — | Post `npm ci` |
| Mobile typecheck* | `npm run typecheck --workspace=mobile` | 0 | — | 0 | 0 | — | Post `npm ci` |
| Frontend Vitest* | `npm test --workspace=frontend` | 0 | **380** (60 files) | 0 | 0 | — | jsdom + mocked fetch |
| Mobile Vitest* | `npm test --workspace=mobile` | 0 | **111** (28 files) | 0 | 0 | 22.55s | jsdom + `reactNativeMock.tsx` (**NOT Hermes/RN**) |
| Frontend build* | `npm run build --workspace=frontend` | 0 | Pass | 0 | 1 | 4.34s | Chunks >500 kB (`index` 597 kB, `recharts` 698 kB) |
| Playwright smoke* | `npm run test:e2e --workspace=frontend` | 0 | **11** | 0 | 0 | 40.3s | `vite preview` + **mocked API routes** |
| Drift check* | `make drift` | 0 | Clean | 0 | 0 | — | Post `npm ci` |
| gitleaks | `gitleaks detect --source . --no-banner --redact` | 0 | 409 commits | 0 leaks | 0 | 3.14s | 1 allowlisted commit in `.gitleaks.toml` |
| Docker Compose | `docker compose config --quiet` | **1** | — | Fail | — | — | Missing `STAGING_POSTGRES_PASSWORD` (`AUD-019`) |
| Docker Staging | `docker compose --profile staging config --quiet` | **1** | — | Fail | — | — | Same + `staging-db` P18 mount crash (`AUD-001`) |
| Live benchmark run | `run_deterministic.py --out <scratch>` | 0 | 62/62 auto | 2 strict flags | — | ~60s | **Defect `AUD-005`:** ignored `--out`, hit live Gemini/Groq keys; CSV restored |

*\*Run after `npm ci --no-audit --no-fund` synced the stale local `node_modules`.*

## Backend Test File Breakdown (`backend/tests/`)
`unit`: 97 files (896 funcs) · `integration`: 19 files (111 funcs) · `golden`: 1 file (2 funcs / 12 parametrized) · `evaluation`: 16 files (59 funcs) · `security`: 3 files (29 funcs) · `architecture`: 4 files (16 funcs) · `invariants`: 1 file (7 funcs).

## Tests That Pass Despite Incomplete Real Integration
- **Mobile Vitest (111 passed):** runs inside jsdom with `reactNativeMock.tsx`; hides `AbortSignal.timeout` risk on Hermes, missing `android/`/`ios/` projects, and missing SecureStore/cookie persistence (`AUD-018`).
- **Playwright smoke (11 passed):** mocks every API route; does not test real FastAPI + PostgreSQL + nginx (`client_max_body_size` 1 MB bug `AUD-017` goes undetected).
- **Backend pytest (1,507 passed):** uses SQLite, NOT PostgreSQL 18 (hides `evidence_records` `String(120)` truncation `AUD-012`, `Numeric(20,6)` overflow, and DB locking/triggers `AUD-024`).
- **M8 LLM tests:** use mocks, leaving quota bypass (`AUD-002`) and dropped LLM premise corrections (`AUD-003`) undetected.
- **No `mypy` check on `tests/integration/`** (excluded in both `Makefile` and `.github/workflows/ci.yml`).

## CI Checks Not Run Locally
- `pip-audit` (requires network)
- `npm audit --audit-level=high` (requires network)
- Runtime `docker compose up --build`, `frontend-prod`, `staging`
- Native Android/iOS builds, live PostgreSQL 18 tests, live external-provider smoke calls, `D60` open-LLM baseline, `D61` human user study.
