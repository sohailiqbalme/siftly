# 02 — Codebase Inventory

Measured directly at commit `e32e7b5` (excluding `node_modules/`, `.venv/`, `__pycache__/`, `dist/`, `generated.ts`, caches).

## Source Size by Area
| Area | Files | Lines | Primary Responsibility |
|---|---:|---:|---|
| `backend/app/core` | 9 | 1,437 | Config, DB engine/session, bilingual errors, HTTP retry, JSON logging, plain formatter, security/rate-limits/body-cap, `/health` source status |
| `backend/app/contracts` | 13 | 1,460 | Strict frozen Pydantic v2 contracts shared across modules (`value_types`, `canonical`, `evidence`, `filing_events`, `macro`, `metrics`, `risk`, `peers`, `report`, `export_bundle`, `assistant`, `auth`) |
| `backend/app/modules/m1_acquisition` | 33 | 6,755 | SEC EDGAR client/parser, Twelve Data, Massive, Treasury, BLS, BEA, OBS-001 filing events, company search/ingest, macro cache |
| `backend/app/modules/m2_validation` | 25 | 2,612 | Canonical ORM models, 3-tier validation engine (`VAL-001..015`), validated-only read facade |
| `backend/app/modules/m3_analysis` | 22 | 1,929 | 26 deterministic financial formulas, trends, immutable snapshot persistence |
| `backend/app/modules/m4_risk` | 23 | 2,331 | 8 deterministic risk rules, `threshold_distances`, config validation |
| `backend/app/modules/m5_peers` | 13 | 967 | Sector peer suggestions, median/range comparison, fiscal/date mismatch flags |
| `backend/app/modules/m6_evidence` | 16 | 1,252 | `CompanyReport` builder, provenance checks, chart series, `export.json`/`export.csv` |
| `backend/app/modules/m7_explain_verify` | 35 | 4,764 | Prompt builder, Gemini/Groq/Local/Fake/Failover adapters, circuit breaker, claim/period/scope verifiers, daily quota, company summary |
| `backend/app/modules/m8_assistant` | 22 | 3,872 | Classifier, `query_guard`, `premise`, 24 `line_items`, draft builder, EN/UR templates, Groq Whisper STT, audio magic-byte validation, immutable history |
| `backend/app/modules/m11_accounts` | 16 | 1,840 | Argon2id auth, HttpOnly cookie sessions, email verify/reset tokens, admin RBAC, API keys, login audit |
| `backend/alembic/versions` | 10 | 862 | Linear reversible migrations `0001_m11_accounts` → `0010_m11_api_keys` |
| `backend/tests` | 167 | 33,194 | Unit (97), integration (19), golden (1), evaluation (16), security (3), architecture (4), invariants (1) |
| `frontend/src` | 151 | 23,930 | React 19 + Vite web app (28 hash views, 1,506-line API client, Recharts, axe/Vitest/Playwright) |
| `mobile/src` | 70 | 8,036 | React Native 0.88 app (20 views, jsdom-mocked tests; no `android/` or `ios/` dirs) |
| `packages/shared/src` | 6 | 431 | `macroPayload`, `searchNotice`, `sourceStatus`, `formatDate`, `initI18n` |
| `packages/i18n/src` | 2 | 23 | Plus `en.json` & `ur.json` (**1,538 flat keys each**, exact parity, 0 empty) |
| `packages/api-types` | — | generated | `generated.ts` from `backend/openapi.json` (43 paths, 50 ops) |

## Entry Points & Key Scripts
- Backend ASGI: `backend/app/main.py` (`create_app()`, `app`)
- Frontend Web: `frontend/src/main.tsx` → `frontend/src/App.tsx`
- Mobile RN: `mobile/index.js` → `mobile/App.tsx`
- Management / Ops: `run.sh`, `Makefile`, `docker-compose.yml`, `infra/{Dockerfile.backend,Dockerfile.frontend,Dockerfile.frontend-prod,nginx-frontend.conf}`
- Backup / Recovery: `scripts/db_backup.py` (core lib), `scripts/backup_db.py`, `scripts/restore_db.py` (thin CLI wrappers)
- Verification / Tooling: `scripts/recompute_from_bundle.py`, `scripts/run_local_model_check.sh`, `backend/scripts/local_model_check.py`, `backend/scripts/write_openapi.py`, `frontend/scripts/check-no-sample.mjs`, `analysis/user_study_analysis.py`, `docs/benchmark/{run_deterministic.py,score_answers.py}`

## Domain Config Files (`config/`)
| File | Status / Notes |
|---|---|
| `companies.yaml` | Proposed 30 US companies / 5 sectors (5 prototype: AAPL, MSFT, NVDA, JPM, CAT) |
| `llm.yaml` | `provider: null`, `model: null`, `local.enabled: false` (loopback-only) |
| `metrics.yaml` | `version: "0.1.0"` (drifts from code `FORMULA_VERSION="1.0.0"`), 26 metrics; only `MET-025` has `exclude_sectors: ["Financials"]` |
| `providers.yaml` | `price.provider: none`, precedence `[twelve_data, massive]`, US macro (`BLS 25/day`, `6h pos / 5m neg`), LLM `[gemini, groq]`, `stt_provider: groq` |
| `rate_limits.yaml` | `sec_edgar: 10 req/s`, auth/compute/API-key/body limits (`public_api` is `null`) |
| `risk_rules.yaml` | `0.1.0-provisional`; **all 7 thresholds `null`**; `OBS-001` `lookback_days: null` |
| `sic_sectors.yaml` | **Only 3 `Technology` mappings**; zero `Financials` / `Health Care` / `Consumer` / `Industrials` (`AUD-006`) |

## Empty / Template / Dead Directories
- `backend/app/modules/_template/` — reference vertical slice (unused at runtime).
- `frontend/src/features/analysis/` and `frontend/src/features/evidence/` — `.gitkeep` only (real UI lives inside `features/company/`).
- `backend/app/modules/{m3_analysis,m4_risk,m5_peers}/models.py` — docstring placeholders (tables owned by M2).
- `mobile/android/` and `mobile/ios/` — **do not exist**.
