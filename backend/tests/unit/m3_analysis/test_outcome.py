# m3_analysis — unit tests for the MetricResult + Evidence builder (FR-4, FR-9).

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.contracts.canonical import FinancialStatement
from app.modules.m3_analysis.domain.outcome import (
    build_computed_result,
    build_unavailable_result,
)
from app.modules.m3_analysis.domain.registry import MetricDefinition, metric_definitions
from tests.unit.m3_analysis.example_inputs import EXAMPLE_CURRENT, EXAMPLE_PRIOR

pytestmark = pytest.mark.unit


def _statement() -> FinancialStatement:
    """One synthetic TEST statement for the outcome builder."""
    return FinancialStatement(
        statement_id="stmt-test-2024",
        company_id="comp-test",
        filing_type="10-K",
        period_end=date(2024, 9, 30),
        period_type="annual",
        currency="USD",
        provider="SEC_EDGAR",
        filing_reference="accn-test-2024",
        filed_at=datetime(2024, 10, 15, tzinfo=UTC),
        items=dict(EXAMPLE_CURRENT),
    )


def _definition(metric_id: str) -> MetricDefinition:
    """Return the registry definition for one metric id."""
    return next(d for d in metric_definitions() if d.metric_id == metric_id)


def test_computed_result_carries_value_and_evidence() -> None:
    """A computed result has its value, unit, formula and inputs in its evidence."""
    result = build_computed_result(
        _definition("MET-005"),
        _statement(),
        Decimal("0.12"),
        EXAMPLE_CURRENT,
        EXAMPLE_PRIOR,
        None,
    )
    assert result.status == "computed"
    assert result.value == Decimal("0.12")
    assert result.unit == "ratio"
    assert result.evidence.formula == "Net income / Revenue"
    assert result.evidence.inputs["current.net_income"] == "120"
    assert result.evidence.inputs["prior.net_income"] == "100"
    assert result.evidence.output_label == "system_calculated"


def test_operating_cash_flow_is_labelled_provider_retrieved() -> None:
    """MET-014 is a reported figure, so its evidence label is provider_retrieved."""
    result = build_computed_result(
        _definition("MET-014"),
        _statement(),
        Decimal("180"),
        EXAMPLE_CURRENT,
        EXAMPLE_PRIOR,
        None,
    )
    assert result.evidence.output_label == "provider_retrieved"
    assert result.unit == "USD"


def test_unavailable_result_has_no_value_and_a_reason() -> None:
    """An unavailable result has value None and keeps the reason and evidence."""
    result = build_unavailable_result(
        _definition("MET-025"),
        _statement(),
        "not_applicable",
        "Altman Z-Score does not apply to the Financials sector.",
        EXAMPLE_CURRENT,
        EXAMPLE_PRIOR,
        Decimal("120"),
    )
    assert result.status == "not_applicable"
    assert result.value is None
    assert result.reason
    assert result.evidence.inputs["share_price"] == "120"
