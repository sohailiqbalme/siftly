# m4_risk — RULE-003 leverage risk: debt-to-equity vs config, interest coverage vs config (FR-5).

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
from app.modules.m4_risk.domain.registry import RULE_TEST_TEXT


def evaluate_leverage(inputs: RuleInputs) -> RiskFinding:
    """Fire when debt-to-equity is above its config value or interest coverage is below its own.

    Both legs need a threshold: with both thresholds null (TODO(supervisor))
    the rule returns a neutral observation and makes no risk judgement.
    """
    thresholds = inputs.thresholds
    debt_to_equity = computed_value(inputs, "MET-011")
    interest_coverage = computed_value(inputs, "MET-013")
    evidence_inputs = {
        "MET-011 debt-to-equity": (
            str(debt_to_equity)
            if debt_to_equity is not None
            else metric_unavailable_reason(inputs, "MET-011")
        ),
        "MET-013 interest coverage": (
            str(interest_coverage)
            if interest_coverage is not None
            else metric_unavailable_reason(inputs, "MET-013")
        ),
        "threshold:max_debt_to_equity": threshold_input(thresholds.max_debt_to_equity),
        "threshold:min_interest_coverage": threshold_input(thresholds.min_interest_coverage),
    }
    source, filing_or_field = metric_source(inputs, "MET-011", "MET-013")
    if thresholds.max_debt_to_equity is None and thresholds.min_interest_coverage is None:
        return build_finding(
            rule_id="RULE-003",
            name="Leverage risk",
            inputs=inputs,
            triggered=False,
            reason=(
                "Leverage thresholds are not set (TODO(supervisor)), so no risk "
                "judgement was made. Debt-to-equity "
                f"{debt_to_equity if debt_to_equity is not None else 'unavailable'}; "
                "interest coverage "
                f"{interest_coverage if interest_coverage is not None else 'unavailable'}."
            ),
            result="neutral observation: threshold not set",
            affected_periods=[inputs.period_end],
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-003"],
            source=source,
            filing_or_field=filing_or_field,
        )
    fired: list[str] = []
    missing: list[str] = []
    passed: list[str] = []
    if thresholds.max_debt_to_equity is not None:
        if debt_to_equity is None:
            missing.append(metric_unavailable_reason(inputs, "MET-011"))
        elif debt_to_equity > thresholds.max_debt_to_equity:
            fired.append(
                f"debt-to-equity {debt_to_equity} is above {thresholds.max_debt_to_equity}"
            )
        else:
            passed.append(
                f"debt-to-equity {debt_to_equity} is not above {thresholds.max_debt_to_equity}"
            )
    if thresholds.min_interest_coverage is not None:
        if interest_coverage is None:
            missing.append(metric_unavailable_reason(inputs, "MET-013"))
        elif interest_coverage < thresholds.min_interest_coverage:
            fired.append(
                f"interest coverage {interest_coverage} is below {thresholds.min_interest_coverage}"
            )
        else:
            passed.append(
                f"interest coverage {interest_coverage} is not below "
                f"{thresholds.min_interest_coverage}"
            )
    if fired:
        reason = "; ".join(fired) + "."
        if missing:
            reason += " Not judged: " + "; ".join(missing) + "."
        return build_finding(
            rule_id="RULE-003",
            name="Leverage risk",
            inputs=inputs,
            triggered=True,
            reason=reason,
            result="risk finding: rule fired",
            affected_periods=[inputs.period_end],
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-003"],
            source=source,
            filing_or_field=filing_or_field,
        )
    if missing:
        return build_finding(
            rule_id="RULE-003",
            name="Leverage risk",
            inputs=inputs,
            triggered=False,
            reason="Insufficient data: " + "; ".join(missing) + ".",
            result="neutral observation: insufficient data",
            affected_periods=[inputs.period_end],
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-003"],
            source=source,
            filing_or_field=filing_or_field,
        )
    return build_finding(
        rule_id="RULE-003",
        name="Leverage risk",
        inputs=inputs,
        triggered=False,
        reason="; ".join(passed) + ".",
        result="neutral observation: rule did not fire",
        affected_periods=[inputs.period_end],
        evidence_inputs=evidence_inputs,
        formula=RULE_TEST_TEXT["RULE-003"],
        source=source,
        filing_or_field=filing_or_field,
    )
