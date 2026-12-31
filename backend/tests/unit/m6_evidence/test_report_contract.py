"""Unit tests for the report contract (FR-10, M6-01): shape, section rules, JSON round-trip."""

import json

import pytest
from pydantic import ValidationError

from app.contracts.report import (
    ChartSeries,
    CompanyReport,
    DataQualitySection,
    FindingsSection,
    MetricsSection,
    PeerSection,
    ProvenanceGap,
)
from tests.unit.m6_evidence.example_inputs import (
    COMPANY_ID,
    CREATED_AT,
    REPORT_ID,
    make_chart_series,
    make_data_quality_report,
    make_finding,
    make_metric,
    make_peer_metric,
    make_report,
)

pytestmark = pytest.mark.unit


def test_full_report_roundtrips_through_json_and_is_frozen() -> None:
    """A full report serializes to JSON and deserializes identically, Decimal-exact."""
    report = make_report()
    dumped = json.dumps(report.model_dump(mode="python"), default=str)
    rebuilt = CompanyReport.model_validate_json(dumped)
    assert rebuilt == report
    assert rebuilt.metrics.results[1].value is not None
    assert str(rebuilt.metrics.results[1].value) == "0.120000"
    assert rebuilt.metrics.results[1].previous_value is not None
    assert str(rebuilt.metrics.results[1].previous_value) == "0.100000"
    assert rebuilt.peers.comparison is not None
    assert rebuilt.peers.comparison.comparisons[0].peer_median is not None
    assert str(rebuilt.peers.comparison.comparisons[0].peer_median) == "0.100000"
    with pytest.raises(ValidationError):
        report.company_id = "other-company"


def test_report_sections_appear_in_fixed_order() -> None:
    """Sections are metrics, findings, peers, data-quality — the spec's order."""
    report = make_report()
    assert list(CompanyReport.model_fields.keys()) == [
        "report_id",
        "company_id",
        "created_at",
        "metrics",
        "findings",
        "peers",
        "data_quality",
        "contract_version",
        "sections",
        "company_name",
        "sector",
        "market_code",
        "period_start",
        "period_end",
        "freshness_as_of",
        "freshness_note",
        "quality_note",
        "provenance",
    ]
    assert report.report_id == REPORT_ID
    assert report.company_id == COMPANY_ID
    assert report.created_at == CREATED_AT


def test_chart_series_rejects_mismatched_lengths() -> None:
    """Periods, values and labels in a series must line up one-to-one."""
    with pytest.raises(ValidationError, match="equal lengths"):
        make_chart_series(values=[])
    series = make_chart_series()
    assert series.labels == ["2023-09-30", "2024-09-30"]
    assert series.values[0] is not None and str(series.values[0]) == "0.100000"


def test_chart_series_rejects_float_values() -> None:
    """Money and ratios are Decimal, never float — even in a chart series."""
    with pytest.raises(ValidationError):
        ChartSeries(
            metric_id="MET-005",
            name="Test MET-005",
            unit="ratio",
            periods=[CREATED_AT.date()],
            values=[0.12],  # type: ignore[list-item]
            labels=["2024-09-30"],
        )


def test_available_section_needs_rows_and_unavailable_needs_a_reason() -> None:
    """An available section carries rows; an unavailable one explains why."""
    with pytest.raises(ValidationError, match="must carry metric results"):
        MetricsSection(status="available", results=[])
    with pytest.raises(ValidationError, match="must explain why"):
        MetricsSection(status="not_available")
    with pytest.raises(ValidationError, match="must carry no rows"):
        MetricsSection(
            status="not_available",
            reason="none yet",
            results=[make_metric("MET-005", None, status="insufficient_data", reason="no data")],
        )
    with pytest.raises(ValidationError, match="must carry findings"):
        FindingsSection(status="available", findings=[])
    with pytest.raises(ValidationError, match="must carry a comparison"):
        PeerSection(status="available", comparison=None)
    with pytest.raises(ValidationError, match="must carry a validation report"):
        DataQualitySection(status="available", report=None)
    section = MetricsSection(status="not_available", reason="no persisted metric run yet")
    assert section.results == [] and section.chart_series == []


def test_provenance_complete_must_agree_with_the_gap_list() -> None:
    """Completeness is False exactly when gaps are listed."""
    gap = ProvenanceGap(figure_id="metric:MET-005:2024-09-30", reason="evidence missing")
    with pytest.raises(ValidationError, match="provenance_complete"):
        DataQualitySection(
            status="available",
            report=make_data_quality_report(),
            provenance_gaps=[gap],
            provenance_complete=True,
        )
    with pytest.raises(ValidationError, match="provenance_complete"):
        DataQualitySection(
            status="available",
            report=make_data_quality_report(),
            provenance_gaps=[],
            provenance_complete=False,
        )
    report = make_report(gaps=[gap])
    assert report.data_quality.provenance_complete is False
    assert report.data_quality.provenance_gaps == [gap]


def test_every_figure_in_the_report_carries_its_evidence() -> None:
    """No figure in the report is copied without its Evidence record."""
    report = make_report()
    assert report.metrics.results
    assert all(result.evidence.result for result in report.metrics.results)
    assert all(finding.evidence.result for finding in report.findings.findings)
    assert report.peers.comparison is not None
    assert all(comparison.evidence.result for comparison in report.peers.comparison.comparisons)
    metric = make_metric("MET-005", None, status="insufficient_data", reason="no revenue")
    assert metric.evidence.result == "insufficient_data"
    finding = make_finding()
    assert finding.evidence.output_label == "rule_produced"
    peer_metric = make_peer_metric()
    assert peer_metric.evidence.output_label == "system_calculated"
