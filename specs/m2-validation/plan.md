# Plan: Contracts and Canonical Model (Step 1 — M2)

## Approach
1. Finalize all 6 approved Pydantic v2 strict contracts (`evidence.py`, `canonical.py`, `metrics.py`, `risk.py`, `peers.py`, `assistant.py`) using shared strict `StrictDecimal` and `UtcDatetime` types in `contracts/value_types.py`. Verify `auth.py` untouched.
2. Implement one-file-per-entity-group SQLAlchemy 2.x typed models (`Mapped[...]` + `mapped_column`) under `backend/app/modules/m2_validation/models/`, plus `MarketDataSource` adapter port re-exported cleanly via `m2_validation/api.py` and `m2_validation/adapters/market_data_source.py`.
3. Add SQLAlchemy `before_update` immutability guards on `AnalysisSnapshotRow` and `MetricResultRow`.
4. Create reversible Alembic migration `0002_m2_canonical_model.py` chaining from `0001_m11_accounts` and register M2 models in `backend/alembic/env.py`.
5. Add comprehensive contract, schema, migration (`upgrade`/`downgrade`/`upgrade`), immutability, and Decimal/UTC tests, plus documentation updates (`docs/04-specs/contracts.md`, `database.md`, `api.md`, `rtm.md`, `STATUS.md`, `CHANGELOG.md`).

## Files and modules touched
- `backend/app/contracts/`: `value_types.py`, `evidence.py`, `canonical.py`, `metrics.py`, `risk.py`, `peers.py`, `assistant.py`.
- `backend/app/modules/m2_validation/`: `models/` (one file per entity group), `adapters/market_data_source.py`, `api.py`, `domain/immutability.py`, `README.md`.
- `backend/alembic/`: `env.py`, `versions/0002_m2_canonical_model.py`.
- `backend/tests/`: `unit/m2_validation/`, `integration/test_m2_schema_and_migrations.py`, `architecture/test_api_contracts.py`.
- `docs/`: `04-specs/contracts.md` (new), `03-design/database.md`, `03-design/api.md`, `01-requirements/rtm.md`, `STATUS.md`, `CHANGELOG.md`.

## Data and contracts
- Monetary precision: `NUMERIC(20, 4)` (`Decimal`). Ratio/metric precision: `NUMERIC(20, 6)` (`Decimal`).
- Timestamps: `DateTime(timezone=True)` UTC-aware.
- Contracts carry `contract_version: str = "1.0.0"` and `ConfigDict(strict=True, frozen=True)`.
- Explicit relationship loading: `lazy="raise"` on ORM relationships to prevent unintended N+1 lazy loads in async/detached contexts (documented in `database.md`).

## Errors and edge cases
- Reject `float` inputs on monetary/ratio fields in both Python and JSON mode.
- Reject naive `datetime` (`tzinfo is None`).
- Reject `MetricResult` where `status == "computed"` without a `value`, or `status != "computed"` with a `value` or blank `reason`.
- Raise explicit `ImmutabilityError` on any SQLAlchemy in-place `UPDATE` to `AnalysisSnapshotRow` or `MetricResultRow`.

## Test strategy
- **Contract tests:** JSON round-trip (`model_dump_json` → `model_validate_json`), float rejection, naive datetime rejection, frozen mutation rejection, `MetricResult` status invariants, peer ranking exclusion.
- **Schema & migration tests:** `upgrade head` → `downgrade 0001_m11_accounts` → `upgrade head` on fresh SQLite DB, verifying all tables, columns, FKs, and unique constraints while `0001_m11_accounts` stays intact.
- **Immutability tests:** Persisting `AnalysisSnapshotRow` and `MetricResultRow` and proving in-place updates fail.
- **M11 regression:** All existing M11 tests remain green.

## Risks
- Fig 3.6 and Fig 3.7 binary diagrams in the external SRS `.docx` cannot be visually read here; flagged explicitly for team cross-check before Step 3.
- `test_module_boundaries.py` expects `models.py` (file or directory) — verify `models/` package satisfies `models` entry in `TEMPLATE_REQUIRED_ENTRIES` (`(mod_dir / "models.py").exists()` vs `models/` — check this!).
