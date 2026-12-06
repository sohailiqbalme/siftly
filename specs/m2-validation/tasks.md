# Tasks: Contracts and Canonical Model (Step 1 — M2)

- [x] T001 Complete `spec.md` (`OutputLabel` justified per FR-9, D0–D2 approved), `plan.md`, and `tasks.md`.  (FR-2, FR-3, FR-9, TC-M2-001)
- [x] T002 Finalize `backend/app/contracts/` (`value_types.py`, `evidence.py`, `canonical.py`, `metrics.py`, `risk.py`, `peers.py`, `assistant.py`); verify `auth.py` unchanged.  (FR-2, FR-3, FR-4, FR-5, FR-8, FR-9, FR-11, TC-M2-002)
- [x] T003 Implement typed M2 canonical SQLAlchemy 2.x models (one file per entity group under `m2_validation/models/`), immutability guard, and `MarketDataSource` port re-export.  (FR-2, FR-3, FR-9, TC-M2-003)
- [x] T004 Create reversible Alembic migration `0002_m2_canonical_model.py` chaining after `0001_m11_accounts` and register in `alembic/env.py`.  (FR-3, FR-9, TC-M2-004)
- [x] T005 Add contract round-trip, Decimal/UTC strictness, `MetricResult` applicability, schema/FK/unique constraint, migration `upgrade/downgrade/upgrade`, and immutability tests.  (FR-2, FR-3, FR-4, FR-8, FR-9, TC-M2-005)
- [x] T006 Update `docs/04-specs/contracts.md`, `docs/03-design/database.md`, `docs/03-design/api.md`, `docs/01-requirements/rtm.md`, `STATUS.md`, `CHANGELOG.md`, and pass `make check`.  (FR-3, FR-9, FR-21, TC-M2-006)
