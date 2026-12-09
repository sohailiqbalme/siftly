"""Review Round 2 (D1) — m-T10 report-section validators and m-T23 contract
validator branches. Pure contract tests: no DB, no network.
"""

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.contracts.canonical import PriceBar
from app.contracts.evidence import Evidence
from app.contracts.metrics import MetricResult
from app.contracts.report import (
    DataQualitySection,
    FindingsSection,
    MetricsSection,
    PeerSection,
)
from tests.unit.m6_evidence.example_inputs import (
    make_comparison,
    make_data_quality_report,
    make_evidence,
    make_finding,
    make_metric,
)

pytestmark = pytest.mark.unit


# --- m-T10: not_available section validators -----------------------------------


def test_metrics_section_not_available_with_rows_is_rejected() -> None:
    """m-T10: an unavailable metrics section must carry no rows."""
    with pytest.raises(ValidationError, match="must carry no rows"):
        MetricsSection(
            status="not_available",
            reason="no figures",
            results=[make_metric("MET-005", Decimal("0.120000"))],
        )


def test_metrics_section_not_available_with_chart_series_is_rejected() -> None:
    """m-T10: an unavailable metrics section must carry no chart series either."""
    from tests.unit.m6_evidence.example_inputs import make_chart_series

    with pytest.raises(ValidationError, match="must carry no rows"):
        MetricsSection(
            status="not_available", reason="no figures", chart_series=[make_chart_series()]
        )


def test_metrics_section_not_available_without_reason_is_rejected() -> None:
    """m-T10: an unavailable metrics section must explain why in reason."""
    with pytest.raises(ValidationError, match="must explain why"):
        MetricsSection(status="not_available", reason="   ")


def test_findings_section_not_available_with_findings_is_rejected() -> None:
    """m-T10: an unavailable findings section must carry no findings."""
    with pytest.raises(ValidationError, match="must carry no rows"):
        FindingsSection(status="not_available", reason="no findings", findings=[make_finding()])


def test_findings_section_not_available_without_reason_is_rejected() -> None:
    """m-T10: an unavailable findings section must explain why in reason."""
    with pytest.raises(ValidationError, match="must explain why"):
        FindingsSection(status="not_available", reason="")


def test_peer_section_not_available_with_a_comparison_is_rejected() -> None:
    """m-T10: an unavailable peer section must carry no comparison."""
    with pytest.raises(ValidationError, match="must carry no comparison"):
        PeerSection(status="not_available", reason="no peers", comparison=make_comparison())


def test_peer_section_not_available_without_reason_is_rejected() -> None:
    """m-T10: an unavailable peer section must explain why in reason."""
    with pytest.raises(ValidationError, match="must explain why"):
        PeerSection(status="not_available", reason="")


def test_data_quality_section_not_available_with_a_report_is_rejected() -> None:
    """m-T10: an unavailable data-quality section must carry no report."""
    with pytest.raises(ValidationError, match="must carry no report"):
        DataQualitySection(
            status="not_available",
            reason="no report",
            report=make_data_quality_report(),
            provenance_complete=True,
        )


def test_data_quality_section_not_available_without_reason_is_rejected() -> None:
    """m-T10: an unavailable data-quality section must explain why in reason."""
    with pytest.raises(ValidationError, match="must explain why"):
        DataQualitySection(status="not_available", reason="")


# --- m-T23: contract validator branches ---------------------------------------


def test_price_bar_negative_ohlc_is_rejected() -> None:
    """m-T23: a PriceBar with a negative OHLC value is rejected."""
    with pytest.raises(ValidationError, match="non-negative"):
        PriceBar(
            instrument_id="us:XNAS:TEST",
            company_id="sec:0000000001",
            trade_date=datetime(2024, 9, 27, tzinfo=UTC).date(),
            currency="USD",
            open=Decimal("-1"),
            high=Decimal("5"),
            low=Decimal("4"),
            close=Decimal("5"),
            volume=100,
            provider="SEC_EDGAR",
        )


def test_price_bar_high_below_low_is_rejected() -> None:
    """m-T23: a PriceBar with high below low is rejected."""
    with pytest.raises(ValidationError, match="high must be >= low"):
        PriceBar(
            instrument_id="us:XNAS:TEST",
            company_id="sec:0000000001",
            trade_date=datetime(2024, 9, 27, tzinfo=UTC).date(),
            currency="USD",
            open=Decimal("4"),
            high=Decimal("3"),
            low=Decimal("4"),
            close=Decimal("4"),
            volume=100,
            provider="SEC_EDGAR",
        )


def test_metric_result_unavailable_without_reason_is_rejected() -> None:
    """m-T23: an unavailable MetricResult must explain why in reason."""
    with pytest.raises(ValidationError, match="must explain why"):
        make_metric("MET-005", None, status="insufficient_data", reason="")


def test_metric_result_trend_without_value_is_rejected() -> None:
    """m-T23: a trend (previous_value) without a complete computed value is rejected."""
    with pytest.raises(ValidationError, match="trend"):
        MetricResult(
            metric_id="MET-005",
            name="Test MET-005",
            company_id="comp-test",
            period_end=datetime(2024, 9, 30, tzinfo=UTC).date(),
            status="computed",
            value=Decimal("0.120000"),
            unit="ratio",
            reason="",
            version="1.0.0",
            evidence=make_evidence(result="0.120000"),
            previous_value=Decimal("0.100000"),
            change=None,
            direction=None,
        )


def test_metric_result_change_without_previous_value_is_rejected() -> None:
    """m-T23: change/direction without a previous_value is rejected."""
    with pytest.raises(ValidationError, match="previous_value"):
        MetricResult(
            metric_id="MET-005",
            name="Test MET-005",
            company_id="comp-test",
            period_end=datetime(2024, 9, 30, tzinfo=UTC).date(),
            status="computed",
            value=Decimal("0.120000"),
            unit="ratio",
            reason="",
            version="1.0.0",
            evidence=make_evidence(result="0.120000"),
            previous_value=None,
            change=Decimal("0.020000"),
            direction="up",
        )


def test_evidence_with_bad_datetime_json_is_rejected() -> None:
    """m-T23: an Evidence timestamp that is not a valid datetime is rejected."""
    payload = make_evidence(result="0.120000").model_dump(mode="json")
    payload["timestamp"] = "not-a-date"
    with pytest.raises(ValidationError, match="Invalid datetime"):
        Evidence.model_validate(payload)
