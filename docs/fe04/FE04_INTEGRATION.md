# FE-04 integration

Baseline: `e7b4494bd7086b4816768ea77dd59997868ddff1` (origin/main at FE-04
start). No backend source, endpoint, schema, seed, migration, provider or
release-status change is in FE-04 scope, and none was made by the
docs/inventory worker. Every integration status in FE04_COVERAGE.json
starts `UNVERIFIED`; `previous_integration` (FULL 55, CLIENT_ONLY 35,
BLOCKED_CONTRACT 102, BLOCKED_DATA 3) is the inherited FE-03/Appendix A
claim to recheck, not an FE-04 result. Real reads and writes verified in
FE-04 so far: **none** — live verification is PENDING the code worker with
an authorized backend. Endpoint names below are grep-verified in
`frontend/src/api/client.ts` at baseline; nothing is guessed, and no
undocumented fallback may be introduced (spec §4).

## Operation map summary — what the client can already call

All paths are `/api/v1/...` through the existing typed client
(`frontend/src/api/client.ts`); components must consume these services, not
fetch ad hoc. Auth/session/CSRF/timeout/refresh behavior is whatever the
existing client implements — PENDING re-verification, do not bypass.

### Health and sources (F07 recovery depends on this)

| Operation            | Client function                       | Notes                                                                                                                                                                          |
| -------------------- | ------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `GET /api/v1/health` | `getHealth()` (`client.ts:1371-1373`) | Exists today; the offline-recovery widget does not call it yet (`FamilyWidgets.tsx:187-196`, finding F07). A healthy server alone does not prove market data refreshed.        |
| Sources status       | `getSources()` (`client.ts:1086`)     | Derives per-source status from the health payload; falls back to honest defaults when health is unreachable. Relevant to ID 05, ADM-06, DEV-01 (CHECK/FULL claims to recheck). |

### Auth and account (IDs 10–14, 125, 126, 130; ADM-01/02)

| Operation                                                | Client function                             |
| -------------------------------------------------------- | ------------------------------------------- |
| `GET /api/v1/auth/me`                                    | `fetchCurrentUser()` (`client.ts:1392`)     |
| `POST /api/v1/auth/register`                             | `registerAccount()` (`client.ts:1407`)      |
| `POST /api/v1/auth/login`                                | `loginAccount()` (`client.ts:1419`)         |
| `POST /api/v1/auth/logout`                               | `logoutAccount()` (`client.ts:1430`)        |
| `PATCH /api/v1/auth/me`                                  | `updateOwnProfile()` (`client.ts:1436`)     |
| `POST /api/v1/auth/password/change`                      | `changeOwnPassword()` (`client.ts:1448`)    |
| `POST /api/v1/auth/password/reset-request`               | `requestPasswordReset()` (`client.ts:1458`) |
| `POST /api/v1/auth/password/reset-confirm`               | `confirmPasswordReset()` (`client.ts:1465`) |
| `POST /api/v1/auth/verify-email`                         | `verifyEmailToken()` (`client.ts:1475`)     |
| `DELETE /api/v1/auth/me`                                 | `deleteOwnAccount()` (`client.ts:1483`)     |
| `GET /api/v1/auth/users?limit&offset` (Admin only)       | `adminListUsers()` (`client.ts:1492`)       |
| `POST /api/v1/auth/users/{user_id}/disable` (Admin only) | `adminDisableUser()` (`client.ts:1502`)     |

### Search and company research (IDs 01, 24, 26, 35, 36, 43–53, 56, 57, 60, 64–70, 72–75, 85–88, 90–98, 112)

| Operation                                                                  | Client function                                                                                                                                                    | Notes                                                                                                                                                                                                                              |
| -------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET /api/v1/acquisition/companies/search?q=...`                           | internal `searchBackendCompanies()` (`client.ts:292-296`), exposed via `searchCompaniesV3()` (`client.ts:1113`) and `searchVerifiedCompanies()` (`client.ts:1137`) | AbortSignal supported; verified-only variant caps report checks at 10 (no batch endpoint, `client.ts:1130-1136` comment). No screener endpoint exists — search must not be presented as screening (F02/F03).                       |
| `GET /api/v1/acquisition/companies/candidates`                             | `listCompanies()` (`client.ts:872`) via `fetchBackendCandidates()` (`client.ts:317`)                                                                               | Company directory source.                                                                                                                                                                                                          |
| Company bundle / report / peers / evidence                                 | `getCompany()` (`client.ts:876`), `getPeers()` (`client.ts:953`), `getFigureEvidence()` (`client.ts:922`)                                                          | Underlying evidence/peers/validation/analysis/risk calls live in the same client; per-operation method/path/auth/error-shape detail is PENDING the full operation map (spec §4) — record it here before claiming FULL for any row. |
| `GET /api/v1/acquisition/macro`                                            | `getMacro()` (`client.ts:1009-1013`)                                                                                                                               | IDs 73/74.                                                                                                                                                                                                                         |
| `GET /api/v1/acquisition/companies/{id}/price`                             | `getLatestPriceInfo()` (`client.ts:1040-1043`)                                                                                                                     | IDs 54/58 remain BLOCKED_DATA by previous claim: price provider not selected; do not relabel or invent (see gaps below).                                                                                                           |
| `GET /api/v1/acquisition/companies/{id}/filing-events`                     | `getFilingEvents()` (`client.ts:1066-1068`)                                                                                                                        | IDs 60/75.                                                                                                                                                                                                                         |
| `POST /api/v1/assistant/companies/{id}/ask`                                | `askAssistant()` (`client.ts:1184`, call at `:1216`)                                                                                                               | IDs 90–96, 98.                                                                                                                                                                                                                     |
| `POST /api/v1/assistant/transcribe`                                        | `transcribeVoice()` (`client.ts:1237-1239`)                                                                                                                        | ID 97; text fallback required.                                                                                                                                                                                                     |
| `GET /api/v1/assistant/history?limit=20&offset=0`                          | `getAssistantHistory()` (`client.ts:1284-1286`)                                                                                                                    | ID 91; login required per project rules.                                                                                                                                                                                           |
| `POST /api/v1/explain/companies/{id}/reports`                              | `explainCompany()` (`client.ts:1268-1270`)                                                                                                                         | No automatic retry on this write.                                                                                                                                                                                                  |
| `GET /api/v1/evidence/companies/{id}/reports/{reportId}/export.{json,csv}` | `downloadEvidenceBundle()` (`client.ts:1303-1313`)                                                                                                                 | ID 112; only approved export capability, withhold unsupported exports rather than assembling reports client-side.                                                                                                                  |

### Explicitly unavailable in the client today (typed stubs, not endpoints)

These return `notAvailable()` in the client and must stay honest
unavailable states until a real contract exists — never local-storage or
guessed-logic substitutes:

| Client function                                                                                           | Stated reason in code                                    |
| --------------------------------------------------------------------------------------------------------- | -------------------------------------------------------- |
| `listSavedAnalyses` / `getSavedAnalysis` / `saveAnalysis` / `deleteSavedAnalysis` (`client.ts:1339-1354`) | "No saved-analyses list endpoint exists yet (D68 scope)" |
| `getOwnership` (`client.ts:1356-1359`)                                                                    | "No 13F backend exists (D67)"                            |
| `getInsiders` (`client.ts:1361-1364`)                                                                     | "No Form 4 backend exists (D67)"                         |
| `getAnalystCounts` (`client.ts:1366-1369`)                                                                | "No analyst-ratings backend exists (D67)"                |

## Missing-contract summary (from FE03_BACKEND_GAPS, carried per-ID)

Source: `docs/fe03/FE03_BACKEND_GAPS.md` (105 interfaces waiting on
services) and the per-ID `remaining_dependency` carried into
FE04_COVERAGE.json. Grouped WORK rows (105 total); each group is a claim to
recheck against the current backend contract, not a settled fact:

| WORK rows | IDs                                                                                                                                                                                                                                                                                                                                                                                          | Missing / blocked dependency (FE-03 wording)                                                                                            |
| --------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| 18        | DEV-02…DEV-19                                                                                                                                                                                                                                                                                                                                                                                | No authorized developer/QA read contract; internal records stay out of product                                                          |
| 13        | FUT-01–07, FUT-09, FUT-11–15                                                                                                                                                                                                                                                                                                                                                                 | Commercial scope separate; no approved published contract/pricing                                                                       |
| 12        | ADM-03–05, ADM-07–15                                                                                                                                                                                                                                                                                                                                                                         | No admin contract for this workspace                                                                                                    |
| 9         | 76–84                                                                                                                                                                                                                                                                                                                                                                                        | Exposure/scenario services are future scope; no client-side simulation                                                                  |
| 8         | 27–34                                                                                                                                                                                                                                                                                                                                                                                        | No indices/sectors/heatmap/movers/calendar contract                                                                                     |
| 6         | 37–42                                                                                                                                                                                                                                                                                                                                                                                        | No screener/saved-screen/Shariah/dividend-discovery contract                                                                            |
| 6         | 106–111                                                                                                                                                                                                                                                                                                                                                                                      | No report builder/saved-report contract                                                                                                 |
| 6         | 113–118                                                                                                                                                                                                                                                                                                                                                                                      | No educational-portfolio contract; no seeded holdings                                                                                   |
| 5         | 19–23                                                                                                                                                                                                                                                                                                                                                                                        | No saved-research/activity/feed/notification contract (saved analyses endpoint absent)                                                  |
| 5         | 101–105                                                                                                                                                                                                                                                                                                                                                                                      | No bookmarks/notes/snapshots/alerts contract                                                                                            |
| 4         | 55, 59, 61, 62                                                                                                                                                                                                                                                                                                                                                                               | No dividend/news/governance/ownership (13F/Form 4) contract                                                                             |
| 2         | 54, 58                                                                                                                                                                                                                                                                                                                                                                                       | Price provider not selected (owner/supervisor decision); metrics show not available with reason — BLOCKED_DATA                          |
| 2         | DEV-20, SYS-15                                                                                                                                                                                                                                                                                                                                                                               | FE-03 text "Demonstration retired in FE-02; regression test in shell.test.tsx" — stale/generic, must be rewritten per-ID during recheck |
| 1 each    | 07 support submission; 25 PSX data permission/cohort (BLOCKED_DATA, US data never relabelled); 63 saved-research draft persistence; 65 document viewer/page highlight; 71 saved snapshot list/restore; 89 saved-comparison persistence; 93 document chat/excerpt; 129 notification preferences; FUT-10 API-key backend exists but no authorized frontend key-management surface approved yet | See FE04_COVERAGE.json row                                                                                                              |

FE03_BACKEND_GAPS also notes API-key endpoints exist in the backend while
frontend credential-management wiring needs its own approval — FUT-10 must
not generate or handle live keys in testing, and its route is unresolved
(appendix `#/workspace/api-keys` vs slug `developer-credentials`; see
FE04_FINDINGS cross-cutting observation).

## Rules that bind the fix (spec §4, summary)

- API exists and works → connect it, handle all documented states, verify a
  real response against the rendered result. Empty result ≠ unavailable
  (F11). Missing credentials/permissions/data → distinguish sign-in,
  restricted, no coverage, transient failure; never a fake user or bypass.
- API missing → complete safe client layout/interaction/validation/
  navigation and a typed capability boundary; gate unsupported submissions;
  exact integration gap recorded per row; never one generic unavailable
  page, never an empty shell in navigation, never pretend completeness.
- Client-only only where real user choices/browser capabilities are
  approved; never reclassify a service-owned action as CLIENT_ONLY to
  improve totals. Compound tasks are recorded at operation level.
- Cache keys must include account/tenant/role where necessary, market,
  issuer, period, as-of date, source version, currency, scope and filters;
  clear sensitive caches on logout/role/tenant change; no sensitive local
  persistence for convenience.
- Finance/evidence correctness: timestamps, price basis, currency, unit,
  scale, period and revision semantics come from the server; no
  client-invented metrics, citations, excerpts or verification badges;
  exports only via approved capability.

## Verification status — PENDING

| Item                                                                                                                                        | Status                                                                                                                            |
| ------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| Full operation map (method, path, version, fields, auth/role, validation, pagination, error shape, cache scope, evidence ref per operation) | PENDING — summary above is the starting point, grep-verified only                                                                 |
| Live reads verified against rendered results                                                                                                | PENDING (0 so far; backend not run by docs worker)                                                                                |
| Live writes verified (authorized isolated accounts, reversible only)                                                                        | PENDING (0 so far; no real emails/payments/trades/invites/destructive ops)                                                        |
| Partial capabilities per row (supported section works while another is blocked)                                                             | PENDING per-ID in FE04_COVERAGE.json                                                                                              |
| Integration status per row moved off UNVERIFIED with evidence                                                                               | PENDING — validator requires evidence_refs + service_calls for FULL                                                               |
| Startup/discovery record (env keys, base URL, documented non-mutating backend run path or already-running authorized instance)              | PENDING — record exact configuration checks and any connectivity failure here; never start prohibited jobs, migrations or seeding |

## Final

Offline recovery now calls GET /api/v1/health via getHealth(signal) with timeout and distinguishes offline/unreachable/401/403/reachable. No new endpoints guessed; blocked operations remain gated with exact gaps in coverage remaining_dependency.
