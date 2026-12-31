# m4_risk — RULE-005 margin pressure: margins falling for N periods in a row (FR-5).
"""Gap-aware (AUD-009): falls count only across immediately consecutive
periods of the same type/duration. A missing filing or an uncomputed
margin breaks the run; it is never bridged as if consecutive. The period
count is config (D103 project-defined): null is not_configured.
"""

from datetime import date

from app.contracts.risk import RiskFinding
from app.modules.m4_risk.domain.inputs import RuleInputs
from app.modules.m4_risk.domain.outcome import build_finding, metric_source, threshold_input
from app.modules.m4_risk.domain.registry import RULE_TEST_TEXT, rule_name
from app.modules.m4_risk.domain.threshold_distance import consecutive_declines


def evaluate_margin_pressure(inputs: RuleInputs) -> RiskFinding:
    """Fire when gross or operating margin falls for the configured periods in a row."""
    thresholds = inputs.thresholds
    periods_needed = thresholds.consecutive_declining_periods
    legs = {}
    evidence_inputs: dict[str, str] = {}
    for metric_id, label in (("MET-003", "gross margin"), ("MET-004", "operating margin")):
        history = sorted(inputs.metric_history.get(metric_id, ()), key=lambda r: r.period_end)
        count, computed_count, run, latest_computed = consecutive_declines(inputs, metric_id)
        legs[metric_id] = (label, count, computed_count, run, latest_computed, len(history))
        evidence_inputs[f"{metric_id} {label} history"] = (
            ", ".join(
                f"{r.period_end.isoformat()}={r.value if r.status == 'computed' else r.status}"
                for r in history
            )
            or "no values"
        )
        evidence_inputs[f"{metric_id} computed value count"] = str(computed_count)
        evidence_inputs[f"{metric_id} consecutive declines"] = str(count)
    evidence_inputs["threshold:consecutive_declining_periods"] = threshold_input(periods_needed)
    if periods_needed is not None:
        evidence_inputs["computed values needed to judge"] = str(periods_needed + 1)
    source, filing_or_field = metric_source(inputs, "MET-003", "MET-004")
    if periods_needed is None:
        return build_finding(
            rule_id="RULE-005",
            name=rule_name("RULE-005"),
            inputs=inputs,
            triggered=False,
            reason=(
                "Margin-pressure period count is not set (not_configured, "
                "not set in config), so this rule was not evaluated "
                "and no risk judgement was made."
            ),
            result="neutral observation: threshold not set",
            affected_periods=[inputs.period_end],
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-005"],
            source=source,
            filing_or_field=filing_or_field,
        )
    fired: list[str] = []
    missing: list[str] = []
    passed: list[str] = []
    best_run: list[date] = []
    for metric_id, (label, count, computed_count, run, latest_computed, total) in legs.items():
        if not latest_computed:
            missing.append(
                f"{metric_id} latest period did not compute, so the current "
                "margin run cannot be judged"
            )
            continue
        if computed_count < periods_needed + 1:
            missing.append(
                f"{metric_id} has {computed_count} computed value(s), "
                f"needs {periods_needed + 1} to judge {periods_needed} falls in a row"
            )
            continue
        if count >= periods_needed:
            fired.append(f"{label} fell {count} period(s) in a row (needs {periods_needed})")
            if len(run) > len(best_run):
                best_run = run
        else:
            passed.append(
                f"{label} fell {count} consecutive period(s) in a row "
                f"(needs {periods_needed}); gaps or uncomputed periods break the run"
            )
    if fired:
        reason = "; ".join(fired) + "."
        if missing:
            reason += " Not judged: " + "; ".join(missing) + "."
        return build_finding(
            rule_id="RULE-005",
            name=rule_name("RULE-005"),
            inputs=inputs,
            triggered=True,
            reason=reason,
            result="risk finding: rule fired",
            affected_periods=best_run or [inputs.period_end],
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-005"],
            source=source,
            filing_or_field=filing_or_field,
        )
    if missing and not passed:
        return build_finding(
            rule_id="RULE-005",
            name=rule_name("RULE-005"),
            inputs=inputs,
            triggered=False,
            reason="Insufficient data: " + "; ".join(missing) + ".",
            result="neutral observation: insufficient data",
            affected_periods=[inputs.period_end],
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-005"],
            source=source,
            filing_or_field=filing_or_field,
        )
    reason = "; ".join(passed) + "."
    if missing:
        reason += " Not judged: " + "; ".join(missing) + "."
    return build_finding(
        rule_id="RULE-005",
        name=rule_name("RULE-005"),
        inputs=inputs,
        triggered=False,
        reason=reason,
        result=(
            "neutral observation: insufficient data"
            if missing
            else "neutral observation: rule did not fire"
        ),
        affected_periods=[inputs.period_end],
        evidence_inputs=evidence_inputs,
        formula=RULE_TEST_TEXT["RULE-005"],
        source=source,
        filing_or_field=filing_or_field,
    )
