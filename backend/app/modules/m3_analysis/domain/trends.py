# m3_analysis — period-over-period trend for one metric (Step 5, D2).

from app.contracts.metrics import MetricResult


def attach_trend(current: MetricResult, previous: MetricResult | None) -> MetricResult:
    """Fill previous_value / change / direction from the previous period's result.

    A trend exists only when both periods computed the same metric; otherwise the
    result is returned unchanged (first period, or either period unavailable).
    """
    if previous is None:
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
