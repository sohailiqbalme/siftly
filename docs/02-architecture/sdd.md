---
id: DOC-SDD
title: Software Design Document
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# Software Design Document

## 1. Purpose
Design of the system in `architecture.md`. Status: draft.

## 2. Backend
Python 3.12, FastAPI, Pydantic v2. Modules in `backend/app/modules/<name>/`, imported only
through `<name>/api.py`. Shared shapes in `backend/app/contracts/`. Direction:
m1 → m2 → m3 → m4, m5 → m6 → m7 → m8, never backwards. M11 is cross-cutting.

## 3. Database
PostgreSQL 18 on Supabase. Schema in `docs/03-design/database.md`. `TODO`: full schema.

## 4. API
See `docs/03-design/api.md`. OpenAPI is generated from the FastAPI app (`make openapi`).

## 5. Frontend
React 19 + TypeScript (web), React Native (mobile, proposed). i18n English + Urdu, Urdu
right-to-left. No AI icons. Charting library: `TODO(team): choose charting library.`

## 6. Security
See `docs/05-quality/security-privacy.md` and `docs/04-specs/auth.md`.

## 7. Open decisions
Price provider, LLM provider/model, charting library, E2E test tools, token storage choice.
