# Spec: Risk and divergence detection engine
Objective: O4   Module: M4   Status: draft

## Purpose
Evaluate the 8 documented risk rules and detect divergent signals (FR-5, FR-6).
Every rule comes only from `docs/04-specs/risk-rules.md` (8 rules, FR-21.6). No
rule is implemented unless it is in the catalogue. The engine reads only
validated data: RULE-001–RULE-005 read M3 `MetricResult`s through
`m3_analysis/api.py`; RULE-006/RULE-007 read validated statement items through
`m2_validation/api.py`; RULE-008 reads the FR-3 validation result through
`m2_validation/api.py`. An invalid or unvalidated row is refused, never used.
A rule with a missing input, or with an unset threshold, returns a neutral
observation stating why — never a guessed number.

## The key Step 6 fact — thresholds are ALL null
`config/risk_rules.yaml` has every threshold for RULE-001–RULE-005 as `null`
(`TODO(supervisor)`); the risk-rules catalogue says "No threshold number is
invented here". This step does NOT invent threshold numbers. Per D1 below, a
threshold-dependent leg whose threshold is `null` returns a structured finding
labelled as a neutral observation stating the threshold is not set, with no
risk judgement made on that leg. RULE-006/RULE-007 need no threshold
(direction checks) and RULE-008 needs none (it reads FR-3 validation results)
— those three are fully buildable and testable now.

## Requirements

- **M4-01 (FR-5, D0):** The engine implements all 8 catalogue rules, each as
  one pure function: validated inputs in, `RiskFinding` out, no I/O inside a
  rule (one file per rule in `backend/app/modules/m4_risk/domain/`).
- **M4-02 (FR-5, FR-9, D3):** Every finding is a `RiskFinding` (contract
  `1.0.0`): `rule_id`, `name`, `company_id`, `period_end`, `label`
  (`risk_finding` / `neutral_observation`), `triggered` (bool),
  `threshold_version`, `affected_periods`, `reason`, and an `Evidence` record
  (source, filing/field, formula, inputs, version, result, output label
  `rule_produced`). A fired rule is a risk finding (`triggered=True`); a rule
  that passes cleanly is a neutral observation (`triggered=False`); a rule
  that cannot judge (missing input, unset threshold) is a neutral observation
  stating why (`triggered=False`).
- **M4-03 (FR-6, D1):** Thresholds are read from `config/risk_rules.yaml` at
  run time, never written in code. The threshold version used is recorded in
  every finding (`threshold_version` and the Evidence `version`). Changing a
  threshold in the config changes the finding with no code change. A
  threshold-dependent leg with a `null` threshold returns a neutral
  observation stating the threshold is not set (`TODO(supervisor)`), with no
  risk judgement on that leg. The two threshold-free legs — net income
  negative (RULE-002) and free cash flow negative (RULE-004) — are still
  judged when the threshold is `null`, because they need no threshold; a
  finding that fires on a threshold-free leg says so, and a finding that does
  not fire on it states the threshold leg was not judged.
- **M4-04 (FR-5):** RULE-001–RULE-005 evaluate the latest period of one
  `period_type` (annual and quarterly periods are never mixed, as in M3).
  RULE-005 uses the metric history ending at the latest period.
- **M4-05 (FR-5):** RULE-006/RULE-007 are direction checks over two periods
  (this period and last period, same `period_type`): net income up +
  operating cash flow down (RULE-006); revenue up + operating cash flow
  down, or receivables growth higher than revenue growth (RULE-007). No
  threshold. Flat (equal) values are neither up nor down, so they do not fire.
- **M4-06 (FR-5):** RULE-008 reads the latest FR-3 validation result
  (`m2_validation/api.py` `get_latest_report`): a needed input that is
  missing, a stale filing, or a failed FR-3 check produces a risk finding
  naming the input and the reason. No threshold. When no validation report
  exists for the company, the rule returns a neutral observation stating it
  cannot judge, because absence of a report is unknown quality, not bad
  quality.
- **M4-07 (FR-5, FR-22, D5):** Public API: the engine is exposed only
  through `m4_risk/api.py` (`evaluate_rules`, `evaluate_rule`,
  `evaluate_and_persist_rules`, `list_latest_findings`), plus versioned HTTP
  endpoints under `/api/v1/risk`. Results are persisted as `RiskFinding` rows
  through the M4 repository (the Step 1 `risk_findings` table, inserts only);
  a finding is never recalculated in place — a new run writes new rows under
  a new snapshot id. No new migration is needed.
- **M4-08 (FR-5):** Fail closed: a rule with a missing input returns a
  neutral observation ("insufficient data") naming the missing input, never a
  guessed number; an invalid (unvalidated) row is refused before any rule
  sees it (all reads go through the M2/M3 public APIs). One failed rule never
  aborts a run: the engine records that rule as a neutral observation stating
  it could not be judged, and the other rules still run.
- **M4-09 (FR-5, FR-6):** Statement item keys are the M3-side keys
  (`capital_expenditure`, `depreciation_and_amortisation`, `net_income`,
  `operating_cash_flow`, `revenue`, `trade_receivables`) when M4 reads
  validated statements through the M2 API. The known M1↔M3 key gap
  (`capex` / `depreciation_amortization` in M1 vs M3 keys) is recorded as a
  decision (D11); M4 invents no mapping layer silently.
- **M4-10:** No LLM calls, no real price fetching, no Yahoo Finance anywhere
  in this step. Prices are not read by M4 at all; metrics come only from M3.

## Rule table

| ID | Name | Inputs | Test | Threshold (config key) |
|---|---|---|---|---|
| RULE-001 | Liquidity risk | MET-009 current ratio, MET-010 quick ratio (latest period) | Current ratio below its config value, or quick ratio below its config value | `min_current_ratio`, `min_quick_ratio` (both null) |
| RULE-002 | Profitability risk | MET-005 net margin (latest period); `net_income` statement item | Net margin below its config value, or net income negative | `min_net_margin` (null); net-income leg needs no threshold |
| RULE-003 | Leverage risk | MET-011 debt-to-equity, MET-013 interest coverage (latest period) | Debt-to-equity above its config value, or interest coverage below its config value | `max_debt_to_equity`, `min_interest_coverage` (both null) |
| RULE-004 | Free cash flow risk | MET-015 free cash flow, MET-016 FCF margin (latest period) | Free cash flow negative, or FCF margin below its config value | `min_fcf_margin` (null); FCF-negative leg needs no threshold |
| RULE-005 | Margin pressure | MET-003 gross margin, MET-004 operating margin history | Gross margin or operating margin falls for a set number of periods in a row | `consecutive_declining_periods` (null) |
| RULE-006 | Divergence — profit up, cash down | `net_income`, `operating_cash_flow` (this + last period) | Net income rises from last period and operating cash flow falls | None (direction check) |
| RULE-007 | Divergence — sales up, cash down | `revenue`, `operating_cash_flow`, `trade_receivables` (this + last period) | Revenue rises and operating cash flow falls, or receivables growth higher than revenue growth | None (direction check) |
| RULE-008 | Data quality | Latest FR-3 `DataQualityReport` | A needed input is missing, a filing is stale, or an FR-3 check fails | None (validation result) |

"Not applicable" / "insufficient data" rules, per rule: a metric whose M3
status is not `computed` is an unavailable input for the rule that needs it.
When every leg of a rule is unevaluable, the finding is a neutral observation
naming each missing input. When one leg fires, the finding fires even if
another leg is unevaluable; the reason names the unevaluable leg. A zero
prior-period value makes a growth-rate leg unevaluable (division by zero is
never guessed); direction legs (up/down by comparison only) still work.

## Acceptance criteria

- **FR-5 / All rules (M4-01, M4-02):** GIVEN the 8-rule catalogue WHEN the
  engine runs THEN every rule produces a finding — a risk finding, a neutral
  observation, or a fail-closed "cannot judge" outcome — none is missing,
  none is guessed.
- **FR-5 / Threshold rules (M4-03):** GIVEN RULE-001–RULE-005 with a
  threshold set in config WHEN evaluated THEN the finding matches hand
  calculation (fires when the metric crosses the threshold, neutral when it
  does not); GIVEN the same rules with the threshold `null` WHEN evaluated
  THEN the finding states the threshold is not set and makes no risk
  judgement on that leg.
- **FR-5 / Threshold-free legs (M4-03):** GIVEN RULE-002 with a null margin
  threshold and negative net income WHEN evaluated THEN it fires as a risk
  finding; GIVEN RULE-004 with a null FCF-margin threshold and negative free
  cash flow WHEN evaluated THEN it fires as a risk finding.
- **FR-5 / Divergence (M4-05):** GIVEN two periods where net income rises
  and operating cash flow falls WHEN RULE-006 runs THEN it fires; GIVEN the
  opposite directions THEN it does not fire. Same shape for RULE-007
  (revenue up + cash down, or receivables growing faster than revenue).
- **FR-5 / Data quality (M4-06):** GIVEN an input that is missing, stale, or
  failed FR-3 WHEN RULE-008 runs THEN it produces a finding naming the input
  and the reason; GIVEN no validation report WHEN RULE-008 runs THEN it
  returns a neutral observation stating it cannot judge.
- **FR-5 / Margin pressure (M4-04):** GIVEN margins falling for the
  configured number of periods in a row WHEN RULE-005 runs THEN it fires and
  names the declining periods; GIVEN fewer consecutive falls THEN it does not
  fire.
- **FR-6 / Config (M4-03):** GIVEN a threshold changed in
  `config/risk_rules.yaml` WHEN the engine runs THEN the finding uses the new
  value and records the new threshold version — with no code change.
- **FR-9 / Evidence (M4-02):** GIVEN any finding WHEN inspected THEN it
  carries its rule, inputs, threshold, threshold version, affected periods,
  result, and its Evidence record (output label `rule_produced`).
- **Fail closed (M4-08):** GIVEN a rule with a missing input WHEN evaluated
  THEN it returns a neutral observation ("insufficient data") with a reason,
  never a guessed number; GIVEN an invalid (unvalidated) row WHEN M4 is asked
  to use it THEN it is refused.
- **No invented data (M4-10):** GIVEN the test suite WHEN inspected THEN
  every fixture is clearly synthetic ("TEST"); threshold-set cases set the
  threshold only in the test's own config override / fixture, never in
  `config/risk_rules.yaml`, which stays null; no test calls the internet or a
  real LLM.
- **Quality bar:** `make check` exits 0 with zero warnings; backend pytest
  shows the new tests passing with the old tests still green; `gitleaks
  detect` clean (or reported as not runnable on this VM); no banned wording
  ("US only" etc.) anywhere new; `docker compose up` result recorded (needs
  a machine with Docker — this VM has none).

## Decisions D0–D5 (proposed, recorded for the end of the project)

- **D0 — Rule set.** The 8 rules in `docs/04-specs/risk-rules.md`. No rule is
  implemented unless it is in the catalogue.
- **D1 — Null thresholds (the key decision).** A rule whose threshold is
  `null` returns a neutral-observation finding stating the threshold is not
  set (`TODO(supervisor)`), with no risk judgement made on that leg. The rule
  is still built, tested, and wired — it starts judging the moment a
  supervisor confirms a number in `config/risk_rules.yaml`, with no code
  change. Refinement: the two threshold-free legs (RULE-002 net income
  negative, RULE-004 FCF negative) are still judged when the threshold is
  null. Recorded in section D of the handover decisions list.
- **D2 — Rule inputs.** RULE-001–RULE-005 read M3 `MetricResult`s via the M3
  API (current ratio MET-009, quick ratio MET-010, net margin MET-005, net
  income from the statement item, debt-to-equity MET-011, interest coverage
  MET-013, FCF MET-015, FCF margin MET-016, gross/operating margin MET-003 /
  MET-004); RULE-006/RULE-007 read validated statement items via the M2 API
  (net income, operating cash flow, revenue, trade receivables, this period
  and last period, M3-side keys); RULE-008 reads the FR-3 validation result
  via the M2 API.
- **D3 — Finding labels.** Every finding is labelled `risk_finding` or
  `neutral_observation` per the `FindingLabel` contract; a fired rule is a
  risk finding, a rule that passes cleanly is a neutral observation, a rule
  that cannot judge (missing input, unset threshold) is a neutral observation
  stating why.
- **D4 — Rule persistence.** M4 writes `RiskFinding` rows through its
  repository (the Step 1 `risk_findings` table, inserts only, under a new
  snapshot id); a finding is never recalculated in place — a new run writes
  new rows. The `RiskFindingRow` ORM model is added to the Step 1
  immutability guard (it was the only Step 1 row type missing from it).
- **D5 — API shape.** `evaluate_rules` (all 8 rules for a company),
  `evaluate_rule` (one rule), `evaluate_and_persist_rules` (evaluate +
  persist under a new snapshot id), `list_latest_findings` on
  `m4_risk/api.py`, plus HTTP endpoints `POST /api/v1/risk/companies/{id}`
  (201), `GET /api/v1/risk/companies/{id}`,
  `GET /api/v1/risk/companies/{id}/rules/{rule_id}`. No other module imports
  the domain.

## Inputs and outputs (link to contracts)
Inputs: `MetricResult` (M3, contract `1.0.0`), `FinancialStatement`
(validated only, via M2 API), `DataQualityReport` (FR-3, via M2 API),
thresholds from `config/risk_rules.yaml` (version `0.1.0-provisional`).
Outputs: `RiskFinding` rows with `Evidence` (output label `rule_produced`),
persisted in the Step 1 `risk_findings` table.

## Out of scope
Peer engine (Step 7 / M5), report builder (Step 8 / M6),
verifier/assistant (Steps 9–10 / M7–M8), UI (Step 11 / M9), evaluation
(Step 12 / M10), LLM calls, price provider selection or fetching, changing
validation rules or metric formulas, inventing threshold numbers, or
real-company seed data beyond the test fixtures.

## Open questions
- `TODO(supervisor)`: confirm every threshold number in
  `config/risk_rules.yaml` (RULE-001–RULE-005) and the RULE-005 period count.
- `TODO(supervisor)`: confirm the D1 refinement (threshold-free legs still
  judged when the threshold is null).
- `TODO(team)`: M1↔M3 item-key vocabulary gap (D11) — which vocabulary wins,
  or is a mapping layer added? M4 uses M3-side keys and records no silent
  mapping.
