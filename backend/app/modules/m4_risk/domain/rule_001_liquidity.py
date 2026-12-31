# m4_risk — RULE-001 liquidity risk: current/quick ratio vs config (FR-5).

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


def evaluate_liquidity(inputs: RuleInputs) -> RiskFinding:
    """Fire when the current or quick ratio falls below its config value.

    Both legs need a threshold: with both thresholds null (not set in config)
    the rule returns a neutral observation and makes no risk judgement.
    With one threshold null, that leg is reported not evaluated with
    its reason and never fires; the set leg is still judged, and a
    clean "did not fire" is never claimed while a leg is unjudged.
    """
    thresholds = inputs.thresholds
    current = computed_value(inputs, "MET-009")
    quick = computed_value(inputs, "MET-010")
    evidence_inputs = {
        "MET-009 current ratio": (
            str(current) if current is not None else metric_unavailable_reason(inputs, "MET-009")
        ),
        "MET-010 quick ratio": (
            str(quick) if quick is not None else metric_unavailable_reason(inputs, "MET-010")
        ),
        "threshold:min_current_ratio": threshold_input(thresholds.min_current_ratio),
        "threshold:min_quick_ratio": threshold_input(thresholds.min_quick_ratio),
    }
    source, filing_or_field = metric_source(inputs, "MET-009", "MET-010")
    if thresholds.min_current_ratio is None and thresholds.min_quick_ratio is None:
        return build_finding(
            rule_id="RULE-001",
            name=rule_name("RULE-001"),
            inputs=inputs,
            triggered=False,
            reason=(
                "Liquidity thresholds are not set (not_configured, "
                "not set in config), so this rule "
                "was not evaluated and no risk judgement was made. Current ratio "
                f"{current if current is not None else 'unavailable'}; quick ratio "
                f"{quick if quick is not None else 'unavailable'}."
            ),
            result="neutral observation: threshold not set",
            affected_periods=[inputs.period_end],
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-001"],
            source=source,
            filing_or_field=filing_or_field,
        )
    fired: list[str] = []
    missing: list[str] = []
    passed: list[str] = []
    not_evaluated: list[str] = []
    if thresholds.min_current_ratio is None:
        not_evaluated.append(
            "current ratio leg (threshold min_current_ratio is not set (not_configured), "
            "so no judgement was made on that leg)"
        )
    if thresholds.min_current_ratio is not None:
        if current is None:
            missing.append(metric_unavailable_reason(inputs, "MET-009"))
        elif current < thresholds.min_current_ratio:
            fired.append(f"current ratio {current} is below {thresholds.min_current_ratio}")
        else:
            passed.append(f"current ratio {current} is not below {thresholds.min_current_ratio}")
    if thresholds.min_quick_ratio is None:
        not_evaluated.append(
            "quick ratio leg (threshold min_quick_ratio is not set, "
            "so no judgement was made on that leg)"
        )
    if thresholds.min_quick_ratio is not None:
        if quick is None:
            missing.append(metric_unavailable_reason(inputs, "MET-010"))
        elif quick < thresholds.min_quick_ratio:
            fired.append(f"quick ratio {quick} is below {thresholds.min_quick_ratio}")
        else:
            passed.append(f"quick ratio {quick} is not below {thresholds.min_quick_ratio}")
    if fired:
        reason = "; ".join(fired) + "."
        if missing:
            reason += " Not judged: " + "; ".join(missing) + "."
        if not_evaluated:
            reason += " Not evaluated: " + "; ".join(not_evaluated) + "."
        return build_finding(
            rule_id="RULE-001",
            name=rule_name("RULE-001"),
            inputs=inputs,
            triggered=True,
            reason=reason,
            result="risk finding: rule fired",
            affected_periods=[inputs.period_end],
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-001"],
            source=source,
            filing_or_field=filing_or_field,
        )
    if missing:
        return build_finding(
            rule_id="RULE-001",
            name=rule_name("RULE-001"),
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
            formula=RULE_TEST_TEXT["RULE-001"],
            source=source,
            filing_or_field=filing_or_field,
        )
    if not_evaluated:
        return build_finding(
            rule_id="RULE-001",
            name=rule_name("RULE-001"),
            inputs=inputs,
            triggered=False,
            reason=("; ".join(passed) + ". Not evaluated: " + "; ".join(not_evaluated) + "."),
            result="neutral observation: threshold not set",
            affected_periods=[inputs.period_end],
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-001"],
            source=source,
            filing_or_field=filing_or_field,
        )
    return build_finding(
        rule_id="RULE-001",
        name=rule_name("RULE-001"),
        inputs=inputs,
        triggered=False,
        reason="; ".join(passed) + ".",
        result="neutral observation: rule did not fire",
        affected_periods=[inputs.period_end],
        evidence_inputs=evidence_inputs,
        formula=RULE_TEST_TEXT["RULE-001"],
        source=source,
        filing_or_field=filing_or_field,
    )
