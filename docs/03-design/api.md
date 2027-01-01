---
id: DOC-API
title: API Design
version: 0.3
status: draft
owner: TODO
last_updated: 2026-12-09
---

# API Design

## Status
API-first design (FR-22, SRS section 3.1). Every module (M1–M11) exposes its own
public API. The web app and the mobile app use the same API. Outside users can use
it later. Selling or sharing API access, payment, billing and a public API
marketplace are NOT built now (FR-22.5) — the design only makes them possible later.

## Base
FastAPI backend. Versioned: v1, version in the URL (`/api/v1/...`).
One standard bilingual error response shape (`error`, `message`, `message_ur`, `request_id`) for the whole API. Structured logs (JSON) with a unified request ID (`X-Request-Id` matches log `request_id`). OpenAPI is generated from the app (`make openapi`). Shared TypeScript API types are generated into `packages/api-types/src/generated.ts` (`make types`) for both web and mobile, never edited by hand.

## Contract Versioning (`backend/app/contracts/`)
Every shared Pydantic contract carries `contract_version = "1.0.0"` (see `docs/04-specs/contracts.md`). Any breaking field removal or semantic change bumps the version and is recorded in `CHANGELOG.md`.

## Module APIs (FR-22.1, FR-22.2)
- Every module has one public interface: `api.py` only. No module reaches into
  another module's internals. Import-linter checks the direction
  (m1 → m2 → m3 → m4, m5 → m6 → m7 → m8, never backwards; M11 cross-cutting).
- Each service has its own API: metrics (M3), risk rules (M4), peer comparison (M5),
  evidence and reports (M6), explanation and verification (M7), assistant (M8),
  interface (M9), accounts (M11), documentation (FR-21, served through M9).
- A module can be used on its own. If one module is broken or missing, the rest
  still work (fault isolation).

## Endpoints
- `GET /health` and `GET /api/v1/health` — returns OK plus `sources`:
  configured booleans per source (EDGAR keyless; price provider selected +
  key present; macro Treasury/BLS keyless + BEA key, per-part flags so the
  card can read Partially live; LLM Gemini/Groq keys; voice Groq key).
  Booleans only — key values are never returned.
- **Auth (FR-19, M11 — implemented under `/api/v1/auth`):**
  - `POST /api/v1/auth/register` (public) — create account + send verification token
  - `POST /api/v1/auth/login` (public, rate-limited) — verify credentials, set `HttpOnly` cookie
  - `POST /api/v1/auth/logout` (user) — revoke session server-side, clear cookie
  - `POST /api/v1/auth/password/change` (user) — verify old password, update hash
  - `POST /api/v1/auth/password/reset-request` (public, rate-limited) — request reset link (identical response either way)
  - `POST /api/v1/auth/password/reset-confirm` (public) — confirm single-use token, set new password
  - `POST /api/v1/auth/verify-email` (public) — confirm single-use verification token
  - `GET /api/v1/auth/me`, `PATCH /api/v1/auth/me`, `DELETE /api/v1/auth/me` (user) — own profile & deletion
  - `GET /api/v1/auth/users`, `POST /api/v1/auth/users/{id}/disable` (Admin only) — list users and disable account (disabling also revokes the user's API keys)
  - `POST /api/v1/auth/api-keys` (user, per-IP rate limited) — issue an API key (`{"name": "..."}`); 201 returns the plaintext `api_key` exactly once plus metadata; only the SHA-256 hash is stored (FR-22.4)
  - `GET /api/v1/auth/api-keys` (user) — own keys, metadata only (`id`, `name`, `key_prefix`, `created_at`, `last_used_at`, `revoked_at`); never the plaintext or hash
  - `DELETE /api/v1/auth/api-keys/{key_id}` (user, per-IP rate limited) — revoke own key (idempotent); another user's key or an unknown id returns `404`
  - `GET /api/v1/auth/api-keys/verify` (API key header) — return the key owner's profile; revoked/unknown/missing key returns `401` `invalid_api_key` (standard bilingual shape)
- **Acquisition (FR-1, FR-2, FR-3, M1 — implemented under `/api/v1/acquisition`):**
  - `GET /api/v1/acquisition/companies/search?q=...` — search companies by name or ticker (`Company` contracts)
  - `GET /api/v1/acquisition/companies/candidates` — list proposed 30-company / 5-sector config (`status: proposed`)
  - `POST /api/v1/acquisition/ingest` — idempotent filing + price ingestion returning `DataQualityReport` (unauthenticated, per-IP rate limited only; auth decision needed before public deployment, D100). The exchange MIC is never defaulted (no US → XNAS): state `exchange_mic`/`exchange_name`, or it resolves from SEC submissions directory data / a stored instrument; unresolved → statements ingest, no bars, `EXCHANGE_MIC_UNRESOLVED` flag, `instrument: null`
  - `GET /api/v1/acquisition/companies/{company_id}/statements` — list stored canonical `FinancialStatement`s
  - `GET /api/v1/acquisition/companies/{company_id}/price` — latest validated bar's as-of labelling only (trade date, provider, currency, exchange, adjustment, retrieved-at, staleness; raw close never returned, D99), or 404 when no validated bar is stored (free EOD adapters, D94)
  - `GET /api/v1/acquisition/companies/{company_id}/filing-events` — latest OBS-001 filing-event evidence (NT 10-K/NT 10-Q, 8-K Item 4.01/4.02; dated events + SEC filing links, checked date range on `none_found`, `not_available` when never checked; observation only, no score/advice, supervisor approval pending D102), or 404 for an unknown company. Ingest responses also carry the fresh check as `filing_events`
  - `GET /api/v1/acquisition/macro` — Treasury/BLS/BEA macro indicators with source, period, observed date and derived flag; unavailable indicators listed with reason (D95)
- **Validation (FR-3, FR-22, M2 — implemented under `/api/v1/validation`):**
  - `POST /api/v1/validation/companies/{company_id}` — run 3-tier validation on canonical DB rows, store D1 outcomes, return `DataQualityReport` (`404` standard error if unknown)
  - `POST /api/v1/validation/all` — validate all persisted companies and return batch `DataQualityReport`s
  - `GET /api/v1/validation/companies/{company_id}/report` — fetch the latest persisted `DataQualityReport`
- **Analysis (FR-4, FR-22, M3 — implemented under `/api/v1/analysis`):**
  - `POST /api/v1/analysis/companies/{company_id}` (201) — calculate and persist metrics for a company, returns `MetricCalculationResponse` (`snapshot_id`, `company_id`, `results`) (`404` standard error if unknown)
  - `GET /api/v1/analysis/companies/{company_id}` — latest persisted metrics (trends re-derived from the previous period's row)
  - `GET /api/v1/analysis/companies/{company_id}/metrics/{metric_id}` — latest persisted value of one metric
- **Risk (FR-5, FR-6, FR-22, M4 — implemented under `/api/v1/risk`):**
  - `POST /api/v1/risk/companies/{company_id}` (201) — evaluate all 8 risk rules for a company and persist them, returns `RiskEvaluationResponse` (`snapshot_id`, `company_id`, `findings`) (`404` standard error if unknown; `422` `insufficient_data` if the company has no validated statements)
  - `GET /api/v1/risk/companies/{company_id}` — latest persisted risk findings
  - `GET /api/v1/risk/companies/{company_id}/rules/{rule_id}` — evaluate one rule (no persistence; `404` for an unknown rule)
- **Peers (FR-7, FR-8, FR-22, M5 — implemented under `/api/v1/peers`):**
  - `GET /api/v1/peers/companies/{company_id}/suggestions` — suggest peers from the target company's stored sector (`404` standard error if unknown)
  - `POST /api/v1/peers/companies/{company_id}` (201) — compare the target with the supplied peer list (`{"peer_company_ids": [...], "period_type": "annual"|"quarterly"|null}`; omitted anchors annual whenever the target has an annual statement, so a later quarter never collapses the comparison) and persist the run, returns `PeerComparisonResponse` (`snapshot_id`, `comparison`) (`404` for an unknown company or peer; `422` `validation_error` if the target is its own peer or a peer repeats; `422` `insufficient_data` if a company has no validated statements)
  - `GET /api/v1/peers/companies/{company_id}` — latest persisted peer comparison (median and range only, never ranking)
- **Evidence (FR-9, FR-10, FR-22, M6 — implemented under `/api/v1/evidence`):**
  - `POST /api/v1/evidence/companies/{company_id}` (201) — build a structured company analysis report from the latest persisted M3/M4/M5/M2 runs and persist it, returns `ReportBuildResponse` (`snapshot_id`, `report`) (`404` standard error if unknown; `422` `insufficient_data` if the company has no validated statements)
  - `GET /api/v1/evidence/companies/{company_id}` — latest persisted report (all four sections in fixed order; a missing section is `not_available` with a reason; provenance gaps listed in the data-quality section)
  - `GET /api/v1/evidence/companies/{company_id}/reports/{report_id}/figures/{figure_id}` — full Evidence record for one figure (`metric:{metric_id}:{period_end}`, `finding:{rule_id}`, `peer:{metric_id}`; `404` for an unknown company, report, or figure)
  - `GET /api/v1/evidence/companies/{company_id}/reports/{report_id}/export.json` (user) — download one saved report snapshot as a JSON evidence bundle (`EvidenceBundle`: figures with formula id/version, inputs with source filing/period/filed date, findings with threshold version, validation results + data-quality report, peer median/range; attachment filename; login required — saved-analysis rule; bundle contains no user data and never the raw close, D99 — calculated figures + provider/as-of labelling only; `401` logged out, `404` unknown company/report or a report of another company)
  - `GET /api/v1/evidence/companies/{company_id}/reports/{report_id}/export.csv` (user) — same snapshot as flat CSV (one row per figure input; same auth and D99 rules). Recompute a bundle with `scripts/recompute_from_bundle.py`; see `docs/benchmark/REPRODUCTION.md`
- **Explain (FR-11, FR-13, FR-14, FR-22, M7 — implemented under `/api/v1/explain`; unauthenticated, per-IP rate limited — explain 30/min, verify 60/min, provisional, `config/rate_limits.yaml`):**
  - `POST /api/v1/explain/companies/{company_id}/findings/{rule_id}` — explain one persisted risk finding, verified against its Evidence, returns `VerifiedExplanation` (`answer_text`, `mode`, `claims`, `cited_evidence`, `notice_key`) (`404` standard error if unknown company, rule, or no persisted finding; `422` `insufficient_data` if the company has no validated statements; optional `{"question": "..."}` body — an out-of-scope question returns mode `scope_declined`)
  - `POST /api/v1/explain/companies/{company_id}/reports` — explain the latest report, verified against every figure's Evidence, returns `VerifiedExplanation` (same error shape; a report with no figures returns the deterministic fallback)
  - `POST /api/v1/explain/verify` — verify a caller-supplied draft (`{"statements": [...], "evidence": [...], "findings": [...]}`) against its evidence, returns `VerifiedExplanation` (any blocked claim switches the whole answer to the deterministic template)
- **Assistant (FR-12, FR-13, FR-16, FR-17, M8 — implemented under `/api/v1/assistant`; login required on every endpoint, per-user rate limited — ask 30/min, voice/transcribe share 10/min, provisional):**
  - `POST /api/v1/assistant/ask` (user) — ask a question with the company optional in the body (`{"question": "...", "company_id": null}`): without a company the standalone assistant answers educational/methodology/product-help questions deterministically from the published formula catalogue (`config/metrics.yaml` + registry formula text + glossary wording) and risk-rule config — no LLM, no company figure, English/Urdu/Roman Urdu — and a company-specific question returns an honest not-available answer asking for a company first; with `company_id` it is the company ask below. Returns `AssistantAnswer`; the answer is saved to history either way (standalone rows carry a null `company_id`, migration `0015`)
  - `POST /api/v1/assistant/companies/{company_id}/ask` (user) — ask a question about one company, returns `AssistantAnswer` (verified `VerifiedExplanation` + `history_id` + `input_method`; `404` standard error if unknown; a known company with no validated statements gets a not-available answer naming the prerequisite; an out-of-scope question returns mode `scope_declined`; a question with no supporting evidence returns a "not available" answer, never a guess)
  - `POST /api/v1/assistant/transcribe` (user) — transcribe one voice clip only (`{"audio_base64": "...", "language": "en"|"ur"}`) for the edit-before-ask flow, returns `{"transcript": "...", "language": "..."}`; nothing is asked or saved; `503` `provider_unavailable` when voice is unconfigured
  - `POST /api/v1/assistant/companies/{company_id}/voice` (user) — ask by voice (`{"audio_base64": "..."}`); transcribes through the speech adapter, then the same ask flow, returns `AssistantAnswer` with `speak_text` taken from the verified answer
  - `GET /api/v1/assistant/history` (user) — own question history, owner-scoped (`?limit=20&offset=0`, limit max 100)
  - `GET /api/v1/assistant/history/export.json` (user) — download own history as a minimised JSON attachment (question, answer, language, company, time, cited sources; no user/entry ids)
  - `GET /api/v1/assistant/history/{entry_id}` (user) — one saved entry; another user's entry returns `404`
  - Round 2 (Phase 07-09): ask bodies accept `conversation_id`; the deterministic planner plans and allowlisted read-only tools run for the caller on every ask, the conversation turn (switch/clear/compare/follow-up date/correction/topic) resolves the effective company (a named stored company wins over the selected one; ambiguity clarifies; an unstored named company is not available), and `AssistantAnswer` returns `conversation` (persisted owner-scoped context, action, follow-ups, tools used) plus `follow_ups`. Profit-change questions reconcile reported lines arithmetically with an unexplained residual. Knowledge retrieval is lexical + local TF-IDF (honestly not semantic embeddings); repo-authored entries are labelled internal-use only (project licence not chosen) in tool results and cited evidence. News/macro/PSX tools stay not-available (no licensed source).
  - `GET /api/v1/assistant/history/export` (user) — minimised export of the caller's own history only
  - `POST /api/v1/assistant/history/delete` (user) — delete named entries from the caller's own history only (other users' ids delete nothing)
  - `POST /api/v1/assistant/history/retention/run` (user) — delete the caller's expired history under the provisional retention policy; returns deleted/kept counts
  - `DELETE /api/v1/assistant/history/{entry_id}` (user) — delete one own entry; another user's entry returns `404`

## Authentication and API keys (FR-22.4, NFR-5)
- API keys are **built** (issue D59): a logged-in user issues, lists, and
  revokes keys under `/api/v1/auth/api-keys` (above). The plaintext
  (`sft_...`) is returned exactly once at creation; only its SHA-256 hash
  and a short display prefix are stored (`api_keys` table, migration
  `0010_m11_api_keys`), and the plaintext is never logged. Issue and
  revoke write `login_audit` rows (`api_key_create` / `api_key_revoke`).
  Deleting the account deletes its keys; an Admin disabling an account
  revokes them. Password change/reset do not revoke keys (a key is a
  separate credential the user revokes explicitly) — confirm with the
  supervisor if that policy should change.
- A key is sent only in a header — `X-API-Key: <key>` or
  `Authorization: Bearer <key>` — never in a URL or query string. If both
  headers are present they must agree. Other modules gate endpoints with
  `require_api_key_user` from `m11_accounts/api.py`; a revoked, unknown,
  or disabled-account key returns the same `401` `invalid_api_key`.
- API keys follow the same rules as passwords and tokens (NFR-5).
- Login is required for saved analyses and assistant history.
- Rate limiting: key creation, revocation, and header authentication are
  per-IP rate limited through `check_compute_rate_limit` (sections
  `api_key_create`, `api_key_revoke`, `api_key_auth`). Those sections are
  not in `config/rate_limits.yaml` yet, so provisional in-code defaults
  apply (10/hour create, 30/hour revoke, 60/minute auth) —
  `TODO(supervisor)`: confirm the numbers and move them into config.
  General public-API rate limiting is still unconfigured (see below).

## Rate limiting and usage logging
- Rate limits live in config, not in code. Usage per key is logged (NFR-9),
  so limits and later sharing/selling can be built on the same records.
- **Public-API rate limiting is unconfigured:** `public_api.requests_per_minute`
  in `config/rate_limits.yaml` is `null` (`TODO(supervisor)`), no rate-limit
  middleware runs on the public API, and no limit number may be invented here.
  Only the M11 auth endpoints are rate-limited today (login, reset, verify,
  API-key create/revoke/auth).
  The public-API limit is a supervisor decision (see
  `docs/06-management/pending-decisions.md`, developer finding D-M02).
- `TODO(supervisor)`: rate-limit numbers. No number is invented here.

## Rules
- Every API input is checked against a typed schema.
- Login is required for saved analyses and assistant history.
- No personal user data is sent to the LLM.
- The API never exposes what the rules forbid (FR-22.6): no advice, no prediction,
  no trading, and no raw data that the source licence forbids sharing — only
  calculated metrics, reports and verified explanations, with provenance.
