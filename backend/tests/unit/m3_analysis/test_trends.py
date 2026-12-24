# m3_analysis — unit tests for trend attachment (FR-4, D2).

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.contracts.evidence import Evidence
from app.contracts.metrics import MetricResult, MetricStatus
from app.modules.m3_analysis.domain.trends import attach_trend

pytestmark = pytest.mark.unit


def _evidence() -> Evidence:
    """Minimal evidence record for a synthetic TEST metric result."""
    return Evidence(
        source="SEC_EDGAR",
        filing_or_field="accn-test",
        formula="Net income / Revenue",
        inputs={"current.net_income": "120"},
        timestamp=datetime(2026, 12, 6, 12, 0, 0, tzinfo=UTC),
        version="1.0.0",
        result="0.12",
        output_label="system_calculated",
    )


def _result(
    value: Decimal | None,
    *,
    status: MetricStatus = "computed",
    period_end: date = date(2024, 9, 30),
) -> MetricResult:
    """Build one synthetic TEST annual metric result."""
    return MetricResult(
        metric_id="MET-005",
        name="Net margin",
        company_id="comp-test",
        period_end=period_end,
        period_type="annual",
        duration_kind="annual",
        status=status,
        value=value,
        reason="" if status == "computed" else "missing input 'revenue'",
        version="1.0.0",
        evidence=_evidence(),
    )


def test_trend_up_down_and_flat() -> None:
    """Change is value minus previous value; direction follows its sign."""
    assert (
        attach_trend(
            _result(Decimal("0.12")), _result(Decimal("0.10"), period_end=date(2023, 9, 30))
        ).direction
        == "up"
    )
    assert attach_trend(
        _result(Decimal("0.12")), _result(Decimal("0.10"), period_end=date(2023, 9, 30))
    ).change == Decimal("0.02")
    assert (
        attach_trend(
            _result(Decimal("0.08")), _result(Decimal("0.10"), period_end=date(2023, 9, 30))
        ).direction
        == "down"
    )
    assert (
        attach_trend(
            _result(Decimal("0.10")), _result(Decimal("0.10"), period_end=date(2023, 9, 30))
        ).direction
        == "flat"
    )
    assert attach_trend(
        _result(Decimal("0.10")), _result(Decimal("0.10"), period_end=date(2023, 9, 30))
    ).change == Decimal("0")


def test_trend_without_a_previous_period_is_empty() -> None:
    """The first period carries no trend fields at all."""
    result = attach_trend(_result(Decimal("0.12")), None)
    assert result.previous_value is None
    assert result.change is None
    assert result.direction is None


def test_trend_needs_both_periods_computed() -> None:
    """An unavailable current or previous result never gets a trend."""
    unavailable = _result(None, status="insufficient_data")
    assert (
        attach_trend(
            unavailable, _result(Decimal("0.10"), period_end=date(2023, 9, 30))
        ).previous_value
        is None
    )
    assert attach_trend(_result(Decimal("0.12")), unavailable).previous_value is None


def test_contract_rejects_a_trend_whose_change_does_not_match() -> None:
    """The MetricResult validator rejects change != value - previous_value."""
    with pytest.raises(ValidationError):
        MetricResult(
            metric_id="MET-005",
            name="Net margin",
            company_id="comp-test",
            period_end=date(2024, 9, 30),
            status="computed",
            value=Decimal("0.12"),
            version="1.0.0",
            evidence=_evidence(),
            previous_value=Decimal("0.10"),
            change=Decimal("0.05"),
            direction="up",
        )


def test_contract_rejects_trend_fields_on_an_unavailable_result() -> None:
    """An unavailable result must not carry trend fields."""
    with pytest.raises(ValidationError):
        MetricResult(
            metric_id="MET-025",
            name="Altman Z-Score",
            company_id="comp-bank",
            period_end=date(2024, 12, 31),
            status="not_applicable",
            value=None,
            reason="Does not apply to financial companies.",
            version="1.0.0",
            evidence=_evidence(),
            previous_value=Decimal("2.0"),
            change=Decimal("0.1"),
            direction="up",
        )
