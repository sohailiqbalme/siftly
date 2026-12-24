# m3_analysis — period-over-period trend for one metric (Step 5, D2).
"""Trend discipline (RM-06, AUD-009): a trend attaches only across
immediately consecutive periods of the same period type and duration
kind. A missing intervening period breaks the trend — the change across
a two-year gap is never presented as a one-period change. Annual
(300-430 days, covering 52/53-week fiscal years), quarterly (60-120
days) and cumulative durations are distinct and never trend together.
"""

from datetime import date

from app.contracts.metrics import MetricResult

# Consecutive period-end spacing by period type. Fiscal calendars vary
# (52/53-week years, non-calendar year ends), so the windows are wide
# enough for real filings and narrow enough to catch a missing period.
_CONSECUTIVE_DAYS: dict[str, tuple[int, int]] = {
    "annual": (300, 430),
    "quarterly": (60, 120),
}


def is_consecutive(previous_end: date, current_end: date, period_type: str) -> bool:
    """True when two period ends are one period apart for `period_type`."""
    window = _CONSECUTIVE_DAYS.get(period_type)
    if window is None:
        return False
    low, high = window
    return low <= (current_end - previous_end).days <= high


def attach_trend(current: MetricResult, previous: MetricResult | None) -> MetricResult:
    """Fill previous_value / change / direction from the previous period's result.

    A trend exists only when both periods computed the same metric in
    consecutive periods of the same type/duration; otherwise the result
    is returned unchanged (first period, gap, or either unavailable).
    """
    if previous is None:
        return current
    if (
        current.company_id != previous.company_id
        or current.metric_id != previous.metric_id
        or current.period_type is None
        or current.period_type != previous.period_type
        or current.duration_kind is None
        or current.duration_kind != previous.duration_kind
        or previous.period_end >= current.period_end
        or not is_consecutive(previous.period_end, current.period_end, current.period_type)
    ):
        return current
    if current.status != "computed" or previous.status != "computed":
        return current
    if current.value is None or previous.value is None:
        return current
    change = current.value - previous.value
    direction = "up" if change > 0 else "down" if change < 0 else "flat"
    return current.model_copy(
        update={"previous_value": previous.value, "change": change, "direction": direction}
    )
