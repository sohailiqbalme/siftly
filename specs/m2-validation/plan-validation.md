# Plan: Canonical Data Validation Engine (Step 4 — M2)

## Approach
1. Keep Step 1 contracts (`backend/app/contracts/`) and Step 1 migrations (`0001_m11_accounts`, `0002_m2_canonical_model`) completely unchanged.
2. Implement the pure, deterministic 3-tier validation engine inside `backend/app/modules/m2_validation/domain/`, splitting each responsibility cleanly by job (`rules_shape.py`, `rules_business.py`, `rules_consistency.py`, `validation_engine.py`, `errors.py`) with zero external network or LLM calls and strict `Decimal`/UTC semantics.
3. Add D1 validation outcome storage (`validation_runs`, `record_validation_statuses`) via reversible Alembic migration `0003_m2_validation_outcomes.py`, ORM models in `m2_validation/models/validation_outcome.py`, and parameterized repository helpers in `m2_validation/repository.py`.
4. Expose the public facade in `backend/app/modules/m2_validation/api.py` (`validate_company`, `validate_statement`, `validate_price_bar`, `validate_all`, `is_record_valid`) and versioned FastAPI routes under `/api/v1/validation/*`, plus OpenAPI / TypeScript type regeneration (`make types`).
5. Add comprehensive unit tests per rule (`VAL-001`..`VAL-015`), a 100%-detection seeded-invalid test suite (`TEST` synthetic company fixtures only), and end-to-end DB + API integration tests while leaving unbuilt M3/M4/M5/M7 invariant placeholders skipped.
6. Update docs (`docs/04-specs/validation.md`, `database.md`, `api.md`, `rtm.md`, `STATUS.md`, `CHANGELOG.md`).

## Files to Touch
- `specs/m2-validation/`: `spec-validation.md`, `plan-validation.md`, `tasks-validation.md`
- `backend/alembic/versions/`: `0003_m2_validation_outcomes.py` (new)
- `backend/app/modules/m2_validation/`:
  - `models/validation_outcome.py`, `models/__init__.py`
  - `domain/errors.py`, `domain/rules_shape.py`, `domain/rules_business.py`, `domain/rules_consistency.py`, `domain/validation_engine.py`
  - `repository.py`, `schemas.py`, `router.py`, `api.py`
- `backend/app/main.py` (mount `/api/v1/validation` router + `ValidationDomainError` handler)
- `backend/openapi.json`, `packages/api-types/src/generated.ts`
- `backend/tests/`: `unit/m2_validation/test_validation_rules.py`, `integration/test_m2_validation_flow.py`
- `docs/`: `04-specs/validation.md` (new), `03-design/database.md`, `03-design/api.md`, `01-requirements/rtm.md`, `STATUS.md`, `CHANGELOG.md`

## Architectural Boundary Rule
- `m2_validation` is layered above `m1_acquisition` in `backend/pyproject.toml` (`feature-flow`).
- Neither `m1_acquisition` nor `m2_validation` introduces backwards imports: `m1_acquisition` writes canonical rows and runs ingestion-time checks; `m2_validation` reads persisted canonical rows from DB (and/or accepts contracts directly on `api.py`) and persists D1 validation outcomes for `M3`+.

## Data & Immutability Rules
- Every numeric computation uses `Decimal` (`NUMERIC(20, 4)` / `NUMERIC(20, 6)`), never `float`.
- Every timestamp is timezone-aware UTC (`DateTime(timezone=True)`).
- Validation never mutates `companies`, `instruments`, `financial_statements`, or `price_bars`.

## Error Handling
- Unknown `company_id` raises `ValidationDomainError("not_found", 404)` mapped to bilingual `ErrorResponse` + `X-Request-Id`.
- Fail closed: `is_record_valid` returns `False` for any invalid or unvalidated row.
