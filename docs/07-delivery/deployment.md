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
Docker Compose: `db` (PostgreSQL), `backend`, `frontend`. DB URL comes from `.env`.
Supabase is used in the hosted setup later. `TODO`: hosted deployment steps.

## Rules
- No secrets in Git. Real secrets go in local `.env` and CI secrets only.
- Branch protection: no direct pushes to `main`, CI must pass, at least one review.
- Staging + production. Backups for Supabase Postgres in place.

## Not verified here
`docker compose up` was not verified on this machine (no Docker installed). It must be
verified on a machine with Docker before Gate 2.
