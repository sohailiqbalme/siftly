# Plan: Risk and divergence detection engine
Objective: O4   Module: M4   Status: draft

## Approach
Follow the spec-before-code workflow: spec.md (done), plan.md (this file),
tasks.md, then implement one task at a time with tests first or together,
`make check` green before finishing, docs + RTM + CHANGELOG + STATUS updated.
No gate waits: Sohail (2026-12-09) ordered the full run Steps 5–12 with
decisions as TODO for the end. Thresholds stay null in
`config/risk_rules.yaml`; threshold-set cases live only in test fixtures.

## Design

### Engine shape (pure, no I/O in a rule)
`domain/inputs.py` holds one frozen dataclass, `RuleInputs`: company id,
latest `period_end`, latest-period metrics by id, metric history by id
(sorted by period), current + prior validated statements (same
`period_type`), the latest FR-3 `DataQualityReport` (or None), and the
`ThresholdSet`. Each rule file holds one pure function
`evaluate_<name>(inputs: RuleInputs) -> RiskFinding`. `domain/outcome.py`
builds a `RiskFinding` + its `Evidence` (output label `rule_produced`,
version = threshold version) from one call, so every rule labels and
evidences its finding the same way. `domain/engine.py` runs all 8 rules in
catalogue order; one rule raising unexpectedly never aborts the run — the
engine records that rule as a neutral observation stating it could not be
judged. `domain/registry.py` loads rule names from `config/risk_rules.yaml`
(single source of truth for names, as M3 does for metric names) and holds the
rule-test text from the catalogue; it raises if the YAML and the 8 rule
functions disagree.

### Thresholds
`domain/thresholds.py` holds the frozen `ThresholdSet` dataclass
(`Decimal | None` per threshold, `int | None` for the RULE-005 period count,
plus `version`) and two functions: `parse_thresholds(raw)` (pure, testable —
turns the YAML mapping into a `ThresholdSet`, raising on an unknown rule id
or a non-numeric threshold) and `load_thresholds(config_dir=None)` (reads
`config/risk_rules.yaml` through `core.config.load_domain_config`). No
threshold number appears in code; test fixtures build their own
`ThresholdSet` directly (threshold-set cases) or parse a small inline YAML
mapping (config-change case).

### Rule logic (summary; the spec rule table is authoritative)
- RULE-001: fire if MET-009 < `min_current_ratio` or MET-010 <
  `min_quick_ratio`. Both legs threshold-dependent.
- RULE-002: fire if MET-005 < `min_net_margin` (threshold leg) or
  `net_income` < 0 (threshold-free leg, still judged when the threshold is
  null).
- RULE-003: fire if MET-011 > `max_debt_to_equity` or MET-013 <
  `min_interest_coverage`. Both legs threshold-dependent.
- RULE-004: fire if MET-015 < 0 (threshold-free leg) or MET-016 <
  `min_fcf_margin` (threshold leg).
- RULE-005: fire if MET-003 or MET-004 falls for
  `consecutive_declining_periods` steps in a row ending at the latest period;
  needs that many + 1 computed values, else insufficient data. Affected
  periods are the declining run.
- RULE-006: fire if `net_income` rises and `operating_cash_flow` falls
  (current vs prior statement). Strict comparisons; flat does not fire.
- RULE-007: fire if (`revenue` rises and `operating_cash_flow` falls) or
  receivables growth > revenue growth. A zero prior value makes a
  growth-rate leg unevaluable; direction legs still work.
- RULE-008: fire if the latest FR-3 report failed (`passed=False`) or names
  missing inputs, stale inputs, or error flags; the reason names each one.
  No report at all → neutral observation, cannot judge.

### API and persistence
`m4_risk/api.py` is the only public door. It loads the company and validated
statements through `m2_validation/api.py` (`get_company`,
`list_valid_statements`, `get_latest_report`), fresh metrics through
`m3_analysis/api.py` (`calculate_metrics`), thresholds through
`domain/thresholds.py`, then runs `domain/engine.py`. Only the latest
`period_type` (the latest statement's type) is evaluated, so annual and
quarterly periods never mix. A company with no validated statements raises
`RiskDomainError("insufficient_data", 422)` — there is no period to attach a
finding to. `repository.py` persists through SQLAlchemy Core reflection of
the Step 1 tables (`analysis_snapshots`, `evidence_records`,
`risk_findings`), inserts only, under a new snapshot id — the same pattern
M3 uses, so M4 never imports another module's ORM models. `list_latest`
reads the newest snapshot and rebuilds `RiskFinding`s (trends are not
stored). `schemas.py` holds `RiskEvaluationResponse`; `router.py` holds the
three endpoints; `main.py` mounts the router and handles `RiskDomainError`.
No new migration: the Step 1 `risk_findings` table already holds every
`RiskFinding` field. One small fix outside M4: add `RiskFindingRow` to the
Step 1 immutability guard in `m2_validation/models/__init__.py` (it was the
only Step 1 row type missing from it), plus an `insufficient_data` entry in
`core/errors.py` `DEFAULT_MESSAGES` so the 422 error has a plain message.

## Files and modules touched
- `specs/m4-risk/spec.md`, `plan.md`, `tasks.md` (completed in place).
- New: `backend/app/modules/m4_risk/domain/inputs.py`,
  `errors.py`, `thresholds.py`, `registry.py`, `outcome.py`,
  `rule_001_liquidity.py`, `rule_002_profitability.py`,
  `rule_003_leverage.py`, `rule_004_free_cash_flow.py`,
  `rule_005_margin_pressure.py`, `rule_006_profit_cash_divergence.py`,
  `rule_007_sales_cash_divergence.py`, `rule_008_data_quality.py`,
  `engine.py`; `backend/app/modules/m4_risk/api.py`, `repository.py`,
  `schemas.py`, `router.py`, `models.py` (docstring: no M4-owned tables),
  `README.md` (update).
- Changed: `backend/app/main.py` (mount router + error handler),
  `backend/app/modules/m2_validation/models/__init__.py` (immutability
  guard), `backend/app/core/errors.py` (`insufficient_data` message),
  `backend/tests/invariants/test_invariants.py` (un-skip M4 test).
- New tests: `backend/tests/unit/m4_risk/` (one file per rule file, plus
  thresholds/registry/engine/api tests), `backend/tests/integration/
  test_m4_risk_flow.py`.
- Docs: `docs/04-specs/risk.md` (companion to the catalogue),
  `docs/03-design/api.md`, `docs/01-requirements/rtm.md`, `STATUS.md`,
  `CHANGELOG.md`, `docs/06-management/pending-decisions.md`,
  `~/workspace/your_files/fyp-handover/DECISIONS-FOR-END-OF-PROJECT.md`
  (section D).

## Data and contracts
Contracts reused, not rebuilt: `RiskFinding` / `FindingLabel`
(`backend/app/contracts/risk.py`), `Evidence`
(`backend/app/contracts/evidence.py`, output label `rule_produced`),
`MetricResult` (`backend/app/contracts/metrics.py`),
`FinancialStatement` / `DataQualityReport`
(`backend/app/contracts/canonical.py`). Thresholds live only in
`config/risk_rules.yaml` (FR-6). Module imports only through `api.py`
(import-linter layers `[m8, m7, m6, m4, m5, m3, m2, m1]` allow m4 → m3, m2).

## Errors and edge cases
- Unknown company → 404 (`not_found`, via the M2/M3 error conversion).
- Company with no validated statements → 422 `insufficient_data` (no
  period exists to attach a finding to); the API never invents a period.
- Unknown rule id on `evaluate_rule` / single-rule endpoint → 404.
- Metric status not `computed` → that rule leg is unevaluable; all legs
  unevaluable → neutral observation naming each missing input.
- Threshold `null` → neutral observation, threshold not set, no judgement
  on that leg (D1); threshold-free legs still judged.
- RULE-005 with fewer than N+1 computed margin values → insufficient data.
- RULE-007 growth leg with a zero prior value → that leg unevaluable.
- RULE-008 with no validation report → neutral observation, cannot judge.
- One rule raising unexpectedly → engine records a neutral observation for
  that rule only; the run continues.
- Second run → new snapshot id, new rows; old rows are never edited
  (immutability guard now covers `RiskFindingRow`).

## Test strategy (unit, integration, invariant)
- Unit, one test file per source file (`backend/tests/unit/m4_risk/`):
  threshold-set AND threshold-null cases for RULE-001–RULE-005; fire, pass,
  flat, and missing-input cases for RULE-006/RULE-007; missing / stale /
  failed / clean / no-report cases for RULE-008; config parsing (nulls,
  set values, unknown rule, bad value) and registry agreement tests;
  engine tests (all 8 findings, one-rule failure does not abort the run,
  every finding carries its Evidence).
- Threshold-set cases build the `ThresholdSet` in the test fixture only —
  `config/risk_rules.yaml` stays null.
- Integration (`backend/tests/integration/test_m4_risk_flow.py`): seed a
  TEST company (3 annual statements, like the M3 flow test), validate, POST
  `/api/v1/risk/companies/{id}` → 8 findings persisted, GET reads them back,
  single-rule GET works, unknown company 404, invalid statement refused
  (no findings for its period), second run writes new rows and old rows are
  immutable.
- Invariant: un-skip `test_every_risk_rule_returns_its_evidence` — it runs
  all 8 rules over synthetic TEST inputs and asserts every finding carries
  a complete Evidence record.
- No golden tests: risk rules judge metrics, they do not calculate values
  from filings; hand calculation is covered by the unit tests.

## Risks
- Threshold semantics: the D1 refinement (threshold-free legs judged under
  null thresholds) is a judgement call — recorded as `TODO(supervisor)` in
  the spec and the decisions list, not hidden.
- RULE-005 history: metric history must be same-`period_type` and sorted;
  the API filters to the latest period type before the engine sees it.
- `risk_findings.affected_periods` is a JSON column: stored as ISO date
  strings, rebuilt to `date` on read.
