---
id: DOC-DEPLOYMENT
title: Deployment Guide
version: 0.3
status: draft
owner: TODO
last_updated: 2026-12-22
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
- No hosted environment is configured in this repo (no hosted staging, no
  production). An earlier draft named Supabase as a future hosted option; no
  steps, account, or configuration for it exist, so it is not recorded as a
  deployment target.
- Local backup/restore scripts, a rollback runbook, and a local staging
  Compose profile now exist (below). What is still missing is infrastructure,
  not code: a hosted staging/production host, TLS, a backup schedule with
  off-site copies, and monitoring. The backup schedule and where hosted
  staging lives remain supervisor decisions (D63,
  `docs/06-management/pending-decisions.md` §13) — the runbook below is the
  local procedure, not a hosted operations setup.
- Production HTTPS/TLS termination is not configured in the repo
  (`AUTH_COOKIE_SECURE` defaults false for local HTTP dev) — decision D62.

## Local staging profile (Compose, no paid services)
`docker-compose.yml` has a `staging` profile: `staging-db` (PostgreSQL 18,
own volume `fyp-staging-db-data`, `127.0.0.1:5433`), `staging-backend`
(migrations on start, `127.0.0.1:8001`), and `staging-frontend` (production
frontend image, `127.0.0.1:8081`). It uses its own credentials
(`STAGING_POSTGRES_PASSWORD`, required, no default) and explicit environment
only — no `env_file`, so dev provider keys never leak in and unconfigured
providers fail closed. Ports are overridable (`STAGING_*_HOST_PORT`).

Run only the staging services, by name, and never together with the dev
stack: `staging-backend` carries the network alias `backend` because the
production frontend image's nginx proxies `/api/` to that name, so two
`backend` names on one network would make the proxy ambiguous.

```sh
STAGING_POSTGRES_PASSWORD='<choose one>' docker compose --profile staging \
  up --build staging-db staging-backend staging-frontend
# app: http://localhost:8081   api: http://localhost:8001/health
docker compose --profile staging down        # keeps the staging volume
docker compose --profile staging down -v     # deletes staging data
```

Honest limits: this is staging-*like*, on the same machine. `APP_ENV` stays
`development` because production mode refuses insecure cookies and there is
no TLS locally; a hosted staging must set `APP_ENV=production`,
`AUTH_COOKIE_SECURE=true`, and terminate TLS in front. Changes still go to
this profile first, never straight to a production database (FR-24).

## Backup and restore (local scripts, FR-24.4)
`scripts/backup_db.py` / `scripts/restore_db.py` (core:
`scripts/db_backup.py`, stdlib only). Postgres uses `pg_dump
--format=custom` / `pg_restore --clean --single-transaction` (client tools
must be on PATH, matching the server major version); the password travels
only via `PGPASSWORD`, never in argv, output, or the manifest. SQLite uses
the online-backup API (consistent under WAL), not a raw copy of a live file.
Every backup is written via a temp file, `0600`, with a
`<file>.manifest.json` SHA-256 sidecar that restore verifies.

```sh
# Postgres (Compose dev DB published on 127.0.0.1:5432; staging on 5433)
DATABASE_URL='postgresql://fyp_user:<password>@127.0.0.1:5432/fyp_db' \
  python3 scripts/backup_db.py --output-dir backups

# SQLite
DATABASE_URL='sqlite:////absolute/path/to/app.db' \
  python3 scripts/backup_db.py --output-dir backups

# Prove the round-trip on a throwaway SQLite database (no real data):
python3 scripts/backup_db.py --self-test

# Restore (stop the backend first). --force is required to replace an
# existing database; SQLite keeps a .pre-restore-<timestamp> safety copy.
DATABASE_URL='postgresql://fyp_user:<password>@127.0.0.1:5432/fyp_db' \
  python3 scripts/restore_db.py backups/backup-<timestamp>.dump --force
```

Rules: backups contain password hashes, API-key hashes, and personal data —
never commit them (`backups/` is not in `.gitignore` yet; keep it out of Git
manually until that lands), copy them off this machine, and test a restore
into the staging profile before trusting one. A backup that has never been
restored is a hope, not a backup.

## Rollback runbook (broken release)
1. Stop writes: stop the backend (Compose: `docker compose stop backend`;
   staging: `docker compose --profile staging stop staging-backend`).
2. Take a fresh backup of the current (broken) state first — it is the only
   copy of anything written since the last good backup.
3. Code: return to the last known-good commit (`git log --oneline`, then
   deploy that commit; prefer a revert commit over rewriting history).
4. Database, only if the release migrated it: prefer restoring the
   pre-release backup into staging, verifying, then restoring production.
   `alembic downgrade <previous-revision>` is the alternative only when the
   migration's downgrade is known-safe (note: downgrading past
   `0010_m11_api_keys` drops `api_keys` and revokes every API key).
5. Start the backend, check `GET /health`, log in, and run one saved-report
   read. Only then reopen traffic.
6. If the incident involved a leaked secret or API key: revoke the key
   (`DELETE /api/v1/auth/api-keys/{key_id}`), rotate the secret in `.env` /
   CI secrets, and check `login_audit` for `api_key_create` rows.

## Still infrastructure, not code
- Hosted staging/production host and domain; TLS termination (D62) with
  `APP_ENV=production` + `AUTH_COOKIE_SECURE=true`.
- Backup schedule (cron/systemd timer — none is installed by this repo),
  retention, and off-site/encrypted copies (D63).
- Monitoring, alerting, and log shipping; the app only writes JSON logs.
- `backups/` in `.gitignore`, and `api_key_*` / `public_api` numbers in
  `config/rate_limits.yaml` (provisional defaults apply until then).

## Rules
- No secrets in Git. Real secrets go in local `.env` and CI secrets only.
- Direct commits to `main`; CI must pass. See `CONTRIBUTING.md` for the workflow actually used.

## Not verified here
`docker compose up` was not verified on this machine (no Docker installed), and neither was the new staging profile (`docker compose --profile staging up --build staging-db staging-backend staging-frontend`, ports 5433/8001/8081, plus a backup/restore round-trip against `staging-db`). It must be
verified on a machine with Docker before Gate 2 (D64). The same holds for the new
production frontend image: the `docker build` of `infra/Dockerfile.frontend-prod`,
`nginx -t` on `infra/nginx-frontend.conf`, and `docker compose up frontend-prod`
(port 8080, including a real `/api/` call through to the backend) all still need
verification on a machine with Docker. The Playwright job in CI
(`frontend/e2e/`, `frontend/playwright.config.ts`) runs the production build
first and the smoke tests against the built app; it passes (6 smoke tests).
