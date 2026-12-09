# m6_evidence — shared synthetic TEST inputs for report unit tests (FR-9, FR-10).
"""One made-up company with metric results, findings, a peer comparison and
a validation report, labelled "TEST": illustrative numbers, not real
companies. Every value is a plain number chosen to make the report,
provenance check and chart series hand-checkable."""

from datetime import UTC, date, datetime
from decimal import Decimal

from app.contracts.canonical import DataQualityReport, QualityFlag
from app.contracts.evidence import Evidence
from app.contracts.metrics import MetricResult
from app.contracts.peers import PeerComparison, PeerMetricComparison, PeerValue
from app.contracts.report import (
    ChartSeries,
    CompanyReport,
    DataQualitySection,
    FindingsSection,
    MetricsSection,
    PeerSection,
    ProvenanceGap,
)
from app.contracts.risk import RiskFinding

COMPANY_ID = "comp-test"
REPORT_ID = "report-test-1"
PERIOD_2023 = date(2023, 9, 30)
PERIOD_2024 = date(2024, 9, 30)
CREATED_AT = datetime(2024, 10, 15, 12, 0, 0, tzinfo=UTC)


def make_evidence(
    *,
    result: str,
    output_label: str = "system_calculated",
    source: str = "SEC_EDGAR",
    filing_or_field: str = "accn-2024",
    formula: str = "test formula",
    version: str = "1.0.0",
    inputs: dict[str, str] | None = None,
) -> Evidence:
    """Build one Evidence record for a synthetic TEST figure."""
    return Evidence(
        source=source,
        filing_or_field=filing_or_field,
        formula=formula,
        inputs=dict(inputs) if inputs is not None else {},
        timestamp=datetime(2024, 10, 15, tzinfo=UTC),
        version=version,
        result=result,
        output_label=output_label,  # type: ignore[arg-type]
    )


def make_metric(
    metric_id: str,
    value: Decimal | None,
    *,
    company_id: str = COMPANY_ID,
    period_end: date = PERIOD_2024,
    status: str = "computed",
    reason: str = "",
    unit: str = "ratio",
    with_trend: bool = False,
) -> MetricResult:
    """Build one synthetic TEST MetricResult (computed, or unavailable)."""
    previous = Decimal("0.100000") if with_trend and value is not None else None
    return MetricResult(
        metric_id=metric_id,
        name=f"Test {metric_id}",
        company_id=company_id,
        period_end=period_end,
        status=status,  # type: ignore[arg-type]
        value=value,
        unit=unit,
        reason=reason,
        version="1.0.0",
        evidence=make_evidence(result=str(value) if value is not None else status),
        previous_value=previous,
        change=(value - previous) if previous is not None and value is not None else None,
        direction=(
            "up"
            if previous is not None and value is not None and value > previous
            else "down"
            if previous is not None and value is not None and value < previous
            else "flat"
            if previous is not None and value is not None
            else None
        ),
    )


def make_finding(
    rule_id: str = "RULE-001",
    *,
    triggered: bool = False,
    result: str = "test rule result",
) -> RiskFinding:
    """Build one synthetic TEST RiskFinding."""
    return RiskFinding(
        finding_id=f"finding-{rule_id}",
        rule_id=rule_id,
        name=f"Test {rule_id}",
        company_id=COMPANY_ID,
        period_end=PERIOD_2024,
        label="risk_finding" if triggered else "neutral_observation",
        triggered=triggered,
        threshold_version="1.0.0",
        affected_periods=[PERIOD_2024] if triggered else [],
        reason=f"Test reason for {rule_id}",
        evidence=make_evidence(result=result, output_label="rule_produced"),
    )


def make_peer_metric(
    metric_id: str = "MET-005",
    *,
    peer_median: Decimal | None = Decimal("0.100000"),
    status: str = "comparable",
) -> PeerMetricComparison:
    """Build one synthetic TEST PeerMetricComparison."""
    return PeerMetricComparison(
        metric_id=metric_id,
        name=f"Test {metric_id}",
        target_company_id=COMPANY_ID,
        target_position="above_median" if peer_median is not None else "not_comparable",
        peer_median=peer_median,
        peer_min=Decimal("0.060000") if peer_median is not None else None,
        peer_max=Decimal("0.200000") if peer_median is not None else None,
        status=status,  # type: ignore[arg-type]
        reason="" if status == "comparable" else f"Test reason for {metric_id}",
        fiscal_year_mismatch_flagged=False,
        peer_values=[
            PeerValue(
                company_id="comp-peer-1",
                ticker="TEST1",
                period_end=PERIOD_2024,
                price_date=date(2024, 9, 27),
                value=Decimal("0.060000"),
                status="comparable",
            ),
            PeerValue(
                company_id="comp-peer-2",
                ticker="TEST2",
                period_end=PERIOD_2024,
                price_date=date(2024, 9, 27),
                value=Decimal("0.100000"),
                status="comparable",
            ),
            PeerValue(
                company_id="comp-peer-3",
                ticker="TEST3",
                period_end=PERIOD_2024,
                price_date=date(2024, 9, 27),
                value=Decimal("0.200000"),
                status="comparable",
            ),
        ],
        evidence=make_evidence(
            result=str(peer_median) if peer_median is not None else status,
            formula="median and range of peer values (FR-8)",
        ),
    )


def make_comparison() -> PeerComparison:
    """Build one synthetic TEST PeerComparison with one metric comparison."""
    return PeerComparison(
        comparison_id="comparison-test-1",
        target_company_id=COMPANY_ID,
        peer_company_ids=["comp-peer-1", "comp-peer-2", "comp-peer-3"],
        comparisons=[make_peer_metric()],
        created_at=CREATED_AT,
    )


def make_data_quality_report(*, passed: bool = True) -> DataQualityReport:
    """Build one synthetic TEST DataQualityReport."""
    return DataQualityReport(
        company_id=COMPANY_ID,
        passed=passed,
        flags=[
            QualityFlag(
                code="TEST-FLAG",
                severity="warning",
                field="revenue",
                reason="synthetic test flag",
            )
        ]
        if not passed
        else [],
        missing_inputs=[] if passed else ["revenue"],
        stale_inputs=[],
    )


def make_chart_series(
    metric_id: str = "MET-005",
    *,
    periods: list[date] | None = None,
    values: list[Decimal | None] | None = None,
) -> ChartSeries:
    """Build one synthetic TEST ChartSeries."""
    chosen_periods = periods if periods is not None else [PERIOD_2023, PERIOD_2024]
    chosen_values: list[Decimal | None] = (
        values if values is not None else [Decimal("0.100000"), Decimal("0.120000")]
    )
    return ChartSeries(
        metric_id=metric_id,
        name=f"Test {metric_id}",
        unit="ratio",
        periods=chosen_periods,
        values=chosen_values,
        labels=[period.isoformat() for period in chosen_periods],
    )


def make_report(
    *,
    report_id: str = REPORT_ID,
    metrics: list[MetricResult] | None = None,
    findings: list[RiskFinding] | None = None,
    comparison: PeerComparison | None = None,
    data_quality: DataQualityReport | None = None,
    gaps: list[ProvenanceGap] | None = None,
) -> CompanyReport:
    """Build one synthetic TEST CompanyReport with all sections available."""
    chosen_metrics = (
        metrics
        if metrics is not None
        else [
            make_metric("MET-005", Decimal("0.100000"), period_end=PERIOD_2023),
            make_metric("MET-005", Decimal("0.120000"), period_end=PERIOD_2024, with_trend=True),
        ]
    )
    return CompanyReport(
        report_id=report_id,
        company_id=COMPANY_ID,
        created_at=CREATED_AT,
        metrics=MetricsSection(
            status="available",
            results=chosen_metrics,
            chart_series=[make_chart_series()],
        ),
        findings=FindingsSection(
            status="available",
            findings=findings if findings is not None else [make_finding()],
        ),
        peers=PeerSection(
            status="available",
            comparison=comparison if comparison is not None else make_comparison(),
        ),
        data_quality=DataQualitySection(
            status="available",
            report=data_quality if data_quality is not None else make_data_quality_report(),
            provenance_gaps=list(gaps) if gaps is not None else [],
            provenance_complete=not gaps,
        ),
    )
