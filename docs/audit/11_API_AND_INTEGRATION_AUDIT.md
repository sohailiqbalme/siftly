# 11 — API & Integration Audit

Machine-readable full OpenAPI dump: [api_inventory.json](file:///Users/canopus/FYP/siftly/docs/audit/api_inventory.json).  
OpenAPI version: `3.1.0` | **43 paths, 50 operations** | `make drift`: **PASS (clean)** | `securitySchemes`: **False** (`security: []` on all 50 operations).

## Operations by Module Tag
| Tag | Ops | Auth Enforced in Router? | Notes |
|---|---:|---|---|
| `system` | 2 | None | `/health` (unversioned) and `/api/v1/health` (booleans only) |
| `acquisition` | 7 | **None** (`AUD-016`) | Search (200 degraded / 503), candidates, ingest, statements, macro, price, filing-events |
| `validation` | 3 | **None** (`AUD-016`) | `POST /all`, `POST /companies/{id}`, `GET /companies/{id}/report` |
| `analysis` | 3 | **None** (`AUD-016`) | `POST /companies/{id}`, `GET /companies/{id}`, `GET .../metrics/{metric_id}` |
| `risk` | 3 | **None** (`AUD-016`) | `POST /companies/{id}`, `GET /companies/{id}`, `GET .../rules/{rule_id}` |
| `peers` | 3 | **None** (`AUD-016`) | `GET /suggestions`, `POST /companies/{id}`, `GET /companies/{id}` |
| `evidence` | 5 | Mixed: `export.{json,csv}` **Cookie auth**; report/figure reads & `POST` **None** (`AUD-016`) | Immutable ETag/304 headers on GETs |
| `explain` | 3 | **None** (`AUD-016`) | Can trigger live LLM calls without login |
| `assistant` | 5 | **Cookie auth** on all 5 | Ask, voice, transcribe, history list (paginated), history item |
| `auth` | 16 | Mixed: public register/login/reset/verify; Cookie on me/logout/pw/api-keys; Admin on users; API key on `/api-keys/verify` | **No `responses={}` declarations** → OpenAPI hides 400/401/403/404/409/429 (`AUD-044`) |

## Unused OpenAPI Endpoints (No Web or Mobile Caller)
- `GET /api/v1/acquisition/companies/{company_id}/statements`
- `GET /api/v1/analysis/companies/{company_id}/metrics/{metric_id}`
- `POST /api/v1/assistant/companies/{company_id}/voice` (clients use `/transcribe` + `/ask`)
- `GET|POST /api/v1/auth/api-keys`, `GET /api/v1/auth/api-keys/verify`, `DELETE /api/v1/auth/api-keys/{key_id}`
- `POST /api/v1/explain/verify`
- `GET /api/v1/risk/companies/{company_id}/rules/{rule_id}`
- `POST /api/v1/validation/all`
- `GET /api/v1/validation/companies/{company_id}/report`

## Integration & Contract Issues
- `AUD-044` (P3): OpenAPI lacks `securitySchemes` and M11 error status codes.
- `AUD-045` (P3): `AskRequest.peer_company_ids` lacks per-item min/max length bounds (unlike M5).
- `AUD-050` (P3): Mobile calls unversioned `GET /health` instead of `/api/v1/health`; web `client.ts` hand-types 5 responses instead of importing `generated.ts`.
- `AUD-038` (P2): `downloadEvidenceBundle()` bypasses `requestJson` (no timeout, no `Retry-After`, loses HTTP status on non-JSON errors).
- `AUD-020` (P1): `frontend/src/api/client.ts:401` hardcodes `market_code: "US"`.
