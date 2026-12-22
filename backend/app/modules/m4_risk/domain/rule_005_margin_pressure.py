# m4_risk — RULE-005 margin pressure: margins falling for N periods in a row (FR-5).

from datetime import date
from decimal import Decimal

from app.contracts.risk import RiskFinding
from app.modules.m4_risk.domain.inputs import RuleInputs
from app.modules.m4_risk.domain.outcome import (
    build_finding,
    metric_source,
    threshold_input,
)
from app.modules.m4_risk.domain.registry import RULE_TEST_TEXT


def _computed_history(inputs: RuleInputs, metric_id: str) -> list[tuple[date, Decimal]]:
    """Return one metric's computed values, oldest first, with their periods."""
    history = inputs.metric_history.get(metric_id, ())
    values = [
        (result.period_end, result.value)
        for result in sorted(history, key=lambda r: r.period_end)
        if result.status == "computed" and result.value is not None
    ]
    return values


def _consecutive_declines(
    values: list[tuple[date, Decimal]],
) -> tuple[int, list[date]]:
    """Count falls in a row ending at the latest value, and the periods in the run."""
    if not values:
        return 0, []
    count = 0
    run_periods = [values[-1][0]]
    for index in range(len(values) - 1, 0, -1):
        if values[index][1] < values[index - 1][1]:
            count += 1
            run_periods.append(values[index - 1][0])
        else:
            break
    return count, sorted(run_periods)


def evaluate_margin_pressure(inputs: RuleInputs) -> RiskFinding:
    """Fire when gross or operating margin falls for the configured number of periods in a row.

    The period count is the config threshold: with it null
    (TODO(supervisor)) the rule returns a neutral observation and makes no
    risk judgement. A margin needs that many + 1 computed values to judge;
    fewer values mean insufficient data, never a guessed run.
    """
    thresholds = inputs.thresholds
    periods_needed = thresholds.consecutive_declining_periods
    gross = _computed_history(inputs, "MET-003")
    operating = _computed_history(inputs, "MET-004")
    # The reason text names counts (computed values held, values needed,
    # falls in a row), so the Evidence must carry those counts too — a
    # shown number needs its cited backing, not only the threshold and
    # the history it was counted from.
    evidence_inputs = {
        "MET-003 gross margin history": ", ".join(
            f"{period.isoformat()}={value}" for period, value in gross
        )
        or "no computed values",
        "MET-004 operating margin history": ", ".join(
            f"{period.isoformat()}={value}" for period, value in operating
        )
        or "no computed values",
        "MET-003 computed value count": str(len(gross)),
        "MET-004 computed value count": str(len(operating)),
        "MET-003 consecutive declines": str(_consecutive_declines(gross)[0]),
        "MET-004 consecutive declines": str(_consecutive_declines(operating)[0]),
        "threshold:consecutive_declining_periods": threshold_input(periods_needed),
    }
    if periods_needed is not None:
        evidence_inputs["computed values needed to judge"] = str(periods_needed + 1)
    source, filing_or_field = metric_source(inputs, "MET-003", "MET-004")
    if periods_needed is None:
        return build_finding(
            rule_id="RULE-005",
            name="Margin pressure",
            inputs=inputs,
            triggered=False,
            reason=(
                "Margin-pressure period count is not set (TODO(supervisor)), "
                "so this rule was not evaluated and no risk judgement was made."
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
    for metric_id, values, label in (
        ("MET-003", gross, "gross margin"),
        ("MET-004", operating, "operating margin"),
    ):
        if len(values) < periods_needed + 1:
            missing.append(
                f"{metric_id} has {len(values)} computed value(s), "
                f"needs {periods_needed + 1} to judge {periods_needed} falls in a row"
            )
            continue
        count, run_periods = _consecutive_declines(values)
        if count >= periods_needed:
            fired.append(f"{label} fell {count} period(s) in a row (needs {periods_needed})")
            if len(run_periods) > len(best_run):
                best_run = run_periods
        else:
            passed.append(f"{label} fell {count} period(s) in a row (needs {periods_needed})")
    if fired:
        return build_finding(
            rule_id="RULE-005",
            name="Margin pressure",
            inputs=inputs,
            triggered=True,
            reason="; ".join(fired) + ".",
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
            name="Margin pressure",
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
        name="Margin pressure",
        inputs=inputs,
        triggered=False,
        reason=reason,
        result="neutral observation: rule did not fire",
        affected_periods=[inputs.period_end],
        evidence_inputs=evidence_inputs,
        formula=RULE_TEST_TEXT["RULE-005"],
        source=source,
        filing_or_field=filing_or_field,
    )
