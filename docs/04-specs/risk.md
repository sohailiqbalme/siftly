---
id: DOC-RISK-SPEC
title: Risk Rules Engine Specification (M4)
version: 0.1
status: draft
owner: TODO(supervisor)
last_updated: 2026-12-09
---

# Risk Rules Engine Specification (FR-5, FR-6, O4)

> Living specification for Step 6 (`M4`). Source spec: `specs/m4-risk/spec.md`.
> Rule source: `docs/04-specs/risk-rules.md` (8 rules) — the only rule source.
> No rule is implemented unless it is in the catalogue (FR-21.6).

## 1. Rule set (D0)

All 8 catalogue rules, each one pure function (validated inputs in,
`RiskFinding` out, no I/O inside a rule), one file per rule under
`backend/app/modules/m4_risk/domain/` (`rule_001_liquidity.py` … 
`rule_008_data_quality.py`). The registry (`domain/registry.py`) loads
`config/risk_rules.yaml` as the single source of truth for rule names and
raises if the YAML and the 8 rule functions disagree.

## 2. Thresholds (D1, FR-6)

Thresholds live only in `config/risk_rules.yaml`, read at run time
(`domain/thresholds.py`); no threshold number appears in code. Every
threshold for RULE-001–RULE-005 is `null` until the supervisor confirms a
number (`TODO(supervisor)`); the threshold version in the file is
`0.1.0-provisional`, and it is recorded in every finding
(`threshold_version` and the Evidence `version`). Changing a threshold in
the config changes the finding with no code change.

A threshold-dependent leg whose threshold is `null` returns a neutral
observation stating the threshold is not set, with no risk judgement made
on that leg. The two threshold-free legs — net income negative (RULE-002)
and free cash flow negative (RULE-004) — are still judged when the
threshold is `null`, because they need no threshold; a finding that fires
on a threshold-free leg says so, and a finding that does not fire on it
states the threshold leg was not judged. This refinement is
`TODO(supervisor)` to confirm.

## 3. Validated-only input gate (D2)

RULE-001–RULE-005 read M3 `MetricResult`s through `m3_analysis/api.py`
(`calculate_metrics`); RULE-006/RULE-007 read validated statement items
through `m2_validation/api.py` (`list_valid_statements`, M3-side keys:
`net_income`, `operating_cash_flow`, `revenue`, `trade_receivables`);
RULE-008 reads the latest FR-3 validation result through
`m2_validation/api.py` (`get_latest_report`). An invalid or unvalidated
row is refused, never used. Only the latest `period_type` is evaluated, so
annual and quarterly periods never mix. Metric results are matched to
statements by `period_end` (the same matching M3 read-back uses); annual
and quarterly filings sharing one period-end date are not distinguished.

## 4. Fail-closed findings (D3)

Every finding is a `RiskFinding` (contract `1.0.0`): a fired rule is a risk
finding (`triggered=True`); a rule that passes cleanly is a neutral
observation (`triggered=False`); a rule that cannot judge (missing input,
unset threshold) is a neutral observation stating why. A metric whose M3
status is not `computed` is an unavailable input for the rule that needs
it. When every leg of a rule is unevaluable, the finding names each missing
input. When one leg fires, the finding fires even if another leg is
unevaluable; the reason names the unevaluable leg. A zero prior-period
value makes a growth-rate leg unevaluable (RULE-007); direction legs (up /
down by comparison only) still work. Flat (equal) values are neither up
nor down, so they do not fire (RULE-006/RULE-007). RULE-005 needs its
period count + 1 computed margin values to judge; fewer values mean
insufficient data. RULE-008 with no validation report at all returns a
neutral observation stating it cannot judge — absence of a report is
unknown quality, not bad quality. One rule raising unexpectedly never
aborts a run: the engine records that rule as a neutral observation
stating it could not be judged.

## 5. Findings and evidence (FR-9)

Every finding carries its rule, inputs, threshold, threshold version,
affected periods, result, and its Evidence record (output label
`rule_produced`, version = threshold version). Affected periods are the
latest period for most rules, both periods for the divergence rules, and
the declining run for RULE-005.

## 6. Persistence (D4)

M4 writes `RiskFinding` rows through its repository (the Step 1
`risk_findings` table, inserts only, under a new snapshot id); a finding
is never recalculated in place — a new run writes new rows. No new
migration was needed. The `RiskFindingRow` ORM model is covered by the
Step 1 immutability guard. A company with no validated statements raises
`insufficient_data` (422) — there is no period to attach a finding to,
and the API never invents one.

## 7. Public API (D5, FR-22)

`m4_risk/api.py` only: `evaluate_rules` (all 8 rules), `evaluate_rule`
(one rule), `evaluate_and_persist_rules` (evaluate + persist under a new
snapshot id), `list_latest_findings`. HTTP endpoints under `/api/v1/risk`:
`POST /companies/{company_id}` (201), `GET /companies/{company_id}`,
`GET /companies/{company_id}/rules/{rule_id}`. No other module imports
the domain.
