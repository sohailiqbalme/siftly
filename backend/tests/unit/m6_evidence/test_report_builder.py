"""Unit tests for the M6 pure-assembly report builder (FR-10, M6-02, M6-07)."""

from datetime import UTC, datetime
from decimal import Decimal

import pytest

from app.contracts.report import CompanyReport
from app.modules.m6_evidence.domain.report_builder import build_report
from tests.unit.m6_evidence.example_inputs import (
    COMPANY_ID,
    CREATED_AT,
    PERIOD_2023,
    PERIOD_2024,
    REPORT_ID,
    make_comparison,
    make_data_quality_report,
    make_finding,
    make_metric,
)

pytestmark = pytest.mark.unit


def _build(**overrides: object) -> CompanyReport:
    """Build a report with all sections available unless overridden."""
    inputs: dict[str, object] = {
        "report_id": REPORT_ID,
        "company_id": COMPANY_ID,
        "created_at": CREATED_AT,
        "metrics": [make_metric("MET-005", Decimal("0.120000"), period_end=PERIOD_2024)],
        "findings": [make_finding()],
        "comparison": make_comparison(),
        "data_quality": make_data_quality_report(),
    }
    inputs.update(overrides)
    return build_report(**inputs)  # type: ignore[arg-type]


def test_builder_assembles_all_four_sections_in_order() -> None:
    """A complete build carries metrics, findings, peers and data-quality, in order."""
    report = _build()
    assert report.report_id == REPORT_ID
    assert report.company_id == COMPANY_ID
    assert report.created_at == CREATED_AT
    assert report.metrics.status == "available"
    assert report.findings.status == "available"
    assert report.peers.status == "available"
    assert report.data_quality.status == "available"
    assert report.data_quality.provenance_complete is True
    assert report.data_quality.provenance_gaps == []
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


def test_builder_sorts_metric_rows_and_carries_trends() -> None:
    """Metric rows are ordered by metric id then period end, trends carried."""
    report = _build(
        metrics=[
            make_metric("MET-005", Decimal("0.120000"), period_end=PERIOD_2024, with_trend=True),
            make_metric("MET-005", Decimal("0.100000"), period_end=PERIOD_2023),
            make_metric("MET-001", Decimal("1000.0000"), period_end=PERIOD_2024),
        ]
    )
    rows = report.metrics.results
    assert [(row.metric_id, row.period_end) for row in rows] == [
        ("MET-001", PERIOD_2024),
        ("MET-005", PERIOD_2023),
        ("MET-005", PERIOD_2024),
    ]
    latest = rows[2]
    assert latest.previous_value == Decimal("0.100000")
    assert latest.change == Decimal("0.020000")
    assert latest.direction == "up"
    assert [series.metric_id for series in report.metrics.chart_series] == ["MET-001", "MET-005"]


def test_builder_calculates_nothing() -> None:
    """The builder only assembles: its inputs appear unchanged in the report."""
    metric = make_metric("MET-005", Decimal("0.120000"))
    finding = make_finding()
    comparison = make_comparison()
    report = _build(metrics=[metric], findings=[finding], comparison=comparison)
    # Values unchanged; evidence gains only its link resolution.
    assert report.metrics.results[0].value == metric.value
    assert report.metrics.results[0].evidence.link_status == "unresolved"
    assert report.findings.findings[0].rule_id == finding.rule_id
    assert report.peers.comparison == comparison


def test_builder_marks_a_missing_section_not_available_with_a_reason() -> None:
    """Each missing section is present as not available, naming what is missing."""
    report = _build(metrics=None)
    assert report.metrics.status == "not_available"
    assert report.metrics.reason == "no persisted metric run for this company yet"
    assert report.metrics.results == []
    assert report.metrics.chart_series == []
    assert report.findings.status == "available"
    report = _build(findings=None)
    assert report.findings.reason == "no persisted risk run for this company yet"
    report = _build(comparison=None)
    assert report.peers.reason == "no persisted peer comparison for this company yet"
    report = _build(data_quality=None)
    assert report.data_quality.reason == "no persisted validation report for this company yet"


def test_builder_with_no_runs_at_all_still_builds_a_report() -> None:
    """Validated data with no runs yet builds a report of not-available sections."""
    report = _build(metrics=None, findings=None, comparison=None, data_quality=None)
    assert report.metrics.status == "not_available"
    assert report.findings.status == "not_available"
    assert report.peers.status == "not_available"
    assert report.data_quality.status == "not_available"
    assert report.data_quality.provenance_complete is True


def test_builder_lists_provenance_gaps_in_the_data_quality_section() -> None:
    """A figure with incomplete provenance is listed as a gap, never filled in."""
    wrong = make_metric("MET-005", Decimal("0.120000"))
    wrong = wrong.model_copy(
        update={"evidence": wrong.evidence.model_copy(update={"result": "0.990000"})}
    )
    report = _build(metrics=[wrong])
    assert report.data_quality.provenance_complete is False
    assert [gap.figure_id for gap in report.data_quality.provenance_gaps] == [
        "metric:MET-005:2024-09-30"
    ]
    assert len(report.metrics.results) == 1
    assert report.metrics.results[0].value == wrong.value
    # Evidence is enriched with its link resolution (unresolved here).
    assert report.metrics.results[0].evidence.link_status == "unresolved"
    assert report.metrics.results[0].evidence.result == "0.990000"


def test_builder_sorts_findings_by_rule_id() -> None:
    """Findings appear ordered by rule id."""
    report = _build(findings=[make_finding("RULE-002"), make_finding("RULE-001")])
    assert [finding.rule_id for finding in report.findings.findings] == ["RULE-001", "RULE-002"]


def test_builder_uses_the_given_report_id_and_timestamp() -> None:
    """The report id and creation time come from the caller, never invented."""
    created = datetime(2026, 12, 9, 14, 0, 0, tzinfo=UTC)
    report = _build(report_id="report-custom", created_at=created)
    assert report.report_id == "report-custom"
    assert report.created_at == created


def test_builder_marks_an_empty_run_not_available_with_a_reason() -> None:
    """A run that produced no rows is not_available, never available-but-empty."""
    report = _build(metrics=[])
    assert report.metrics.status == "not_available"
    assert report.metrics.reason == "metric run produced no results for this company"
    assert report.metrics.results == []
    assert report.metrics.chart_series == []
    report = _build(findings=[])
    assert report.findings.status == "not_available"
    assert report.findings.reason == "risk run produced no findings for this company"
    assert report.findings.findings == []
