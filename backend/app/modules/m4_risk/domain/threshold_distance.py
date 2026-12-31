# m4_risk — distance of each figure to its configured limit (T10A, FR-5/FR-6).
""" "What would have to change?" as plain deterministic arithmetic.

For every threshold leg of a rule this computes how far the reported
figure sits from the limit configured in `config/risk_rules.yaml`:
the absolute gap, and the gap as a percent of the limit where that is
meaningful (never for a zero limit or a count of periods).

Thresholds are config-owned project-defined screening parameters
(D103). A leg whose threshold is null honestly reports
`limit_not_set` with no distance — a threshold is never invented here.
RULE-006–RULE-008 use no threshold at all and report
`no_limit_for_this_check`. The threshold-free legs of RULE-002 (net
income negative) and RULE-004 (free cash flow negative) have no set
limit either, so they get no distance entry; only the configured-limit
leg of each rule is listed.

This is arithmetic on a reported figure and a set limit only: no
advice, no score, no ranking, no prediction.
"""

from datetime import date
from decimal import Decimal

from app.contracts.risk import (
    ThresholdDirection,
    ThresholdDistance,
    ThresholdLimitKind,
    ThresholdValueKind,
)
from app.core.decimal_precision import ROUNDING_MODE
from app.modules.m4_risk.domain.inputs import RuleInputs, computed_value

# One threshold leg: (metric id, config key, limit kind, value kind,
# ThresholdSet attribute). RULE-005 is handled separately because its
# figure is a count of falls in a row, not a metric value.
_LEGS: dict[str, tuple[tuple[str, str, ThresholdLimitKind, ThresholdValueKind, str], ...]] = {
    "RULE-001": (
        ("MET-009", "min_current_ratio", "minimum", "multiple", "min_current_ratio"),
        ("MET-010", "min_quick_ratio", "minimum", "multiple", "min_quick_ratio"),
    ),
    "RULE-002": (("MET-005", "min_net_margin", "minimum", "percent", "min_net_margin"),),
    "RULE-003": (
        ("MET-011", "max_debt_to_equity", "maximum", "multiple", "max_debt_to_equity"),
        ("MET-013", "min_interest_coverage", "minimum", "multiple", "min_interest_coverage"),
    ),
    "RULE-004": (("MET-016", "min_fcf_margin", "minimum", "percent", "min_fcf_margin"),),
}

_NO_LIMIT_RULES = ("RULE-006", "RULE-007", "RULE-008")


def _distance(
    *,
    metric_id: str,
    threshold_key: str,
    limit_kind: ThresholdLimitKind,
    value_kind: ThresholdValueKind,
    value: Decimal | None,
    threshold: Decimal | None,
) -> ThresholdDistance:
    """Build one leg's distance, failing closed on unset limit or figure."""
    if threshold is None:
        return ThresholdDistance(
            metric_id=metric_id,
            threshold_key=threshold_key,
            limit_kind=limit_kind,
            value_kind=value_kind,
            status="limit_not_set",
            value=value,
        )
    if value is None:
        return ThresholdDistance(
            metric_id=metric_id,
            threshold_key=threshold_key,
            limit_kind=limit_kind,
            value_kind=value_kind,
            status="figure_not_available",
            threshold=threshold,
        )
    difference = abs(value - threshold)
    direction: ThresholdDirection = (
        "above_limit" if value > threshold else "below_limit" if value < threshold else "at_limit"
    )
    percent_of_limit = (
        None
        if threshold == 0 or value_kind == "periods"
        else (difference / abs(threshold) * Decimal(100)).quantize(
            Decimal("0.0001"), rounding=ROUNDING_MODE
        )
    )
    return ThresholdDistance(
        metric_id=metric_id,
        threshold_key=threshold_key,
        limit_kind=limit_kind,
        value_kind=value_kind,
        status="distance_available",
        value=value,
        threshold=threshold,
        difference=difference,
        percent_of_limit=percent_of_limit,
        direction=direction,
    )


def _is_consecutive(previous_end: date, current_end: date, period_type: str) -> bool:
    """One-period spacing (mirrors M3 trend windows; M4 cannot import M3 domain)."""
    low, high = (300, 430) if period_type == "annual" else (60, 120)
    return low <= (current_end - previous_end).days <= high


def consecutive_declines(inputs: RuleInputs, metric_id: str) -> tuple[int, int, list[date], bool]:
    """(falls in a row ending at the latest period, computed count, run, latest computed).

    Gap-aware (AUD-009): only immediately consecutive periods of the
    same type/duration count; a missing or uncomputed intervening
    period breaks the run instead of bridging it.
    """
    history = [
        result
        for result in sorted(inputs.metric_history.get(metric_id, ()), key=lambda r: r.period_end)
        if result.period_type in (None, inputs.period_type)
        and result.duration_kind in (None, inputs.duration_kind)
    ]
    computed = [r for r in history if r.status == "computed" and r.value is not None]
    if not history or history[-1].status != "computed" or history[-1].value is None:
        return 0, len(computed), [], False
    count = 0
    run = [history[-1].period_end]
    for index in range(len(history) - 1, 0, -1):
        current, previous = history[index], history[index - 1]
        if previous.status != "computed" or previous.value is None or current.value is None:
            break
        if not _is_consecutive(previous.period_end, current.period_end, inputs.period_type):
            break
        if current.value < previous.value:
            count += 1
            run.append(previous.period_end)
        else:
            break
    return count, len(computed), sorted(run), True


def _consecutive_declines(inputs: RuleInputs, metric_id: str) -> tuple[int, int]:
    count, computed_count, _run, _latest = consecutive_declines(inputs, metric_id)
    return count, computed_count


def _margin_pressure_distances(inputs: RuleInputs) -> list[ThresholdDistance]:
    """RULE-005 legs: falls in a row for gross/operating margin vs the count limit."""
    periods_needed = inputs.thresholds.consecutive_declining_periods
    distances: list[ThresholdDistance] = []
    for metric_id in ("MET-003", "MET-004"):
        declines, computed_count = _consecutive_declines(inputs, metric_id)
        if periods_needed is None:
            distances.append(
                ThresholdDistance(
                    metric_id=metric_id,
                    threshold_key="consecutive_declining_periods",
                    limit_kind="periods_in_a_row",
                    value_kind="periods",
                    status="limit_not_set",
                    value=Decimal(declines),
                )
            )
        elif computed_count < periods_needed + 1:
            # The rule itself cannot judge with this little history, so a
            # distance from an incomplete count would mislead.
            distances.append(
                ThresholdDistance(
                    metric_id=metric_id,
                    threshold_key="consecutive_declining_periods",
                    limit_kind="periods_in_a_row",
                    value_kind="periods",
                    status="not_enough_periods",
                    threshold=Decimal(periods_needed),
                )
            )
        else:
            distances.append(
                _distance(
                    metric_id=metric_id,
                    threshold_key="consecutive_declining_periods",
                    limit_kind="periods_in_a_row",
                    value_kind="periods",
                    value=Decimal(declines),
                    threshold=Decimal(periods_needed),
                )
            )
    return distances


def threshold_distances_for(rule_id: str, inputs: RuleInputs) -> list[ThresholdDistance]:
    """Return the distance entry for every threshold leg of one rule."""
    if rule_id in _NO_LIMIT_RULES:
        return [ThresholdDistance(status="no_limit_for_this_check")]
    if rule_id == "RULE-005":
        return _margin_pressure_distances(inputs)
    legs = _LEGS.get(rule_id)
    if legs is None:
        return []
    return [
        _distance(
            metric_id=metric_id,
            threshold_key=threshold_key,
            limit_kind=limit_kind,
            value_kind=value_kind,
            value=computed_value(inputs, metric_id),
            threshold=getattr(inputs.thresholds, attribute),
        )
        for metric_id, threshold_key, limit_kind, value_kind, attribute in legs
    ]


def distance_evidence_inputs(distances: list[ThresholdDistance]) -> dict[str, str]:
    """Evidence-input lines backing every distance number a reader can see."""
    lines: dict[str, str] = {}
    for distance in distances:
        key = f"distance:{distance.threshold_key or 'none'}"
        if distance.metric_id is not None and distance.threshold_key == (
            "consecutive_declining_periods"
        ):
            key = f"distance:{distance.metric_id}:{distance.threshold_key}"
        if distance.status == "distance_available":
            percent = (
                f", {distance.percent_of_limit}% of the limit"
                if distance.percent_of_limit is not None
                else ""
            )
            lines[key] = (
                f"{distance.metric_id} value {distance.value}, set limit "
                f"{distance.threshold}, difference {distance.difference} "
                f"({distance.direction}{percent})"
            )
        elif distance.status == "limit_not_set":
            lines[key] = "limit not set in config; no distance shown"
        elif distance.status == "figure_not_available":
            lines[key] = f"figure not available; set limit {distance.threshold}; no distance shown"
        elif distance.status == "not_enough_periods":
            lines[key] = (
                f"not enough periods to count falls in a row; set limit "
                f"{distance.threshold}; no distance shown"
            )
        else:
            lines[key] = "this check does not use a set limit; no distance shown"
    return lines
