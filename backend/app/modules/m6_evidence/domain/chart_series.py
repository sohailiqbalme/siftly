# m6_evidence — chart-ready data series built from metric results (FR-10).

from collections.abc import Sequence

from app.contracts.metrics import MetricResult
from app.contracts.report import ChartSeries


def build_chart_series(results: Sequence[MetricResult]) -> list[ChartSeries]:
    """Build one chart-ready series per metric with at least one computed value.

    Periods ascend; a period where the metric is unavailable carries a null
    value. Metrics with no computed value in any period get no series —
    their rows still appear in the metrics table with their reasons.
    """
    by_metric: dict[str, list[MetricResult]] = {}
    for result in results:
        by_metric.setdefault(result.metric_id, []).append(result)
    series: list[ChartSeries] = []
    for metric_id in sorted(by_metric):
        rows = sorted(by_metric[metric_id], key=lambda row: row.period_end)
        if not any(row.status == "computed" and row.value is not None for row in rows):
            continue
        latest = rows[-1]
        series.append(
            ChartSeries(
                metric_id=metric_id,
                name=latest.name,
                unit=latest.unit,
                periods=[row.period_end for row in rows],
                values=[row.value if row.status == "computed" else None for row in rows],
                labels=[row.period_end.isoformat() for row in rows],
            )
        )
    return series
