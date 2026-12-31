# m6_evidence — historical comparison of two saved snapshots (Phase 06).
"""Exact frozen-value comparison; nothing is recalculated or restated."""

from decimal import Decimal, InvalidOperation

from app.contracts.report import (
    CompanyReport,
    HistoricalReportComparison,
    ReportFigureChange,
)
from app.modules.m6_evidence.domain.figure_ids import metric_figure_id, peer_figure_id


def _figures(report: CompanyReport) -> dict[str, str | None]:
    figures: dict[str, str | None] = {}
    for row in report.metrics.results:
        figures[metric_figure_id(row.metric_id, row.period_end)] = (
            str(row.value) if row.value is not None else None
        )
    if report.peers.comparison is not None:
        for comparison in report.peers.comparison.comparisons:
            figures[peer_figure_id(comparison.metric_id)] = (
                str(comparison.peer_median) if comparison.peer_median is not None else None
            )
    return figures


def compare_reports(earlier: CompanyReport, later: CompanyReport) -> HistoricalReportComparison:
    """List changed/added/removed figures between two saved snapshots."""
    earlier_figures = _figures(earlier)
    later_figures = _figures(later)
    changes: list[ReportFigureChange] = []
    unchanged = 0
    for figure_id in sorted(set(earlier_figures) | set(later_figures)):
        before = earlier_figures.get(figure_id)
        after = later_figures.get(figure_id)
        if figure_id in earlier_figures and figure_id in later_figures and before == after:
            unchanged += 1
            continue
        change: str | None = None
        note = ""
        if figure_id not in earlier_figures:
            note = "figure only in the later snapshot"
        elif figure_id not in later_figures:
            note = "figure only in the earlier snapshot"
        elif before is None or after is None:
            note = "figure became available or unavailable between snapshots"
        else:
            try:
                change = str(Decimal(after) - Decimal(before))
            except InvalidOperation:
                note = "values are not plain decimals; shown without a computed change"
        changes.append(
            ReportFigureChange(
                figure_id=figure_id,
                earlier_value=before,
                later_value=after,
                change=change,
                note=note,
            )
        )
    return HistoricalReportComparison(
        company_id=later.company_id,
        earlier_report_id=earlier.report_id,
        later_report_id=later.report_id,
        changes=changes,
        unchanged_figure_count=unchanged,
    )
