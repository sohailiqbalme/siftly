# m6_evidence — evidence view: find one figure's Evidence in a report (FR-10).

from app.contracts.evidence import Evidence
from app.contracts.report import CompanyReport
from app.modules.m6_evidence.domain.figure_ids import (
    finding_figure_id,
    metric_figure_id,
    peer_figure_id,
)


def find_figure_evidence(report: CompanyReport, figure_id: str) -> Evidence | None:
    """Return the full Evidence record for one figure id, or None when absent."""
    for result in report.metrics.results:
        if metric_figure_id(result.metric_id, result.period_end) == figure_id:
            return result.evidence
    for finding in report.findings.findings:
        if finding_figure_id(finding.rule_id) == figure_id:
            return finding.evidence
    if report.peers.comparison is not None:
        for metric in report.peers.comparison.comparisons:
            if peer_figure_id(metric.metric_id) == figure_id:
                return metric.evidence
    return None
