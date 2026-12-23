# AI-Based Investment Analysis and Decision Support System

FYP F-23-020, IIUI BSCS. Evidence-grounded fundamental analysis for companies in any market (first version: US companies): SEC EDGAR filings, deterministic metrics, risk rules, peer comparison, and an assistant that only explains verified results. Web and mobile, in English and Urdu. Educational only — no investment advice.

## Prerequisites

- Python 3.12
- uv (Python package manager)
- Node 24 (see `.nvmrc`)
- git (to clone the repository)
- Docker with Docker Compose 2.x (required for `make dev` / `docker compose up`;
  Step 5's container setup needs it, and the container start is still unverified — D64)

## How to run it (5 steps)

1. Clone this repository.
2. Copy `.env.example` to `.env` and fill in the real values (never commit `.env`).
3. Run `make setup` to install dependencies. Then install the Playwright
   browser once: `npx playwright install --with-deps chromium` (needed for
   the Playwright smoke tests; CI installs it in its own job).
4. Run `make check` — it must pass before you do anything else. It is the local
   subset of the gates; CI (`.github/workflows/ci.yml`) is the full gate and also
   runs the frontend build, Playwright smoke tests, dependency scans, and the secret scan, which
   `make check` does not run.
5. Run `make dev` (`docker compose up --build`), then open the frontend at
   http://localhost:5173 and check `GET http://localhost:8000/health` (also
   available versioned at `GET http://localhost:8000/api/v1/health`). Compose is
   for local development only — there is no production deployment
   (see `docs/07-delivery/deployment.md`). To serve the production frontend
   build instead, run `docker compose up --build frontend-prod` and open
   http://localhost:8080 (all published dev ports bind `127.0.0.1` only;
   for the isolated local staging stack use
   `STAGING_POSTGRES_PASSWORD='<secret>' docker compose -f docker-compose.staging.yml up --build`;
   for physical mobile-device connectivity see `mobile/README.md` step 4). To run the mobile app instead, see
   `mobile/README.md` (`npm start`, then `npm run android` / `npm run ios` on a
   device or emulator).

No sample data anywhere: every figure comes from the real backend, and a screen
with no real source yet shows "Not available" naming the missing source. The
build fails if a brief §5 number appears in app code
(`frontend/scripts/check-no-sample.mjs`).

## Docs

- Start here: `docs/README.md` — the map of the whole project
- Requirements: `docs/01-requirements/srs.md` (the SRS Word file — Google Drive folder "BSCS FYP DOC" — is the source of truth)
- Architecture: `docs/02-architecture/architecture.md`
- Decisions: `docs/02-architecture/decisions/`
- Rules for agents: `AGENTS.md`
- Project status: `STATUS.md`
