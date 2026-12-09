---
id: DOC-DEPLOYMENT
title: Deployment Guide
version: 0.2
status: draft
owner: TODO
last_updated: 2026-12-09
---

# Deployment Guide

## Status
Draft. **Development only — there is no production deployment.** Nothing in this
repo deploys the system to a hosted environment, and no hosted deployment steps
exist here. Do not present this guide as a production runbook.

## Setup
Docker Compose is for **local development only**: `db` (PostgreSQL), `backend`, `frontend`. The frontend service runs the Vite dev server, and the backend runs uvicorn directly — neither image is a production image.
DB URL: Compose overrides `DATABASE_URL` for the backend service (built from `POSTGRES_PASSWORD`, host `db`); the `DATABASE_URL` in `.env` is for local runs outside Compose only. Compose requires `POSTGRES_PASSWORD` to be set in `.env` (no default) and binds the database port to localhost only. The backend healthcheck (`GET /health`) gates the frontend start.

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
verified on a machine with Docker before Gate 2 (D64).
