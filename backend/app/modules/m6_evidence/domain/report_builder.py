# m6_evidence — pure assembly of the structured company analysis report (FR-10).

from collections.abc import Sequence
from datetime import datetime

from app.contracts.canonical import DataQualityReport
from app.contracts.metrics import MetricResult
from app.contracts.peers import PeerComparison
from app.contracts.report import (
    CompanyReport,
    DataQualitySection,
    FindingsSection,
    MetricsSection,
    PeerSection,
)
from app.contracts.risk import RiskFinding
from app.modules.m6_evidence.domain.chart_series import build_chart_series
from app.modules.m6_evidence.domain.provenance import collect_provenance_gaps

_NO_METRIC_RUN = "no persisted metric run for this company yet"
_NO_RISK_RUN = "no persisted risk run for this company yet"
_NO_PEER_RUN = "no persisted peer comparison for this company yet"
_NO_VALIDATION_REPORT = "no persisted validation report for this company yet"


def build_report(
    *,
    report_id: str,
    company_id: str,
    created_at: datetime,
    metrics: Sequence[MetricResult] | None,
    findings: Sequence[RiskFinding] | None,
    comparison: PeerComparison | None,
    data_quality: DataQualityReport | None,
) -> CompanyReport:
    """Assemble a report from the other modules' latest persisted outputs.

    Pure assembly only: no metric is calculated, no rule is run, no peer is
    compared here. A section whose module has no persisted run yet is
    present with status `not_available` and a reason naming what is
    missing — no section is silently dropped. Provenance gaps are listed
    in the data-quality section, never silently filled in.
    """
    metric_rows = sorted(metrics or [], key=lambda row: (row.metric_id, row.period_end))
    finding_rows = sorted(findings or [], key=lambda row: row.rule_id)
    gaps = collect_provenance_gaps(metric_rows, finding_rows, comparison)
    return CompanyReport(
        report_id=report_id,
        company_id=company_id,
        created_at=created_at,
        metrics=MetricsSection(
            status="available" if metrics is not None else "not_available",
            reason="" if metrics is not None else _NO_METRIC_RUN,
            results=list(metric_rows) if metrics is not None else [],
            chart_series=build_chart_series(metric_rows) if metrics is not None else [],
        ),
        findings=FindingsSection(
            status="available" if findings is not None else "not_available",
            reason="" if findings is not None else _NO_RISK_RUN,
            findings=list(finding_rows) if findings is not None else [],
        ),
        peers=PeerSection(
            status="available" if comparison is not None else "not_available",
            reason="" if comparison is not None else _NO_PEER_RUN,
            comparison=comparison,
        ),
        data_quality=DataQualitySection(
            status="available" if data_quality is not None else "not_available",
            reason="" if data_quality is not None else _NO_VALIDATION_REPORT,
            report=data_quality,
            provenance_gaps=gaps,
            provenance_complete=not gaps,
        ),
    )
