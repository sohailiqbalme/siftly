---
id: DOC-ADR-0011
title: Package manager and project tooling choices
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# ADR-0011: Package manager and project tooling choices
Status: proposed
Date: 2026-12-06
## Context
Chosen in Phase 3. Versions are pinned in uv.lock / package-lock.json.
## Decision
Backend: uv, Python 3.12.3, FastAPI 0.165.2, Pydantic 2.12.5, Ruff, mypy strict, pytest, import-linter, Alembic. Frontend: Vite, React 19.2.1, TypeScript 5.9.3, ESLint, Prettier, Vitest, react-i18next, openapi-typescript. Mobile: React Native 0.83.0. See AGENTS.md for the pinned table.
## Why
See Context. This decision follows the SRS Word file and the panel rulings where they apply.
## Consequences
Confirm with the team. Charting library and E2E test tools are still open (ADR-0012).
