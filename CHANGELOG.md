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
- Step 5 Metrics Engine (M3, FR-4): Implemented the 26-formula metrics engine (`m3_analysis/domain/`, one pure function per formula, one file per group), trends (`previous_value` / `change` / `direction` on `MetricResult` with validator), validated-only reads from M2, snapshot persistence (new `MetricResult` row per run, never edited), `/api/v1/analysis/*` endpoints (3), regenerated OpenAPI + shared TypeScript types, `docs/04-specs/metrics.md`, and golden fixtures + tests for 10 companies (AAPL, MSFT, NVDA, GOOGL, JNJ, JPM, BAC, AMZN, CAT, GE) hand-calculated from official 10-K filings with independent arithmetic (11 golden tests passed, including the per-formula coverage test).
- Step 6 Risk Rules (M4, FR-5, FR-6): Implemented the 8-rule risk engine (`m4_risk/domain/`, one pure function per rule, one file per rule), thresholds from `config/risk_rules.yaml` at run time (all null, `TODO(supervisor)`; a null threshold returns a neutral observation stating the threshold is not set, while the threshold-free legs — RULE-002 negative net income, RULE-004 negative free cash flow — are still judged), divergence rules (RULE-006/RULE-007, no threshold) and data-quality rule (RULE-008, reads the FR-3 validation result), validated-only reads from M2/M3, snapshot persistence (new `RiskFinding` row per run, never edited; no new migration), `/api/v1/risk/*` endpoints (3), regenerated OpenAPI + shared TypeScript types, `docs/04-specs/risk.md`, and the un-skipped M4 invariant test (every rule returns its Evidence). `docker compose up` still never run (no Docker on this VM) — needs the Mac.
- Review follow-ups 2026-12-09 (deferred M3 + decision sync): M24 `list_valid_price_bars` negative test (`test_list_valid_price_bars_refuses_unvalidated_bars`); T31 golden calculator committed from ephemeral `/tmp` into `backend/tests/golden/m3_golden_calc.py` (only ruff-format joins + path updates; `--check` reproduces all 10 stored fixtures from the repo path) with references updated in the golden test header, `docs/04-specs/metrics.md`, and the golden README; review decision items D9–D20 synced into `docs/06-management/pending-decisions.md` §7 as TODOs for the end of the project (D19 done; D9–D18 and D20 open). No API-surface change.

### Fixed
- Warnings fix 2026-12-07: zero warnings — CI actions bumped to Node 24 runtimes (checkout v4→v5, setup-node v4→v5, setup-uv v5→v7, gitleaks-action v2→v3); pytest warnings fixed (`asyncio_default_fixture_loop_scope = "function"`, `httpx2` 2.18.0 added, per-request cookies replaced with clear-the-jar + set-on-client).
- Step 4 follow-ups 2026-12-09 (Step 5 Phase 0): provisional `Decimal("1000")` baseline floor in the VAL-015 pair branch and provisional `Decimal("1")` USD rounding tolerance in VAL-012, each marked `TODO(supervisor)` with a unit test.
- Reversed `import-linter` `feature-flow` layers so downstream modules sit above upstream modules, plus AST `api.py`-only boundary enforcement.
- Unified `X-Request-Id` across JSON logs and HTTP responses, added bilingual `ErrorResponse` (`message_ur`), and added global 404/422/500 handlers.
- Added `extra="ignore"` to `Settings` and aligned default `database_url` with `.env.example` / `docker-compose.yml`.
- Updated `infra/Dockerfile.frontend` and `docker-compose.yml` for workspace builds.
- Replaced US-only subtitle with universal-market copy in English and Urdu, and wired `dir="rtl"` / `I18nManager.forceRTL` switching in web and mobile.
- Removed doc duplication (`BOOTSTRAP.md` FR table & rule copies, `charter.md`/`prd.md` FR-20 references, `formulas.md` duplicate risk rules, `coding-standards.md` `service.py` contradiction).
