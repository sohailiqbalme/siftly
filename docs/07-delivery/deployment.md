---
id: DOC-DEPLOYMENT
title: Deployment Guide
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# Deployment Guide

## Status
Draft.

## Setup
Docker Compose is for **local development only**: `db` (PostgreSQL), `backend`, `frontend`. The frontend service runs the Vite dev server, and the backend runs uvicorn directly — neither image is a production image.
DB URL: Compose overrides `DATABASE_URL` for the backend service (built from `POSTGRES_PASSWORD`, host `db`); the `DATABASE_URL` in `.env` is for local runs outside Compose only. Supabase is used in the hosted setup later. `TODO`: hosted deployment steps.

## Rules
- No secrets in Git. Real secrets go in local `.env` and CI secrets only.
- Direct commits to `main`; CI must pass. See `CONTRIBUTING.md` for the workflow actually used.

## Not verified here
`docker compose up` was not verified on this machine (no Docker installed). It must be
verified on a machine with Docker before Gate 2.
