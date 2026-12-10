---
id: DOC-DEPLOYMENT
title: Deployment Guide
version: 0.2
status: draft
owner: TODO
last_updated: 2026-12-10
---

# Deployment Guide

## Status
Draft. **Development only — there is no production deployment.** Nothing in this
repo deploys the system to a hosted environment, and no hosted deployment steps
exist here. Do not present this guide as a production runbook.

## Setup
Docker Compose is for **local development only**: `db` (PostgreSQL), `backend`, `frontend`. The frontend service runs the Vite dev server, and the backend runs uvicorn directly — neither image is a production image.
DB URL: Compose overrides `DATABASE_URL` for the backend service (built from `POSTGRES_PASSWORD`, host `db`); the `DATABASE_URL` in `.env` is for local runs outside Compose only. The backend binds 0.0.0.0:8000 in Compose (uvicorn `--host ${BACKEND_HOST:-0.0.0.0} --port ${BACKEND_PORT:-8000}`, port `8000:8000`), which is the address the nginx `/api/` proxy below assumes. Compose requires `POSTGRES_PASSWORD` to be set in `.env` (no default) and binds the database port to localhost only. The backend healthcheck (`GET /health`) gates the frontend start.

## Production frontend image (local verification only)
A production image for the web frontend exists, but it is for local
verification only — it does not deploy the system anywhere hosted, and
nothing in this section is a production runbook.

- Image: `infra/Dockerfile.frontend-prod`, multi-stage (Node 24 build
  stage, then `nginx:1.30-alpine` runtime). The build stage runs the same
  build CI runs (`npm run build --workspace=frontend`: tsc +
  no-sample-data check + Vite build). The runtime image holds only the
  built files in `frontend/dist/` and `infra/nginx-frontend.conf`: no
  Node, no devDependencies, no secrets, no `.env`.
- Build it (repo root): `docker build -f infra/Dockerfile.frontend-prod -t siftly-frontend:prod .`
- Or through Compose: `docker compose up --build frontend-prod` serves
  the built app on `http://localhost:8080`. The `frontend-prod` service
  shares the dev `backend` service; the dev `frontend` service (Vite,
  port 5173) is unchanged.
- nginx (`infra/nginx-frontend.conf`, port 80): serves the static files,
  SPA fallback (`try_files $uri $uri/ /index.html`), gzip, security
  headers (nosniff, `X-Frame-Options DENY`, Referrer-Policy, a CSP that
  allows the app's own assets plus Google Fonts — Bricolage Grotesque +
  Inter from `fonts.googleapis.com` / `fonts.gstatic.com` — and no inline
  scripts), `no-cache` for `index.html`, `immutable` caching for the
  hashed files under `/assets/`.
- API wiring: the app calls relative `/api/v1/...` paths, so it talks to
  the backend same-origin. In dev, the Vite server proxies `/api` to
  `VITE_API_PROXY_TARGET` (default `http://127.0.0.1:8000`,
  `http://backend:8000` under Compose). In the production image, nginx
  proxies `/api/` to `http://backend:8000` — the Compose backend service
  name — so the image only works end-to-end inside the Compose network.
  Run standalone, nginx fails to start: `proxy_pass http://backend:8000`
  uses a bare hostname, which nginx resolves at startup, so an
  unresolvable `backend` stops nginx entirely. Run the image through the
  `frontend-prod` Compose service (same network as `backend`), or add the
  host yourself (for example `docker run --add-host backend:<ip>`).
  No production backend URL or hosting provider exists in this repo;
  do not invent one.
- No TLS: this image serves plain HTTP on port 80. Production HTTPS/TLS
  termination is not configured in the repo (decision D62, below).

## No production deploy
- No hosted environment is configured in this repo (no staging, no production).
  An earlier draft named Supabase as a future hosted option; no steps, account,
  or configuration for it exist, so it is not recorded as a deployment target.
- No backup/restore code, no rollback run, and no staging environment exist
  (evaluation NFR-4 F08–F10 are BLOCKED on this). See decision D63 in
  `docs/06-management/pending-decisions.md` §13: what the backup schedule is,
  how a broken release is rolled back, and where staging lives are supervisor
  decisions for the end-of-project session. Until they are decided, a broken
  release has no rollback procedure in this repo — do not invent one.
- Production HTTPS/TLS termination is not configured in the repo
  (`AUTH_COOKIE_SECURE` defaults false for local HTTP dev) — decision D62.

## Rules
- No secrets in Git. Real secrets go in local `.env` and CI secrets only.
- Direct commits to `main`; CI must pass. See `CONTRIBUTING.md` for the workflow actually used.

## Not verified here
`docker compose up` was not verified on this machine (no Docker installed). It must be
verified on a machine with Docker before Gate 2 (D64). The same holds for the new
production frontend image: the `docker build` of `infra/Dockerfile.frontend-prod`,
`nginx -t` on `infra/nginx-frontend.conf`, and `docker compose up frontend-prod`
(port 8080, including a real `/api/` call through to the backend) all still need
verification on a machine with Docker. The Playwright job in CI
(`frontend/e2e/`, `frontend/playwright.config.ts`) runs the production build
first and the smoke tests against the built app; it passes (6 smoke tests).
