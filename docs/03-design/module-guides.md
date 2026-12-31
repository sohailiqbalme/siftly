# Module Guides (index)

Phase 12 (P12-031). One public interface per module: other modules import
only `<module>/api.py` (import-linter enforced). M9 is the web/mobile interface
(`specs/m9-interface/`), M10 is testing/evaluation (`specs/m10-testing-evaluation/`);
neither is a backend module directory.

| Module | Guide | Spec | HTTP surface |
|---|---|---|---|
| M1 acquisition | `backend/app/modules/m1_acquisition/README.md` | `specs/m1-acquisition/` | `backend/app/modules/m1_acquisition/router.py` (see [api.md](api.md)) |
| M2 validation | `backend/app/modules/m2_validation/README.md` | `specs/m2-validation/` | `backend/app/modules/m2_validation/router.py` (see [api.md](api.md)) |
| M3 analysis | `backend/app/modules/m3_analysis/README.md` | `specs/m3-analysis/` | `backend/app/modules/m3_analysis/router.py` (see [api.md](api.md)) |
| M4 risk | `backend/app/modules/m4_risk/README.md` | `specs/m4-risk/` | `backend/app/modules/m4_risk/router.py` (see [api.md](api.md)) |
| M5 peers | `backend/app/modules/m5_peers/README.md` | `specs/m5-peers/` | `backend/app/modules/m5_peers/router.py` (see [api.md](api.md)) |
| M6 evidence/reports | `backend/app/modules/m6_evidence/README.md` | `specs/m6-evidence/` | `backend/app/modules/m6_evidence/router.py` (see [api.md](api.md)) |
| M7 explain+verify | `backend/app/modules/m7_explain_verify/README.md` | `specs/m7-explain-verify/` | `backend/app/modules/m7_explain_verify/router.py` (see [api.md](api.md)) |
| M8 assistant | `backend/app/modules/m8_assistant/README.md` | `specs/m8-assistant/` | `backend/app/modules/m8_assistant/router.py` (see [api.md](api.md)) |
| M11 accounts (cross-cutting) | `backend/app/modules/m11_accounts/README.md` | `specs/m11-accounts/` | `backend/app/modules/m11_accounts/router.py` (see [api.md](api.md)) |

Direction: m1 → m2 → m3 → m4, m5 → m6 → m7 → m8, never backwards; M11 never
imports feature modules. Endpoint counts per module are in
`docs/qa/phase11-13/interface-inventory.json`.
