# Plan: Peer comparison engine
## Approach
Follow the Section 5 workflow in BOOTSTRAP.md: specify, plan, tasks, implement one task
at a time with tests, check (`make check`), update docs, open a small pull request.
Spec first (`specs/m5-peers/spec.md`, requirements M5-01–M5-11), then the domain
engine (pure functions, no I/O), then the API facade and repository, then the
HTTP router, then tests and docs. One commit per task; no push.
## Files and modules touched
- `specs/m5-peers/spec.md`, `plan.md`, `tasks.md` (completed in place).
- `backend/app/modules/m5_peers/domain/` (new): `errors.py` (`PeerDomainError`),
  `inputs.py` (`PeerCompanyMetrics` bundle), `median.py` (median/range),
  `comparison.py` (one-metric comparison), `outcome.py` (Evidence builder).
- `backend/app/modules/m5_peers/api.py` (facade: `suggest_peers`,
  `compare_peers`, `compare_and_persist_peers`, `list_latest_comparison`).
- `backend/app/modules/m5_peers/repository.py` (reflection over the Step 1
  tables: sector listing, ticker lookup, `peer_comparisons` persistence and
  EXISTS read-back). No new migration; `models.py` stays empty (the table
  lives in `m2_validation/models/peer_comparison.py`, as M3/M4 do).
- `backend/app/modules/m5_peers/router.py` + `schemas.py` (3 endpoints under
  `/api/v1/peers`); `backend/app/main.py` (mount router, register
  `PeerDomainError` handler); `backend/openapi.json` + generated types
  (`make openapi types`).
- `backend/tests/unit/m5_peers/` (new): `test_median.py`,
  `test_comparison.py`, `test_outcome.py`, `example_inputs.py`.
- `backend/tests/integration/test_m5_peers_flow.py` (new): suggest/compare/
  persist/read-back end to end, interleave test vs M3/M4.
- `backend/tests/invariants/test_invariants.py`: un-skip
  `test_peer_comparison_never_returns_a_ranking`.
- Docs: `docs/04-specs/peers.md` (new), `docs/03-design/api.md`,
  `docs/01-requirements/rtm.md`, `docs/06-management/pending-decisions.md`,
  `STATUS.md`, `CHANGELOG.md`; handover decisions list section D (D22).
## Data and contracts
Contracts in `backend/app/contracts/peers.py` (Step 1, unchanged):
`PeerValue` / `PeerMetricComparison` / `PeerComparison`, contract `1.0.0`.
Metric values come only through `m3_analysis/api.py` (`calculate_metrics`);
sectors and price bars only through `m2_validation/api.py` (`get_company`,
`list_valid_price_bars`). Sector listing and ticker lookup read the Step 1
`companies` / `instruments` tables through the M5 repository (SQLAlchemy
Core reflection, as M3/M4 reflect their tables) — M5 never imports
`m2_validation.models` or any other module's internals. Import direction:
m5 may import m3 and m2 APIs; M5 never imports M4 and M4 never imports M5.
## Errors and edge cases
- Unknown target or peer id → `not_found` (404); target in its own peer
  list or a repeated peer id → `validation_error` (422); both checked
  before any metric load (Step 6 lesson 2).
- Company with no validated statements → `insufficient_data` (422): no
  period to compare at.
- Fewer than 3 peers → `insufficient_peers` per metric (M5-03), never a
  median from too few values. Zero peers → the same, with count 0.
- Target or peer metric not `computed` → `not_comparable` with a reason
  naming the metric and the cause (M5-06).
- Peer with no result at the target period → latest available period for
  that metric (previous-available, D21), flag set (M5-07).
- Peer with no valid price bar on or before its matched period end → no
  market-data date, flag set (M5-07).
- Even peer count → median is the mean of the two middle values; odd →
  middle value (M5-05). Median uses `Decimal` throughout, never float.
- A peer run must never hide the latest M3/M4 run and vice versa: read-back
  uses the EXISTS pattern on `peer_comparisons` (Step 6 lesson 1).
- No ranking anywhere: no rank field, no ordering by value, no "best".
## Test strategy (unit, golden, invariant)
Unit tests for the median (odd/even/one/two values, unsorted input),
comparison (above/below/at median, not-comparable target/peer,
insufficient peers, date flags, even/odd), and outcome/Evidence builder.
Integration tests: suggest (same sector, excludes target, empty sector),
compare + persist + read-back equality, unknown peer 404, self/duplicate
422, no-statements 422, interleave test (M3 run, M5 run, M4 run in both
orders — each read-back finds its own latest). Invariant test un-skipped
(no ranking / no best company, asserted over the contract JSON and the
stored rows). No golden tests: M5 calculates no metric (it reads M3).
Coverage: peer engine ≥ 80% (NFR-7).
## Risks
- The Step 1 `PeerComparison` contract has no target-value or difference
  field: both are recorded in the Evidence inputs instead (M5-05) — a
  consumer that wants the target value reads it from M3 or from Evidence.
- `MetricResult` carries no period type, so period matching is by
  `period_end` only (same limitation as M4, D14).
- Minimum peer count 3 is proposed, not confirmed (D22) — recorded as
  `TODO(supervisor)` in the spec and the code.
