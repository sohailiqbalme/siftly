---
id: DOC-BOOTSTRAP-REPORT
title: Bootstrap Report
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# Bootstrap Report

Date: 2026-12-06. Bootstrap Phases 0 to 8, done in order, one commit per phase.
Prompt: BOOTSTRAP.md v2.0 in this repo.

## What was created

- Phase 0: sources read (SRS Word file, proposal, defence slides); `docs/00-charter/understanding.md`.
- Phase 1: repository skeleton — docs, specs, backend, frontend, mobile, infra.
- Phase 2: root files — AGENTS.md, constitution.md, STATUS.md, README.md, CONTRIBUTING.md, CHANGELOG.md, .env.example, .gitignore.
- Phase 3: tooling — backend (uv, FastAPI, Ruff, mypy strict, pytest, import-linter, Alembic), frontend (Vite, React 19, TypeScript strict, ESLint, Prettier, Vitest, react-i18next EN+UR), mobile (React Native, proposed), Docker files, Makefile, pre-commit config. AGENTS.md stack table filled with pinned versions.
- Phase 4: docs skeleton with headers — charter, PRD, SRS living copy (FR-1 to FR-20, per SRS Table 3.1), RTM, architecture (Mermaid), SDD, 12 ADRs, design docs, specs (formulas, risk rules, evidence, LLM verification, data sources, auth), quality docs, management docs, delivery docs.
- Phase 5: module specs M1–M11 — spec.md, plan.md, tasks.md from templates.
- Phase 6: backend foundation skeleton — config, JSON logging, standard errors, DRAFT Evidence + auth contracts, FastAPI app with `GET /health`, _template module with one test, OpenAPI script + generated frontend types, Alembic initialised with no tables.
- Phase 7: test foundation — fake LLM fixture (fixed text, never the internet), golden README, 5 placeholder invariant tests skipped with reasons naming M3/M4/M5/M7/M11.
- Phase 8: CI workflow (backend, frontend, generated-files, secret-scan jobs), PR template, CODEOWNERS placeholders, bug + task issue templates, this report, STATUS.md update.

## Fixes found during bootstrap

- The FR short-name table in BOOTSTRAP.md was shifted by one (it labelled FR-3 "Financial metrics", FR-4 "Risk", and so on). It was corrected to match SRS Table 3.1 (FR-3 validation, FR-4 metrics, FR-5 risk rules, FR-6 thresholds, FR-7 peer selection, FR-8 peer comparison, FR-9 provenance, FR-10 report, FR-11 explanation, FR-12 assistant, FR-13 scope guard, FR-14 not-advice notice). FR-20 was added. `srs.md` uses the SRS numbering.
- The SRS Word file in `docs/source/` was refreshed to the current version (18 tables, 335 paragraphs, FR-1 to FR-20, including FR-19 login and FR-20 cover page). The old copy had 12 tables and FR-1 to FR-18 only.
- A generated file (`frontend/tsconfig.tsbuildinfo`) was removed from Git and added to `.gitignore`.
- `pytest` could not import the `app` package; fixed with `pythonpath = ["."]` in `pyproject.toml`.
- The "US only" wording was removed everywhere. The standing rule is: the system is universal and market-independent; the US is the first market, not a limit.

## Commands and results

- `make check` on the working tree: exit 0. Backend tests: 2 passed, 5 skipped (invariants, reported). Frontend tests: 1 passed. import-linter: 3 contracts kept, 0 broken.
- Fresh clone (cloned to a separate folder on this machine, 2026-12-06): `make setup` exit 0; `make check` exit 0 (same results as above).
- `GET /health` returns 200 `{"status": "ok"}`. OpenAPI file and frontend types generate without error.
- `docker compose up`: NOT verified on this machine. Docker is not installed here. It must be verified on a machine with Docker before Gate 2 is treated as fully passed. Do not claim it passed.
- First fresh-clone attempt failed on disk space because `/tmp` is a 512 MB tmpfs and it filled up during `npm ci`. The clone was redone under the home directory (130 GB free) and passed. This is a machine limit, not a project problem.

## Pinned versions

See AGENTS.md stack table (resolved 2026-12-06): Python 3.12.3, uv 0.13.13, FastAPI 0.165.2, Pydantic 2.14.4, SQLAlchemy 2.1.10, Alembic 1.20.1, Ruff 0.17.6, mypy 2.4.1, pytest 9.2.0, import-linter 2.17, TypeScript 5.9.3, Vite 7.3.8, React 19.3.1, ESLint 10.16.0, Prettier 3.10.2, Vitest 4.1.12, react-i18next 16.6.6, openapi-typescript 7.13.0, React Native 0.88.1 (proposed), PostgreSQL 18, gitleaks 8.30.1. Lock files: `backend/uv.lock`, `frontend/package-lock.json`, `mobile/package-lock.json`.

## Open questions (for the supervisor / team)

- Primary licensed price provider: TBD. Tiingo backup only. Yahoo rejected.
- LLM provider, model, cost budget: TBD. BYOK deferred.
- Charting library, TypeScript/E2E test tools: TBD.
- NFR targets (NFR-1 to NFR-10): provisional, confirm with the supervisor.
- 30-company / 5-sector candidate list: proposed, unapproved.
- FR-19 wording and open numbers: token expiry, lockout attempt count/time, rate limits, email verification required or optional, delete remove or anonymise, who creates the first Admin, hashing library pin (Argon2 vs bcrypt), token storage choice.
- FR-20 approval and build order (later, after the backend works).
- SRS Word file heading defect: candidate company section as 3.8. `TODO(owner)`.
- React Native as the mobile platform: proposed, confirm with team/supervisor.
- Member 1–4 workload split and M11 login owner: discussion draft only, not approved.
- Performance targets: no numbers invented; confirm with the supervisor.

## Human-only actions needed

- Create the Git repository (done here: pushed to https://github.com/sohailiqbalme/siftly.git) and invite the team.
- Turn on branch protection: no direct pushes to `main`, CI must pass, at least one review.
- Add real secrets (LLM API key, SEC contact User-Agent, JWT/session secret, Supabase keys) to local `.env` and to CI secrets. No secrets are in Git (only `.env.example` with fake values).
- Fill CODEOWNERS and `raci.md`, confirm the workload split and the M11 owner.
- Decide the OPEN ADRs (ADR-0006 LLM, ADR-0007 price provider, ADR-0010 30-company list, ADR-0012 charting/test tools).
- Confirm the SRS/SDD template with the supervisor (SRS Word file follows the senior CoWorkConnect thesis style).
- Approve the DRAFT Evidence contract and the DRAFT auth contracts.
- Approve the cost budget (NFR-9) and the LLM provider/model.
- Confirm the price-provider licence point with the supervisor.
- Verify `docker compose up` on a machine with Docker.
- Fix the SRS Word file heading defect (candidate company section as 3.8) or confirm it with the supervisor.
