# m4_risk — RULE-003 leverage risk: debt-to-equity vs config, interest coverage vs config (FR-5).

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


def evaluate_leverage(inputs: RuleInputs) -> RiskFinding:
    """Fire when debt-to-equity is above its config value or interest coverage is below its own.

    Negative or zero shareholders' equity fires threshold-free
    (AUD-011): D/E is not meaningful there and must never pass a maximum
    check as a negative ratio. The two ratio legs need thresholds: with
    both null (not_configured, D103) they make no judgement.
    With one threshold null, that leg is reported not evaluated with
    its reason and never fires; the set leg is still judged, and a
    clean "did not fire" is never claimed while a leg is unjudged.
    """
    thresholds = inputs.thresholds
    equity = statement_item(inputs.current_statement, "shareholders_equity")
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
        "shareholders_equity": str(equity) if equity is not None else "not reported",
        "threshold:max_debt_to_equity": threshold_input(thresholds.max_debt_to_equity),
        "threshold:min_interest_coverage": threshold_input(thresholds.min_interest_coverage),
    }
    source, filing_or_field = metric_source(inputs, "MET-011", "MET-013")
    if equity is not None and equity <= 0:
        return build_finding(
            rule_id="RULE-003",
            name=rule_name("RULE-003"),
            inputs=inputs,
            triggered=True,
            reason=(
                f"Shareholders' equity is not positive ({equity}), so "
                "debt-to-equity is not meaningful and leverage cannot be "
                "judged safe from the ratio. Interest coverage "
                f"{interest_coverage if interest_coverage is not None else 'unavailable'}."
            ),
            result="risk finding: rule fired",
            affected_periods=[inputs.period_end],
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-003"],
            source=source,
            filing_or_field=filing_or_field,
        )
    if thresholds.max_debt_to_equity is None and thresholds.min_interest_coverage is None:
        return build_finding(
            rule_id="RULE-003",
            name=rule_name("RULE-003"),
            inputs=inputs,
            triggered=False,
            reason=(
                "Leverage thresholds are not set (not_configured, "
                "not set in config), so this rule "
                "was not evaluated and no risk judgement was made. Debt-to-equity "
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
    not_evaluated: list[str] = []
    if thresholds.max_debt_to_equity is None:
        not_evaluated.append(
            "debt-to-equity leg (threshold max_debt_to_equity is not set, "
            "so no judgement was made on that leg)"
        )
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
    if thresholds.min_interest_coverage is None:
        not_evaluated.append(
            "interest coverage leg (threshold min_interest_coverage is not "
            "set, so no judgement was made on that leg)"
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
        if not_evaluated:
            reason += " Not evaluated: " + "; ".join(not_evaluated) + "."
        return build_finding(
            rule_id="RULE-003",
            name=rule_name("RULE-003"),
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
            name=rule_name("RULE-003"),
            inputs=inputs,
            triggered=False,
            reason=(
                "Insufficient data: "
                + "; ".join(missing)
                + "."
                + (" Not evaluated: " + "; ".join(not_evaluated) + "." if not_evaluated else "")
            ),
            result="neutral observation: insufficient data",
            affected_periods=[inputs.period_end],
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-003"],
            source=source,
            filing_or_field=filing_or_field,
        )
    if not_evaluated:
        return build_finding(
            rule_id="RULE-003",
            name=rule_name("RULE-003"),
            inputs=inputs,
            triggered=False,
            reason=("; ".join(passed) + ". Not evaluated: " + "; ".join(not_evaluated) + "."),
            result="neutral observation: threshold not set",
            affected_periods=[inputs.period_end],
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-003"],
            source=source,
            filing_or_field=filing_or_field,
        )
    return build_finding(
        rule_id="RULE-003",
        name=rule_name("RULE-003"),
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
