---
id: DOC-API
title: API Design
version: 0.2
status: draft
owner: TODO
last_updated: 2026-12-06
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

## Module APIs (FR-22.1, FR-22.2)
- Every module has one public interface: `api.py` only. No module reaches into
  another module's internals. Import-linter checks the direction
  (m1 → m2 → m3 → m4, m5 → m6 → m7 → m8, never backwards; M11 cross-cutting).
- Each service has its own API: metrics (M3), risk rules (M4), peer comparison (M5),
  evidence and reports (M6), explanation and verification (M7), assistant (M8),
  interface (M9), accounts (M11), documentation (FR-21, served through M9).
- A module can be used on its own. If one module is broken or missing, the rest
  still work (fault isolation).

## Endpoints (planned)
- `GET /health` — returns OK. (Built in Phase 6.)
- Auth (FR-19, M11): register, login, logout, profile, password change, password reset.
  `TODO`: exact paths, once `docs/04-specs/auth.md` is approved.
- Analysis, peers, evidence, assistant: `TODO`, once the module specs exist.
- All endpoints live under `/api/v1/`. `TODO`: exact paths per module, once the
  module specs exist.

## Authentication and API keys (FR-22.4, NFR-5)
- API keys are created per user/account, stored hashed (never in plain text),
  never logged, can be revoked and re-created.
- A key is sent only in a header (for example `Authorization: Bearer <key>`),
  never in a URL.
- API keys follow the same rules as passwords and tokens (NFR-5).
- Login is required for saved analyses and assistant history.
- Rate limiting applies to API-key use as well as to login attempts.

## Rate limiting and usage logging
- Rate limits live in config, not in code. Usage per key is logged (NFR-9),
  so limits and later sharing/selling can be built on the same records.
- `TODO(supervisor)`: rate-limit numbers. No number is invented here.

## Rules
- Every API input is checked against a typed schema.
- Login is required for saved analyses and assistant history.
- No personal user data is sent to the LLM.
- The API never exposes what the rules forbid (FR-22.6): no advice, no prediction,
  no trading, and no raw data that the source licence forbids sharing — only
  calculated metrics, reports and verified explanations, with provenance.
