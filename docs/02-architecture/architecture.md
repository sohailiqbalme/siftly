---
id: DOC-ARCHITECTURE
title: System Architecture
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# System Architecture

## Overview
Web app and mobile app share one backend and one set of verified results. The pipeline is
deterministic: data → validation → metrics → risk and peers → evidence. The LLM only
explains validated results. M11 (accounts) is cross-cutting and never imports feature modules.
If one module is empty or broken, the rest of the system must still work (fault isolation).

## Data flow
```mermaid
flowchart LR
    SEC[SEC EDGAR
filings, XBRL] --> M1[M1 Acquisition]
    PRICE[Licensed price provider
TBD, via price adapter] --> M1
    M1 --> M2[M2 Validation
+ canonical model]
    M2 --> M3[M3 Metrics]
    M3 --> M4[M4 Risk + divergence]
    M3 --> M5[M5 Peer comparison]
    M3 --> M6[M6 Evidence + reporting]
    M4 --> M6
    M5 --> M6
    M6 --> M7[M7 Explanation
+ verification]
    M7 --> M8[M8 Assistant]
    M11[M11 Accounts
+ login] -. protects .-> M8
    M11 -. protects .-> M6
    M8 --> WEB[Web app
React]
    M8 --> MOB[Mobile app
React Native]
    M6 --> WEB
    M6 --> MOB
```

## Modules
M1 acquisition (O2), M2 validation and canonical model (O2), M3 metrics (O3),
M4 risk and divergence (O4), M5 peer comparison (O5), M6 evidence and reporting (O6),
M7 explanation and verification (O7), M8 assistant (O7), M9 web and mobile interface (O8),
M10 testing and evaluation (O9), M11 accounts and login (O8).

## Adapters
- Filings adapter: SEC EDGAR (data.sec.gov, free, no key, 10 requests/second).
- Price adapter: licensed provider, TBD. Tiingo backup only. Yahoo rejected.
- Any market is added through a data adapter. No hard-coded market logic.
- LLM adapter: provider and model TBD. The LLM only explains validated results.

## Unknown details
`TODO`: price provider, LLM provider/model, charting library, E2E test tools, token storage
choice (httpOnly cookies or another safe method, with a reason), token expiry and lockout
numbers, email verification required or optional.

## Development method (SDLC): iterative and incremental
See ADR-0013 and SRS section 3.11.1. The system is built in small rounds. Each round
adds one working piece, the piece is tested, it is shown, and it is fixed before the
next round starts. The bootstrap phases (Phases 0 to 8) and the build steps after them
are the rounds; the gates (Gate 0, Gate 1, Gate 2) are the checks at the end of a round.
Waterfall is not used: it would put testing at the end only, which does not fit late
supervisor decisions, an undecided price provider, or a prototype needed this semester.
Status: proposed by the team, to confirm with the supervisor. The senior CoWorkConnect
thesis names no SDLC model, so this is not taken from it.

## Architecture style: modular monolith
See ADR-0014 and SRS section 3.11.2. One backend, one database, split into strict
modules (M1 to M11). Each module has its own public API (FR-22) and its own files;
other modules reach it only through that API. The web app and the mobile app share the
same backend and the same verified results. Microservices are not used: eleven separate
services and eleven databases are more than a team of four students can carry. If one
module ever needs to become its own service later, its public API already makes that
possible. Status: proposed by the team, to confirm with the supervisor. The senior
thesis names no architecture style; it used Django with MySQL and its chapters disagree
about the frontend and the deployment, which is not copied here.

## Folder structure: by feature, by module
See ADR-0014 and SRS section 3.11.3. Top level is split by platform and shared config/contracts: `backend/`, `frontend/`, `mobile/`, `packages/` (`packages/api-types/`, `packages/i18n/`, `packages/shared/`), `config/` (`metrics.yaml`, `risk_rules.yaml`, `llm.yaml`, `rate_limits.yaml`), `docs/`, `specs/`, `infra/`. Inside the backend, folders are split by module (`backend/app/modules/m1_acquisition/` … `m11_accounts/`) using the vertical-slice layout (`__init__.py`, `api.py`, `router.py`, `schemas.py`, `models.py`, `repository.py`, `domain/`, `adapters/`). Shared infrastructure lives in `backend/app/core/` (`config.py`, `db.py`, `logging.py`, `errors.py`, `http_client.py`, `security.py`) and shared DTOs in `backend/app/contracts/` (`canonical.py`, `evidence.py`, `metrics.py`, `risk.py`, `peers.py`, `assistant.py`, `auth.py`). Tests are split by type: `backend/tests/architecture/`, `unit/`, `integration/`, `golden/`, `invariants/`, `security/`, `fixtures/`. Database migrations live in `backend/alembic/`. Frontend and mobile import shared `@siftly/i18n`, `@siftly/api-types`, and `@siftly/shared` (platform-independent logic that used to be duplicated byte-for-byte in both apps) and organise by feature when screens grow.

## File rules
See SRS section 3.11.4 and `docs/03-design/coding-standards.md` for the full detail.
One file, one function: a file does exactly the one job its name says — it fetches data, or calculates, or talks to the database, or shows a screen, never two of those in one file. A file has a meaningful name that says what it does. There is no limit on lines: a file is split only when it starts doing a second job, not when it reaches a number. There are no `utils/` or `misc/` folders: if a file cannot be named clearly, its job is not clear yet. Every file starts with a short comment that says what it does.
