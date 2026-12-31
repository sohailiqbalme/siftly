# m4_risk — RULE-004 free cash flow risk: FCF negative, or FCF margin vs config (FR-5).

from app.contracts.risk import RiskFinding
from app.modules.m4_risk.domain.inputs import (
    RuleInputs,
    computed_value,
    metric_unavailable_reason,
)
from app.modules.m4_risk.domain.outcome import (
    build_finding,
    metric_source,
    threshold_input,
)
from app.modules.m4_risk.domain.registry import RULE_TEST_TEXT, rule_name


def evaluate_free_cash_flow(inputs: RuleInputs) -> RiskFinding:
    """Fire when free cash flow is negative or FCF margin is below its config value.

    The negative-FCF leg needs no threshold, so it is still judged when the
    margin threshold is null (not set in config); the margin leg is not
    judged while it is null (spec D1 refinement).
    """
    thresholds = inputs.thresholds
    free_cash_flow = computed_value(inputs, "MET-015")
    fcf_margin = computed_value(inputs, "MET-016")
    evidence_inputs = {
        "MET-015 free cash flow": (
            str(free_cash_flow)
            if free_cash_flow is not None
            else metric_unavailable_reason(inputs, "MET-015")
        ),
        "MET-016 FCF margin": (
            str(fcf_margin)
            if fcf_margin is not None
            else metric_unavailable_reason(inputs, "MET-016")
        ),
        "threshold:min_fcf_margin": threshold_input(thresholds.min_fcf_margin),
    }
    source, filing_or_field = metric_source(inputs, "MET-015", "MET-016")
    if thresholds.min_fcf_margin is None:
        if free_cash_flow is None:
            return build_finding(
                rule_id="RULE-004",
                name=rule_name("RULE-004"),
                inputs=inputs,
                triggered=False,
                reason=(
                    "FCF margin threshold is not set (not_configured, D103) and free "
                    "cash flow was not calculated, so this rule cannot judge."
                ),
                result="neutral observation: threshold not set",
                affected_periods=[inputs.period_end],
                evidence_inputs=evidence_inputs,
                formula=RULE_TEST_TEXT["RULE-004"],
                source=source,
                filing_or_field=filing_or_field,
            )
        if free_cash_flow < 0:
            return build_finding(
                rule_id="RULE-004",
                name=rule_name("RULE-004"),
                inputs=inputs,
                triggered=True,
                reason=(
                    f"Free cash flow is negative ({free_cash_flow}). The FCF margin "
                    "threshold is not set (not_configured, D103), so the margin leg "
                    "was not judged."
                ),
                result="risk finding: rule fired",
                affected_periods=[inputs.period_end],
                evidence_inputs=evidence_inputs,
                formula=RULE_TEST_TEXT["RULE-004"],
                source=source,
                filing_or_field=filing_or_field,
            )
        return build_finding(
            rule_id="RULE-004",
            name=rule_name("RULE-004"),
            inputs=inputs,
            triggered=False,
            reason=(
                f"Free cash flow is not negative ({free_cash_flow}). The FCF margin "
                "threshold is not set (not_configured, D103), so the margin leg "
                "was not judged."
            ),
            result="neutral observation: threshold not set",
            affected_periods=[inputs.period_end],
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-004"],
            source=source,
            filing_or_field=filing_or_field,
        )
    fired: list[str] = []
    missing: list[str] = []
    passed: list[str] = []
    if free_cash_flow is None:
        missing.append(metric_unavailable_reason(inputs, "MET-015"))
    elif free_cash_flow < 0:
        fired.append(f"free cash flow is negative ({free_cash_flow})")
    else:
        passed.append(f"free cash flow is not negative ({free_cash_flow})")
    if fcf_margin is None:
        missing.append(metric_unavailable_reason(inputs, "MET-016"))
    elif fcf_margin < thresholds.min_fcf_margin:
        fired.append(f"FCF margin {fcf_margin} is below {thresholds.min_fcf_margin}")
    else:
        passed.append(f"FCF margin {fcf_margin} is not below {thresholds.min_fcf_margin}")
    if fired:
        reason = "; ".join(fired) + "."
        if missing:
            reason += " Not judged: " + "; ".join(missing) + "."
        return build_finding(
            rule_id="RULE-004",
            name=rule_name("RULE-004"),
            inputs=inputs,
            triggered=True,
            reason=reason,
            result="risk finding: rule fired",
            affected_periods=[inputs.period_end],
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-004"],
            source=source,
            filing_or_field=filing_or_field,
        )
    if missing:
        return build_finding(
            rule_id="RULE-004",
            name=rule_name("RULE-004"),
            inputs=inputs,
            triggered=False,
            reason="Insufficient data: " + "; ".join(missing) + ".",
            result="neutral observation: insufficient data",
            affected_periods=[inputs.period_end],
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-004"],
            source=source,
            filing_or_field=filing_or_field,
        )
    return build_finding(
        rule_id="RULE-004",
        name=rule_name("RULE-004"),
        inputs=inputs,
        triggered=False,
        reason="; ".join(passed) + ".",
        result="neutral observation: rule did not fire",
        affected_periods=[inputs.period_end],
        evidence_inputs=evidence_inputs,
        formula=RULE_TEST_TEXT["RULE-004"],
        source=source,
        filing_or_field=filing_or_field,
    )
