# m6_evidence — pure assembly of the structured company analysis report (FR-10).

from collections.abc import Sequence
from datetime import date, datetime

from app.contracts.canonical import Company, DataQualityReport, FinancialStatement
from app.contracts.evidence import Evidence
from app.contracts.filing_events import FilingEventCheck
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
from app.core.evidence_links import resolve_source_link
from app.modules.m6_evidence.domain.chart_series import build_chart_series
from app.modules.m6_evidence.domain.provenance import collect_provenance_gaps
from app.modules.m6_evidence.domain.provenance_freeze import freeze_provenance
from app.modules.m6_evidence.domain.report_sections import build_sections

_NO_METRIC_RUN = "no persisted metric run for this company yet"
_NO_METRIC_RESULTS = "metric run produced no results for this company"
_NO_RISK_RUN = "no persisted risk run for this company yet"
_NO_FINDINGS = "risk run produced no findings for this company"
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
    company: Company | None = None,
    statements: Sequence[FinancialStatement] = (),
    period_start: date | None = None,
    period_end: date | None = None,
    filing_event_check: FilingEventCheck | None = None,
) -> CompanyReport:
    """Assemble a report from the other modules' latest persisted outputs.

    Pure assembly only: no metric is calculated, no rule is run, no peer is
    compared here. A section whose module has no persisted run yet is
    present with status `not_available` and a reason naming what is
    missing — no section is silently dropped. Provenance gaps are listed
    in the data-quality section, never silently filled in.
    """

    def _in_range(period: date) -> bool:
        return (period_start is None or period >= period_start) and (
            period_end is None or period <= period_end
        )

    metric_rows = sorted(
        (row for row in (metrics or []) if _in_range(row.period_end)),
        key=lambda row: (row.metric_id, row.period_end),
    )
    finding_rows = sorted(
        (row for row in (findings or []) if _in_range(row.period_end)),
        key=lambda row: row.rule_id,
    )
    statement_rows = [s for s in statements if _in_range(s.period_end)]
    # A peer comparison outside the custom range is not silently mixed
    # in: it reads not_available for this report.
    peer_periods = [
        pv.period_end
        for c in (comparison.comparisons if comparison else [])
        for pv in c.peer_values
        if pv.period_end is not None
    ]
    comparison_in_range = comparison is not None and (
        (period_start is None and period_end is None)
        or any(_in_range(period) for period in peer_periods)
    )
    effective_comparison = comparison if comparison_in_range else None
    # Bind each figure's evidence to its verified source link (or the
    # plain reason none is shown) from the stored filing reference.
    issuer_id = company.external_ids.get("sec_cik", "") if company else ""
    link_by_reference: dict[str, tuple[str, str, str]] = {}
    for statement in statements:
        link_by_reference[statement.filing_reference] = resolve_source_link(
            provider=statement.provider,
            filing_reference=statement.filing_reference,
            issuer_id=issuer_id,
        )

    def _with_link(evidence: Evidence) -> Evidence:
        link = link_by_reference.get(evidence.filing_or_field)
        if link is None:
            link = resolve_source_link(
                provider=evidence.source,
                filing_reference=evidence.filing_or_field,
                issuer_id=issuer_id,
            )
        return evidence.model_copy(
            update={"source_url": link[0], "link_status": link[1], "link_reason": link[2]}
        )

    metric_rows = [
        row.model_copy(update={"evidence": _with_link(row.evidence)}) for row in metric_rows
    ]
    finding_rows = [
        row.model_copy(update={"evidence": _with_link(row.evidence)}) for row in finding_rows
    ]
    gaps = collect_provenance_gaps(metric_rows, finding_rows, effective_comparison)
    # A section is available only when its run exists AND produced rows: an
    # empty run is not_available with a reason, never "available" with
    # nothing in it (the section contracts reject available-but-empty).
    metrics_available = metrics is not None and len(metric_rows) > 0
    findings_available = findings is not None and len(finding_rows) > 0
    freshness = max(
        [row.period_end for row in metric_rows] + [s.period_end for s in statement_rows],
        default=None,
    )
    latest_filed = max((s.filed_at for s in statement_rows), default=None)
    return CompanyReport(
        report_id=report_id,
        company_id=company_id,
        created_at=created_at,
        metrics=MetricsSection(
            status="available" if metrics_available else "not_available",
            reason=(
                ""
                if metrics_available
                else _NO_METRIC_RUN
                if metrics is None
                else _NO_METRIC_RESULTS
            ),
            results=list(metric_rows) if metrics_available else [],
            chart_series=build_chart_series(metric_rows) if metrics_available else [],
        ),
        findings=FindingsSection(
            status="available" if findings_available else "not_available",
            reason=(
                "" if findings_available else _NO_RISK_RUN if findings is None else _NO_FINDINGS
            ),
            findings=list(finding_rows) if findings_available else [],
        ),
        peers=PeerSection(
            status="available" if effective_comparison is not None else "not_available",
            reason=(
                ""
                if effective_comparison is not None
                else "persisted peer comparison is outside the selected period range"
                if comparison is not None
                else _NO_PEER_RUN
            ),
            comparison=effective_comparison,
        ),
        data_quality=DataQualitySection(
            status="available" if data_quality is not None else "not_available",
            reason="" if data_quality is not None else _NO_VALIDATION_REPORT,
            report=data_quality,
            provenance_gaps=gaps,
            provenance_complete=not gaps,
        ),
        sections=build_sections(
            company=company,
            metrics=metric_rows,
            findings=finding_rows,
            comparison=effective_comparison,
            data_quality=data_quality,
            statements=statement_rows,
            filing_event_check=filing_event_check,
        ),
        company_name=company.name if company else "",
        sector=company.sector if company else "",
        market_code=company.market_code if company else "",
        period_start=period_start,
        period_end=period_end,
        freshness_as_of=freshness,
        freshness_note=(
            f"latest period {freshness.isoformat()}"
            + (
                f", latest statement filed {latest_filed.date().isoformat()}"
                if latest_filed is not None
                else ", filing date not stored"
            )
            if freshness is not None
            else "no dated figure is stored yet"
        ),
        # RM-08: freeze ALL statement periods (incl. prior2 outside a
        # custom display range), filed dates and the statement list, so
        # export never joins live rows (AUD-023).
        provenance=freeze_provenance(
            company_id=company_id,
            company=company,
            statements=statements,
            metrics=metric_rows,
            findings=finding_rows,
        ),
        quality_note=(
            f"validation {'passed' if data_quality.passed else 'did not pass'}, "
            f"{len(data_quality.flags)} flag(s), "
            f"missing {len(data_quality.missing_inputs)}, "
            f"stale {len(data_quality.stale_inputs)}, "
            f"provenance gaps {len(gaps)}"
            if data_quality is not None
            else "no persisted validation report for this company yet"
        ),
    )
