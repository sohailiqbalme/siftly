# AI-Based Investment Analysis and Decision Support System

FYP F-23-020, IIUI BSCS. Evidence-grounded fundamental analysis for companies in any market (first version: US companies): SEC EDGAR filings, deterministic metrics, risk rules, peer comparison, and an assistant that only explains verified results. Web and mobile, in English and Urdu. Educational only — no investment advice.

## Prerequisites

- Python 3.12
- uv (Python package manager)
- Node 24 (see `.nvmrc`)

## How to run it (5 steps)

1. Clone this repository.
2. Copy `.env.example` to `.env` and fill in the real values (never commit `.env`).
3. Run `make setup` to install dependencies.
4. Run `make check` — it must pass before you do anything else.
5. Run `docker compose up`, then open the frontend at http://localhost:5173 and check `GET http://localhost:8000/health` (also available versioned at `GET http://localhost:8000/api/v1/health`).

## Docs

- Start here: `docs/README.md` — the map of the whole project
- Requirements: `docs/01-requirements/srs.md` (the SRS Word file — Google Drive folder "BSCS FYP DOC" — is the source of truth)
- Architecture: `docs/02-architecture/architecture.md`
- Decisions: `docs/02-architecture/decisions/`
- Rules for agents: `AGENTS.md`
- Project status: `STATUS.md`
