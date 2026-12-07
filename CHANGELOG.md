# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added
- Bootstrap Phase 0: sources read, understanding written.
- Bootstrap Phase 1: repository skeleton (docs, specs, backend, frontend, mobile, infra).
- Bootstrap Phase 2: root files (AGENTS.md, constitution.md, STATUS.md, README.md, CONTRIBUTING.md, .env.example, .gitignore).
- Domain config skeletons (`config/metrics.yaml`, `config/risk_rules.yaml`, `config/llm.yaml`, `config/rate_limits.yaml`).
- Core infrastructure modules (`backend/app/core/db.py`, `http_client.py`, `security.py`) and full `backend/app/contracts/` schemas.
- Vertical-slice `_template` module layout (`api.py`, `router.py`, `schemas.py`, `models.py`, `repository.py`, `domain/`, `adapters/`).
- Automated architecture and security test suites (`backend/tests/architecture/`, `backend/tests/security/`).
- Shared npm workspaces (`packages/i18n`, `packages/api-types`), mobile Vitest suite, `.dockerignore` files, and `.github/workflows/ci.yml` (local, ready to push).
- M11 Accounts and Login (FR-19.1–19.11): Argon2id password hashing (`ADR-0015`), server-side sessions in `HttpOnly` cookies, lockout & rate limits, password reset, email verification, own-profile management, account deletion retaining audit log, `User`/`Admin` RBAC (`create_admin` CLI, list & disable), reusable login/admin gate dependencies, Alembic migration `0001_m11_accounts`, bilingual EN/UR RTL web auth screens, and NFR-10 security test suite (23 cases).
- Step 1 Contracts & Canonical Model (M2): Finalized strict Pydantic v2 contracts (`evidence.py`, `canonical.py`, `metrics.py`, `risk.py`, `peers.py`, `assistant.py` with `contract_version = "1.0.0"`, `StrictDecimal`, `UtcDatetime`, `MarketDataSource` port); implemented SQLAlchemy 2.x canonical ORM models (`m2_validation/models/`) with `before_update` immutability guards; added reversible Alembic migration `0002_m2_canonical_model`; added contract, schema, migration, immutability, and Decimal/UTC tests plus `docs/04-specs/contracts.md`.
- Step 3 Data Acquisition (M1): Implemented `SecEdgarClient` (declared `User-Agent`, verified ≤10 req/s pacing, retries, timeouts, fail-closed errors), `FakeMarketDataSource` behind `MarketDataSource` (provider TBD), `edgar_parser.py`, `data_quality.py` (`DataQualityReport`), idempotent canonical persistence, `config/companies.yaml` (proposed 30-company / 5-sector set), `/api/v1/acquisition/*` endpoints, and offline synthetic tests.
- Step 4 Validation Engine (M2): Implemented 3-tier validation rules (`VAL-001`..`VAL-015`) with duplicate (`D3`) and 1,000x mis-scaling (`D4`) detection, reversible Alembic migration `0003_m2_validation_outcomes` (`validation_runs`, `record_validation_statuses`), fail-closed `m2_validation/api.py` facade, `/api/v1/validation/*` routes, `docs/04-specs/validation.md`, and 100%-detection seeded-invalid + integration tests.

### Fixed
- Reversed `import-linter` `feature-flow` layers so downstream modules sit above upstream modules, plus AST `api.py`-only boundary enforcement.
- Unified `X-Request-Id` across JSON logs and HTTP responses, added bilingual `ErrorResponse` (`message_ur`), and added global 404/422/500 handlers.
- Added `extra="ignore"` to `Settings` and aligned default `database_url` with `.env.example` / `docker-compose.yml`.
- Updated `infra/Dockerfile.frontend` and `docker-compose.yml` for workspace builds.
- Replaced US-only subtitle with universal-market copy in English and Urdu, and wired `dir="rtl"` / `I18nManager.forceRTL` switching in web and mobile.
- Removed doc duplication (`BOOTSTRAP.md` FR table & rule copies, `charter.md`/`prd.md` FR-20 references, `formulas.md` duplicate risk rules, `coding-standards.md` `service.py` contradiction).
