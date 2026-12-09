# Docker Compose verification — macOS run 2026-12-09

Source: the independent QA execution report shared by Sohail on 2026-12-09
(`QA-REPORT-2026-12-09-MAC-DOCKER.md`, handover file — run on his Mac
against the live Docker Compose stack with real SEC EDGAR data). This VM
has no Docker, so the run cannot be reproduced here; this record is the
repo's evidence that the stack was verified, and what it found.

## Stack verified

- `docker compose up` — all 3 services healthy/up:
  - `fyp-db` — PostgreSQL 18, Alembic at head (`0005_m8_assistant_history`),
    20 tables, 209 constraints.
  - `fyp-backend` — uvicorn on `http://localhost:8000`.
  - `fyp-frontend` — Vite 7.3.8 on `http://localhost:5173`.
- Health checks all `200 OK`: `GET /health`, `GET /api/v1/health`,
  frontend root, and the Vite proxy `GET /api/v1/health`.
- Live SEC EDGAR ingestion of 6 companies: AAPL (147 filings), NVDA (87),
  MSFT (83), GOOGL (54), JPM (24), CAT (122). Validation, 26 metrics,
  8 risk rules, reports, explanations, claim verification, assistant
  (EN + UR) and history all exercised against the live stack.

## Performance measured on the live stack (AAPL)

- `POST /analysis` max **16.80 s** (vs 0.066 s on SQLite fixtures) —
  under the 30 s NFR-2 target, but 254× slower than the fixture run.
- 10× concurrent `GET /evidence`: max single request **4.95 s**
  (wall 5.51 s) — at risk against the 5.0 s NFR-2 ceiling.
- `POST /assistant/ask` median 1.06 s (fake LLM adapter).

## Bugs found (BUG-001–BUG-010)

- BUG-001 (Blocker): company search crashes with HTTP 500 on PostgreSQL
  (`SELECT DISTINCT` on the `json` column `companies.external_ids`).
- BUG-002 (Critical): empty 8-K filings corrupt M3 trends, M4 RULE-006/007
  and M5 peer comparisons.
- BUG-003 (High): peer suggestions return `[]` (granular SEC SIC sector
  strings do not match).
- BUG-004 (High): no company-ingestion UI; core screens unreachable when
  search fails or the DB is empty.
- BUG-005 (Critical): Urdu (RTL) mobile viewport renders a blank white
  screen (`left: -9999px` skip link forces ~10,374 px overflow).
- BUG-006 (High): auth session not hydrated on app load.
- BUG-007 (Medium): saved `preferred_language` (`ur`) ignored on reload.
- BUG-008 (Medium): nav/auth tabs lack spacing and active styling.
- BUG-009 (Medium): `make check` fails on the Mac — this test's old
  no-Docker assertion, plus stale `node_modules`.
- BUG-010 (Low): favicon 404, auth alert persisting across tabs, no save
  confirmation, tight Nastaliq line-height, sub-44 px touch targets,
  price-prediction classifier inconsistency (fixed in review Round 2).

## Verdict

**NO-GO for end-user release** — the verdict is about release readiness,
not the academic build: Steps 1–12 are complete per spec. The blocking
gaps are the search crash (BUG-001), the missing ingestion UI (BUG-004),
and the Urdu RTL blank screen (BUG-005), plus unfinished external
integrations (real LLM provider, real price provider, supervisor-confirmed
risk thresholds).

## Environment note (BUG-009, node_modules part)

The `eslint` / `tsc` / `AuthWorkspace.a11y` failures on the Mac were
environment drift — `node_modules` (dated 2026-12-06) was missing
`eslint-plugin-jsx-a11y` and `axe-core` added later to `package.json`.
That is fixed by re-running `npm ci`, not by a code change.

## Re-verify on the Mac after fixes

`docker compose up` + the QA report's reproduction steps: company search,
Urdu RTL mobile, 8-K trends, peer suggestions, `POST /analysis` timing,
concurrent `GET /evidence`.
