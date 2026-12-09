# M4 — Risk and divergence detection engine

Objective O4. Run the 8 written risk rules and detect divergent signals.

Inputs: M3 metric results, validated statements and the FR-3 validation
result (all through the M2/M3 public APIs). Outputs: structured findings,
each with rule, inputs, threshold, threshold version, affected periods,
result, and its Evidence record.

Thresholds live in `config/risk_rules.yaml` (all null until the supervisor
confirms a number). A rule whose threshold is null returns a neutral
observation stating the threshold is not set, with no risk judgement on
that leg; the threshold-free legs (RULE-002 negative net income, RULE-004
negative free cash flow) are still judged.
