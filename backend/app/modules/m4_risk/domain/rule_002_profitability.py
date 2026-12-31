# m4_risk — RULE-002 profitability risk: net margin vs config, or net income negative (FR-5).

from app.contracts.risk import RiskFinding
from app.modules.m4_risk.domain.inputs import (
    RuleInputs,
    computed_value,
    metric_unavailable_reason,
    statement_item,
)
from app.modules.m4_risk.domain.outcome import (
    build_finding,
    metric_source,
    threshold_input,
)
from app.modules.m4_risk.domain.registry import RULE_TEST_TEXT, rule_name


def evaluate_profitability(inputs: RuleInputs) -> RiskFinding:
    """Fire when net margin falls below its config value or net income is negative.

    The net-income leg needs no threshold, so it is still judged when the
    margin threshold is null (not set in config); the margin leg is not
    judged while it is null (spec D1 refinement).
    """
    thresholds = inputs.thresholds
    margin = computed_value(inputs, "MET-005")
    net_income = statement_item(inputs.current_statement, "net_income")
    evidence_inputs = {
        "MET-005 net margin": (
            str(margin) if margin is not None else metric_unavailable_reason(inputs, "MET-005")
        ),
        "net_income": str(net_income) if net_income is not None else "not reported",
        "threshold:min_net_margin": threshold_input(thresholds.min_net_margin),
    }
    source, filing_or_field = metric_source(inputs, "MET-005")
    if thresholds.min_net_margin is None:
        if net_income is None:
            return build_finding(
                rule_id="RULE-002",
                name=rule_name("RULE-002"),
                inputs=inputs,
                triggered=False,
                reason=(
                    "Net margin threshold is not set (not_configured, D103) and net "
                    "income was not reported, so this rule cannot judge."
                ),
                result="neutral observation: threshold not set",
                affected_periods=[inputs.period_end],
                evidence_inputs=evidence_inputs,
                formula=RULE_TEST_TEXT["RULE-002"],
                source=source,
                filing_or_field=filing_or_field,
            )
        if net_income < 0:
            return build_finding(
                rule_id="RULE-002",
                name=rule_name("RULE-002"),
                inputs=inputs,
                triggered=True,
                reason=(
                    f"Net income is negative ({net_income}). The net margin "
                    "threshold is not set (not_configured, D103), so the margin leg "
                    "was not judged."
                ),
                result="risk finding: rule fired",
                affected_periods=[inputs.period_end],
                evidence_inputs=evidence_inputs,
                formula=RULE_TEST_TEXT["RULE-002"],
                source=source,
                filing_or_field=filing_or_field,
            )
        return build_finding(
            rule_id="RULE-002",
            name=rule_name("RULE-002"),
            inputs=inputs,
            triggered=False,
            reason=(
                f"Net income is not negative ({net_income}). The net margin "
                "threshold is not set (not_configured, D103), so the margin leg "
                "was not judged."
            ),
            result="neutral observation: threshold not set",
            affected_periods=[inputs.period_end],
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-002"],
            source=source,
            filing_or_field=filing_or_field,
        )
    fired: list[str] = []
    missing: list[str] = []
    passed: list[str] = []
    if margin is None:
        missing.append(metric_unavailable_reason(inputs, "MET-005"))
    elif margin < thresholds.min_net_margin:
        fired.append(f"net margin {margin} is below {thresholds.min_net_margin}")
    else:
        passed.append(f"net margin {margin} is not below {thresholds.min_net_margin}")
    if net_income is None:
        missing.append("net_income was not reported")
    elif net_income < 0:
        fired.append(f"net income is negative ({net_income})")
    else:
        passed.append(f"net income is not negative ({net_income})")
    if fired:
        reason = "; ".join(fired) + "."
        if missing:
            reason += " Not judged: " + "; ".join(missing) + "."
        return build_finding(
            rule_id="RULE-002",
            name=rule_name("RULE-002"),
            inputs=inputs,
            triggered=True,
            reason=reason,
            result="risk finding: rule fired",
            affected_periods=[inputs.period_end],
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-002"],
            source=source,
            filing_or_field=filing_or_field,
        )
    if missing:
        return build_finding(
            rule_id="RULE-002",
            name=rule_name("RULE-002"),
            inputs=inputs,
            triggered=False,
            reason="Insufficient data: " + "; ".join(missing) + ".",
            result="neutral observation: insufficient data",
            affected_periods=[inputs.period_end],
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-002"],
            source=source,
            filing_or_field=filing_or_field,
        )
    return build_finding(
        rule_id="RULE-002",
        name=rule_name("RULE-002"),
        inputs=inputs,
        triggered=False,
        reason="; ".join(passed) + ".",
        result="neutral observation: rule did not fire",
        affected_periods=[inputs.period_end],
        evidence_inputs=evidence_inputs,
        formula=RULE_TEST_TEXT["RULE-002"],
        source=source,
        filing_or_field=filing_or_field,
    )
