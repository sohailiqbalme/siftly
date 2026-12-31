# m6_evidence — chart-ready data series built from metric results (FR-10).
"""One series per full period identity, never a mix.

Annual, quarterly and cumulative/TTM-like results of the same metric
are separate series (Phase 05/06: no silent period mixing), as are
different units or formula versions. Periods ascend; a period where
the metric is unavailable carries a null value. Metrics with no
computed value in any period get no series — their rows still appear
in the metrics table with their reasons.
"""

from collections.abc import Sequence
from datetime import date

from app.contracts.metrics import MetricResult
from app.contracts.report import ChartSeries


def build_chart_series(results: Sequence[MetricResult]) -> list[ChartSeries]:
    """Build chart series grouped by (metric, period identity, unit, version)."""
    groups: dict[tuple[str, str | None, str | None, str, str], list[MetricResult]] = {}
    for result in results:
        key = (
            result.metric_id,
            result.period_type,
            result.duration_kind,
            result.unit,
            result.version,
        )
        groups.setdefault(key, []).append(result)
    series: list[ChartSeries] = []
    for (metric_id, period_type, duration_kind, unit, version), rows in sorted(
        groups.items(), key=lambda item: (item[0][0], item[0][1] or "", item[0][2] or "")
    ):
        by_period: dict[date, MetricResult] = {}
        for row in sorted(rows, key=lambda r: r.period_end):
            by_period[row.period_end] = row
        ordered = [by_period[period] for period in sorted(by_period)]
        if not any(row.status == "computed" and row.value is not None for row in ordered):
            continue
        latest = ordered[-1]
        series.append(
            ChartSeries(
                metric_id=metric_id,
                name=latest.name,
                unit=unit,
                period_type=period_type,
                duration_kind=duration_kind,
                formula_version=version,
                periods=[row.period_end for row in ordered],
                values=[row.value if row.status == "computed" else None for row in ordered],
                labels=[row.period_end.isoformat() for row in ordered],
            )
        )
    return series
