---
id: DOC-RTM
title: Requirements Traceability Matrix
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# Requirements Traceability Matrix

| Objective | Requirement | Module | Spec | Code | Test | Status |
|---|---|---|---|---|---|---|
| O2 | FR-1 | M1 | specs/m1-acquisition/ | backend/app/modules/m1_acquisition/ | test_m1_unit.py, test_m1_acquisition_flow.py | implemented (offline-verified; real provider TBD) |
| O2 | FR-2 | M1 | specs/m1-acquisition/ | backend/app/modules/m1_acquisition/adapters/, config/companies.yaml | test_m1_unit.py, test_m1_acquisition_flow.py | implemented (EDGAR ready; price provider TBD via FakeMarketDataSource) |
| O2 | FR-3 | M2 | specs/m2-validation/ | backend/app/contracts/, backend/app/modules/m2_validation/models/, backend/app/modules/m1_acquisition/domain/data_quality.py, backend/alembic/versions/0002_m2_canonical_model.py | test_contracts.py, test_m2_schema_and_migrations.py, test_m1_unit.py, test_m1_acquisition_flow.py | partial (ingestion quality report + canonical schema done; Step 4 validation rules pending) |
| O3 | FR-4 | M3 | specs/m3-analysis/ | — | — | proposed |
| O4 | FR-5 | M4 | specs/m4-risk/ | — | — | proposed |
| O4 | FR-6 | M4 | specs/m4-risk/ | — | — | proposed |
| O5 | FR-7 | M5 | specs/m5-peers/ | — | — | proposed |
| O5 | FR-8 | M5 | specs/m5-peers/ | — | — | proposed |
| O6 | FR-9 | M6 | specs/m6-evidence/ | — | — | proposed |
| O6 | FR-10 | M6 | specs/m6-evidence/ | — | — | proposed |
| O7 | FR-11 | M7 | specs/m7-explain-verify/ | — | — | proposed |
| O7 | FR-12 | M8 | specs/m8-assistant/ | — | — | proposed |
| O7 | FR-13 | M8 | specs/m8-assistant/ | — | — | proposed |
| O8 | FR-14 | M9 | specs/m9-interface/ | — | — | proposed |
| O8 | FR-15 | M9 | specs/m9-interface/ | — | — | proposed |
| O7 | FR-16 | M8 | specs/m8-assistant/ | — | — | proposed |
| O8 | FR-17 | M9 | specs/m9-interface/ | — | — | proposed |
| O8 | FR-18 | M9 | specs/m9-interface/ | — | — | proposed |
| O8 | FR-19 | M11 | specs/m11-accounts/ | backend/app/modules/m11_accounts/, frontend/src/features/auth/ | test_auth_unit.py, test_m11_auth_flow.py, test_m11_security_nfr10.py, test_invariants.py, AuthWorkspace.test.tsx | implemented (provisional numbers TODO(supervisor)) |
| O8 | FR-20 | M9 | specs/m9-interface/ | — | — | proposed |
| O8 | FR-21 | M9 | specs/m9-interface/ | — | — | proposed |
| O8 | FR-22 | M1–M11 | specs/ (per module) | — | — | proposed |
| O8 | FR-23 | M1–M11 (cross-cutting) | docs/05-quality/security-privacy.md | — | — | proposed |
| O8 | FR-24 | M1–M11 (cross-cutting) | docs/02-architecture/ + docs/07-delivery/deployment.md | — | — | proposed |

Code and Test columns are empty until the build. They are filled as each module is built.
