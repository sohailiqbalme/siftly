---
id: DOC-API
title: API Design
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# API Design

## Base
FastAPI backend. One standard error response shape for the whole API. Structured logs (JSON)
with a request ID. OpenAPI is generated from the app (`make openapi`). Frontend types are
generated from the OpenAPI file (`make types`), never edited by hand.

## Endpoints (planned)
- `GET /health` — returns OK. (Built in Phase 6.)
- Auth (FR-19, M11): register, login, logout, profile, password change, password reset.
  `TODO`: exact paths, once `docs/04-specs/auth.md` is approved.
- Analysis, peers, evidence, assistant: `TODO`, once the module specs exist.

## Rules
- Every API input is checked against a typed schema.
- Login is required for saved analyses and assistant history.
- No personal user data is sent to the LLM.
