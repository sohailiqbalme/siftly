# Plan: Testing and evaluation
## Approach
Spec first (this step's spec.md, R-01–R-10), then the harness, then
measure every NFR, then the report + docs, then the full gate. One task
at a time, tests first or together, one commit per task. No code before
the spec is done. No push. A measurement that cannot run is BLOCKED with
its reason and owner — never faked, never worked around by weakening the
measurement. Where an earlier step's claim does not reproduce (a coverage
number, a golden case, a rate limit), report it as a finding and fix it
or record it — do not paper over it.
## Files and modules touched
- `specs/m10-testing-evaluation/` (spec.md, plan.md, tasks.md — completed
  in place, no parallel files).
- `backend/tests/evaluation/` (new): `golden_seeding.py`,
  `evaluation_env.py`, `question_set.py`, `wrong_figure_probes.py`,
  `fault_cases.py`, `nfr10_cases.py`, `timing.py`, `test_nfr1_accuracy.py`,
  `test_nfr2_performance.py`, `test_nfr3_faithfulness.py`,
  `test_nfr4_reliability.py`, `test_nfr5_security.py`,
  `test_nfr6_protocol.py`, `test_nfr7_maintainability.py`,
  `test_nfr8_compliance.py`, `test_nfr9_cost.py`,
  `test_nfr10_account_security.py`, `test_harness.py`, `README.md`.
- `backend/pyproject.toml`: one new pytest marker (`evaluation`).
- `docs/05-quality/evaluation-plan.md` (completed in place),
  `docs/05-quality/evaluation-report.md` (new),
  `docs/05-quality/user-study-protocol.md` (new),
  `docs/05-quality/open-llm-comparison-protocol.md` (new),
  `docs/05-quality/test-plan.md` (invariant paragraph corrected — all six
  invariants are now un-skipped),
  `docs/05-quality/security-privacy.md` (threat-model review: token-storage
  line corrected — HttpOnly cookies + server-side sessions are decided;
  version bumped, last_updated set).
- `docs/01-requirements/rtm.md` (NFR-1–NFR-10 rows added — the RTM has no
  NFR rows yet), `docs/06-management/pending-decisions.md` (§13, D59+),
  `~/workspace/your_files/fyp-handover/DECISIONS-FOR-END-OF-PROJECT.md`
  (section D, D59+), `STATUS.md`, `CHANGELOG.md`.
- No new backend module, no new endpoint, no new table, no new migration.
  The harness reads the existing APIs only (M2/M3/M4/M5/M6/M7/M8/M11
  `api.py` + the HTTP routers for the timing leg).
## Data and contracts
- Golden fixtures are reused as-is (`backend/tests/fixtures/m3_golden/`,
  10 companies). Five are seeded for the question/timing runs (AAPL,
  MSFT, NVDA, JNJ, JPM); the NFR-1 run uses all 10 through the existing
  golden tests. Reference date for seeding: 2025-01-15 (stated in the
  report and in `golden_seeding.py`).
- The question set is written from the verified evidence of the golden
  companies (questions answerable from stored results only). Expected
  values are never hard-coded into the check: leg 1 compares every
  decimal in an answer against the answer's own cited evidence at stored
  NUMERIC(20,6) precision, reusing
  `m7_explain_verify/domain/number_match.py` and the M8 invariant test's
  rule (a number is backed by a cited result, a formula, or an input
  value).
- NFR-10 reuses the existing M11 suite (23 cases, TC-SEC-01–23); the
  evaluation adds only the inventory mapping each required case to its
  covering test — no duplicate cases.
- Contracts touched (read-only): `Evidence`, `MetricResult`,
  `RiskFinding`, `VerifiedExplanation`, `LlmCallRecord`,
  `AssistantAnswer`.
## Errors and edge cases
- A question the classifier cannot route returns the unmatched fallback
  (no numbers) — the set records the intent per question, and the run
  reports any question whose intent differs from the recorded one.
- A metric question whose metric is not `computed` for the latest period
  returns "not available" — the set picks metrics that are computed for
  the seeded companies (checked in the dry run); any miss is reported,
  not silently dropped.
- Timing on a shared VM varies: report p50/p90/max over the stated run
  count, never one lucky run; if a target is missed, that is a FAIL
  finding, not a reason to re-run until it passes.
- The fake LLM adapter is deterministic; leg 1 and leg 2 therefore
  measure the verifier + draft builders, not a model. The report says
  so plainly.
- Docker is not installed on this VM: the container-start check (NFR-7)
  and any backup-restore/rollback run that needs a container are
  BLOCKED, with the Mac named as owner.
- No backup/restore mechanism exists in the code and no staging
  environment exists: NFR-4 records both as open findings (backup
  schedule is already B13, `TODO(supervisor)`).
## Test strategy (unit, golden, invariant)
- Golden: the existing 11 golden tests are the NFR-1 measurement; the
  evaluation test runs them through the harness and reports 11/11.
- Integration: the question set, fault set, timing and NFR-10 inventory
  run against the seeded SQLite + TestClient environment
  (marker `evaluation` + `integration`).
- Invariant: the M8 invariant (no number without its citation) is the
  rule leg 1 applies per answer; the harness self-test proves the
  checker fails on a deliberately wrong expected value.
- Harness tests: every fixed set has a shape test (50 questions, unique
  ids, every company seeded, every probe has a known-correct control).
- Coverage for NFR-7 is measured with a separate `pytest --cov` run
  over the M3/M4/M5 engines and recorded in the report; the NFR-7 test
  asserts the test inventory (every formula and rule has edge +
  missing-data tests) by inspecting the test collection.
## Risks
- Timing flakiness on shared CPUs — mitigated by percentiles over
  repeated runs and by stating the conditions.
- A golden company failing validation on seeding (e.g. a rule the
  fixtures trip) — mitigated: the seed experiment already proved AAPL,
  MSFT, NVDA validate, calculate, evaluate, compare and report end to
  end with reference date 2025-01-15; JNJ/JPM are checked the same way
  before the question set is finalised.
- The report's numbers drifting from the runs — mitigated: every number
  in the report is copied from a test/log output, and the report is
  written after the final full run.
