# FE-02 evidence — real backend integration

Date: 2026-12-25 (probe ~09:29 UTC / 14:29 PKT). Worktree `~/workspace/siftly-frontend-195`, HEAD `59eb74a` (backend = main; frontend redesign uncommitted, untouched by this task). Sources: `backend/openapi.json` (title "AI-Based Investment Analysis", version 0.1.0) + a live disposable local run. No backend/frontend source modified, nothing committed/pushed. No secrets, tokens, cookie values, or passwords in this report.

## 1. Endpoint inventory (OpenAPI)

**43 paths, 50 operations.** Group counts: auth 10, api-keys 4, admin 2, companies/search/acquisition 5, filing events 1, macro 1, analysis 3, risk 3, peers 3, evidence/report 5, explain/verify 3, validation 3, assistant/voice 5, sources/health 2.

Notes for frontend wiring:

- There is **no `/admin/*` prefix**: admin is `GET /api/v1/auth/users` + `POST /api/v1/auth/users/{user_id}/disable` (role-gated).
- There is **no standalone sources endpoint**: source configuration is embedded in the health payload (`sources.edgar/price/macro/llm/voice`, booleans only). Live probe of `/api/v1/sources` returned 404.
- There is **no companies list endpoint**: discovery is `companies/search?q=` plus `companies/candidates` (proposed ticker config, not company records). Live probe of `GET /api/v1/acquisition/companies` returned 404.
- Analysis, risk, peers, evidence all follow **POST = run/compute (201), GET = latest stored result** for a `{company_id}`; there is no list/history endpoint for reports (only assistant history is listable).
- OpenAPI under-documents auth errors: e.g. `GET /auth/me`, `GET /auth/users`, `GET /auth/api-keys` document only 200 (users also 422), yet live calls returned 401/403 (below). Frontend must handle 401/403 on every authenticated route regardless of schema. Error body shape (live): `{error, message, message_ur, request_id}` — bilingual, stable `error` code.
- Auth is a session **cookie** (login sets it; no token in JSON body). API keys are a separate per-user mechanism under `/auth/api-keys`.

| Group | Method | Path | Documented responses | Success schema |
|---|---|---|---|---|
| auth | DELETE | `/api/v1/auth/me` | 200,422 | AuthMessageResponse |
| auth | GET | `/api/v1/auth/me` | 200 | AuthUserResponse |
| auth | PATCH | `/api/v1/auth/me` | 200,422 | AuthUserResponse |
| auth | POST | `/api/v1/auth/login` | 200,422 | AuthUserResponse |
| auth | POST | `/api/v1/auth/logout` | 200 | AuthMessageResponse |
| auth | POST | `/api/v1/auth/password/change` | 200,422 | AuthMessageResponse |
| auth | POST | `/api/v1/auth/password/reset-confirm` | 200,422 | AuthMessageResponse |
| auth | POST | `/api/v1/auth/password/reset-request` | 200,422 | AuthMessageResponse |
| auth | POST | `/api/v1/auth/register` | 201,422 | AuthUserResponse |
| auth | POST | `/api/v1/auth/verify-email` | 200,422 | AuthUserResponse |
| api-keys | DELETE | `/api/v1/auth/api-keys/{key_id}` | 200,422 | AuthMessageResponse |
| api-keys | GET | `/api/v1/auth/api-keys` | 200 | ApiKeyListResponse |
| api-keys | GET | `/api/v1/auth/api-keys/verify` | 200 | AuthUserResponse |
| api-keys | POST | `/api/v1/auth/api-keys` | 201,422 | ApiKeyCreatedResponse |
| admin | GET | `/api/v1/auth/users` | 200,422 | UserListResponse |
| admin | POST | `/api/v1/auth/users/{user_id}/disable` | 200,422 | AuthUserResponse |
| companies/search/acquisition | GET | `/api/v1/acquisition/companies/candidates` | 200 | CandidateListResponse |
| companies/search/acquisition | GET | `/api/v1/acquisition/companies/search` | 200,429,503,422 | CompanySearchResponse |
| companies/search/acquisition | GET | `/api/v1/acquisition/companies/{company_id}/price` | 200,422 | LatestPriceResponse |
| companies/search/acquisition | GET | `/api/v1/acquisition/companies/{company_id}/statements` | 200,422 | CompanyStatementsResponse |
| companies/search/acquisition | POST | `/api/v1/acquisition/ingest` | 200,422 | IngestionResponse |
| filing events | GET | `/api/v1/acquisition/companies/{company_id}/filing-events` | 200,422 | FilingEventCheck |
| macro | GET | `/api/v1/acquisition/macro` | 200,422 | MacroSnapshot |
| analysis | GET | `/api/v1/analysis/companies/{company_id}` | 200,404,422 | array[] |
| analysis | GET | `/api/v1/analysis/companies/{company_id}/metrics/{metric_id}` | 200,404,422 | MetricResult |
| analysis | POST | `/api/v1/analysis/companies/{company_id}` | 201,404,429,422 | MetricCalculationResponse |
| risk | GET | `/api/v1/risk/companies/{company_id}` | 200,404,422 | array[] |
| risk | GET | `/api/v1/risk/companies/{company_id}/rules/{rule_id}` | 200,404,422 | RiskFinding-Output |
| risk | POST | `/api/v1/risk/companies/{company_id}` | 201,404,422,429 | RiskEvaluationResponse |
| peers | GET | `/api/v1/peers/companies/{company_id}` | 200,404,422 | PeerComparison |
| peers | GET | `/api/v1/peers/companies/{company_id}/suggestions` | 200,404,422 | array[] |
| peers | POST | `/api/v1/peers/companies/{company_id}` | 201,404,422,429 | PeerComparisonResponse |
| evidence/report | GET | `/api/v1/evidence/companies/{company_id}` | 200,404,422 | CompanyReport |
| evidence/report | GET | `/api/v1/evidence/companies/{company_id}/reports/{report_id}/export.csv` | 200,401,404,422 | [] |
| evidence/report | GET | `/api/v1/evidence/companies/{company_id}/reports/{report_id}/export.json` | 200,401,404,422 | EvidenceBundle |
| evidence/report | GET | `/api/v1/evidence/companies/{company_id}/reports/{report_id}/figures/{figure_id}` | 200,404,422 | Evidence |
| evidence/report | POST | `/api/v1/evidence/companies/{company_id}` | 201,404,422,429 | ReportBuildResponse |
| explain/verify | POST | `/api/v1/explain/companies/{company_id}/findings/{rule_id}` | 200,404,422,429 | VerifiedExplanation |
| explain/verify | POST | `/api/v1/explain/companies/{company_id}/reports` | 200,404,422,429 | VerifiedExplanation |
| explain/verify | POST | `/api/v1/explain/verify` | 200,429,422 | VerifiedExplanation |
| validation | GET | `/api/v1/validation/companies/{company_id}/report` | 200,404,422 | DataQualityReport |
| validation | POST | `/api/v1/validation/all` | 200,429 | ValidationBatchResponse |
| validation | POST | `/api/v1/validation/companies/{company_id}` | 200,404,429,422 | DataQualityReport |
| assistant/voice | GET | `/api/v1/assistant/history` | 200,401,422 | array[] |
| assistant/voice | GET | `/api/v1/assistant/history/{entry_id}` | 200,401,404,422 | AssistantHistoryEntry |
| assistant/voice | POST | `/api/v1/assistant/companies/{company_id}/ask` | 200,401,404,422,429 | AssistantAnswer |
| assistant/voice | POST | `/api/v1/assistant/companies/{company_id}/voice` | 200,401,404,422,429,503 | AssistantAnswer |
| assistant/voice | POST | `/api/v1/assistant/transcribe` | 200,401,404,422,429,503 | TranscribeResponse |
| sources/health | GET | `/api/v1/health` | 200 | HealthResponse |
| sources/health | GET | `/health` | 200 | HealthResponse |

## 2. Live disposable run

Setup (all disposable, cleaned up): main-repo venv Python 3.12.3 (FastAPI 0.165.2, uvicorn 0.55.0, Alembic 1.20.1, SQLAlchemy 2.1.10); `DATABASE_URL=sqlite:////tmp/fe02.db`; `APP_ENV=development`; `AUTH_COOKIE_SECURE=false`; `AUTH_REQUIRE_VERIFIED_EMAIL=false`; a local-test `SEC_USER_AGENT`; **all provider keys blank** (Twelve Data, Massive, BLS, BEA, Gemini, Groq, local-server) and no price provider selected — i.e. no real secret was needed or used; settings have fake dev defaults and missing keys are designed to fail closed. `alembic upgrade head` succeeded on the temp SQLite DB (14 migrations, `0001_m11_accounts` → `0014_rm06_item_durations`). Uvicorn served `app.main:app` on `127.0.0.1:8791`; server killed and temp DB/cookie files deleted afterwards (port verified closed).

| # | Call | Status | Key response fields (values summarised) |
|---|---|---|---|
| 1 | `GET /api/v1/health` | 200 | `status="ok"`; `sources.edgar.configured=true`; `price={configured:false, provider:null, state:"none", reason:"no_price_provider_selected"}`; `macro={configured:false, treasury:true, bls:true, bea:false}`; `llm={configured:false, gemini:false, groq:false}`; `voice.configured=false` |
| 2 | `GET /health` | 200 | Same payload as #1 |
| 3 | `GET /api/v1/sources` (probe) | 404 | `error="not_found"`, bilingual message, `request_id` — confirms no standalone sources route |
| 4 | `GET /api/v1/acquisition/macro?market=US` | 200 | `indicators=[]` (0), `unavailable=[9]`, `market_code="US"`, `attributions=[3]`, `contract_version="1.0.0"`. Unavailable: Treasury×3 + BLS×3 `reason_code="source_unavailable"`, BEA×3 `"not_configured"` (ids: treasury_2y, treasury_10y, treasury_10y_2y_spread, cpi_yoy, core_cpi_yoy, unemployment_rate, real_gdp_growth, pce_yoy, core_pce_yoy) |
| 5 | `GET /api/v1/acquisition/macro?market=PK` | 200 | `indicators=[]`, `unavailable=[9]`, all `reason_code="unsupported_market"` — US series are not relabelled as PK |
| 6 | `GET /api/v1/acquisition/companies` (probe) | 404 | `error="not_found"` — confirms no companies list route |
| 7 | `GET /api/v1/acquisition/companies/candidates` | 200 | `status="proposed"`, `prototype_test_set=[5 tickers]`, `sectors` = 5 sectors × 6 tickers (30 total). Tickers only, no `company_id`s |
| 8 | `GET /api/v1/acquisition/companies/search?q=Apple` | 503 | `error="provider_unavailable"`, bilingual retry message, `request_id`. Server log: "company directory search failed (provider_unavailable)" — honest degradation, **not** a false empty list |
| 9 | `GET .../search?q=<nonsense>` | 503 | Same `provider_unavailable` (directory unreachable, so no-match cannot be distinguished in this environment) |
| 10 | `GET /api/v1/auth/me` (no session) | 401 | `error="unauthorized"` |
| 11 | `POST /api/v1/auth/register` (disposable user) | 201 | `user={id, name, email, role:"User", bio:"", language_preference:"en", email_verified:false, is_active:true, created_at}`; no session cookie issued by register |
| 12 | `POST /api/v1/auth/login` | 200 | Same `user` object; session cookie set (value not recorded). Login succeeded with `email_verified:false` because `AUTH_REQUIRE_VERIFIED_EMAIL=false` |
| 13 | `GET /api/v1/auth/me` (session) | 200 | Same `user` object, `role:"User"` |
| 14 | `GET /api/v1/assistant/history` (session) | 200 | `[]` — empty list for a fresh user |
| 15 | `GET /api/v1/auth/users` (normal user) | 403 | `error="forbidden"` — admin gate works as expected |
| 16 | `GET /api/v1/auth/api-keys` (session) | 200 | `keys=[]` |
| 17 | `POST /api/v1/auth/logout` | 200 | `message="Logged out successfully."` + `message_ur`; session cookie cleared |
| 18 | `GET /api/v1/auth/me` (after logout) | 401 | `error="unauthorized"` — session really invalidated |

Interpretation / caveats:

- **Auth + session + role gate + assistant-history + api-keys list are proven working end-to-end** against a fresh migrated DB.
- **Search and macro could not reach their external providers from this VM** (SEC directory, US Treasury, BLS all transient/unavailable; BEA unconfigured). The backend degraded honestly in both cases: search → bilingual 503 `provider_unavailable` (never fake-empty), macro → 200 with 0 indicators + 9 per-indicator `unavailable` reason codes. This is evidence of the degradation contract, not evidence that production providers are down; re-probe search/macro from an environment with provider egress + real keys before claiming live data.
- `edgar.configured=true` only means a `SEC_USER_AGENT` is present; it does not prove EDGAR reachability (search just failed). Frontend source cards must not read "configured" as "working".
- With no price provider and no LLM/voice keys, price/assistant-ask/voice/transcribe/explain flows were **not** exercised live; their contracts exist in OpenAPI only (voice/transcribe document 503 for unconfigured). Company-scoped flows (analysis/risk/peers/evidence/filing-events/statements/price) also were not exercised because the fresh DB has no ingested company and search/ingest need provider egress — no `company_id` was available. Do not claim those as live-verified.

## 3. Absent contracts (confirmed)

Searched all of `backend/openapi.json` (paths, schemas, descriptions) and probed live where noted:

- **Ownership / insiders / analyst: absent.** Zero occurrences of `ownership`, `insider`, `analyst`, `shareholder` in the entire OpenAPI document. No endpoints, no schemas. Any frontend ownership/insider/analyst view has no backend contract today and must stay demo-labelled or be removed.
- **Saved / watchlist: absent.** No saved-companies, watchlist, bookmark, or portfolio endpoint/schema (`watchlist`, `bookmark`, `portfolio` = 0 occurrences; `saved` appears only in prose about saved report snapshots / assistant history). No "my saved reports" list either — evidence is latest-by-company + export by `report_id` only.
- **Companies list / company detail: absent** (live 404, #6). Only search, candidates (ticker config), and per-company sub-resources (statements, price, filing-events). No `GET /companies/{id}` profile endpoint.
- **Standalone sources/status: absent** (live 404, #3) — use health's embedded `sources`.
- **Admin namespace: absent** as a prefix; only the two role-gated `/auth/users*` operations. No admin stats, audit-log, source-management, or job endpoints.
- **Also absent (0 occurrences):** notifications, alerts, news, dividends, earnings calendar, sentiment, forecasts. No price-history/chart-series endpoint (only latest price; `ChartSeries` schema exists inside report payloads). No peer "compare arbitrary tickers" endpoint beyond peers run/latest/suggestions for a stored company.
- **Present but easy to miss:** filing events (`GET .../companies/{company_id}/filing-events` → `FilingEventCheck`), validation/data-quality (3 ops), explain/verify (3 ops), voice ask + transcribe (documented 503 when unconfigured), report export CSV/JSON + per-figure evidence.

## Summary counts

- OpenAPI: **43 paths / 50 operations** in 14 groups (largest: auth 10).
- Live probe: **18 calls** — 10× 200, 1× 201, 2× 401 (expected), 1× 403 (expected), 2× 404 (absent-route probes), 2× 503 (honest provider degradation: search ×2). Macro degraded inside a 200 (0/9 indicators available).
- Absent-contract areas confirmed: ownership, insiders, analyst, saved/watchlist/portfolio, companies list/detail, standalone sources, admin namespace, notifications/alerts/news/dividends/earnings/sentiment/forecast, price history.
- Cleanup: uvicorn killed, `/tmp/fe02.db` and probe files deleted, port 8791 closed. Only file written: this report.
