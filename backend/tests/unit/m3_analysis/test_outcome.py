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


def _statement(currency: str = "USD") -> FinancialStatement:
    """One synthetic TEST statement for the outcome builder."""
    return FinancialStatement(
        statement_id="stmt-test-2024",
        company_id="comp-test",
        filing_type="10-K",
        period_end=date(2024, 9, 30),
        period_type="annual",
        currency=currency,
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
    # D99: the raw close is never recorded in evidence inputs.
    assert result.evidence.inputs["share_price"] == "withheld"


def test_price_metric_evidence_payload_contains_no_raw_close() -> None:
    """D99: a price metric's evidence payload never carries the raw close.

    The close (a distinctive value) must appear nowhere in the
    serialized MetricResult, the share_price input is the non-numeric
    withheld marker, and price provenance keys still travel.
    """
    from app.modules.m3_analysis.domain.inputs import PricedClose, PriceProvenance

    priced = PricedClose(
        Decimal("987.65"),
        provenance=PriceProvenance(
            provider="twelve_data",
            trade_date=date(2024, 9, 27),
            currency="USD",
            adjustment="unadjusted",
            retrieved_at=datetime(2024, 9, 28, tzinfo=UTC),
            exchange_mic="XNYS",
            market_code="US",
        ),
    )
    result = build_computed_result(
        _definition("MET-020"),
        _statement(),
        Decimal("10"),
        EXAMPLE_CURRENT,
        EXAMPLE_PRIOR,
        priced,
    )
    assert result.evidence.inputs["share_price"] == "withheld"
    assert result.evidence.inputs["share_price_provider"] == "twelve_data"
    assert result.evidence.inputs["share_price_trade_date"] == "2024-09-27"
    assert result.evidence.inputs["share_price_currency"] == "USD"
    assert result.evidence.inputs["share_price_adjustment"] == "unadjusted"
    assert result.evidence.inputs["share_price_exchange_mic"] == "XNYS"
    assert result.evidence.inputs["share_price_market_code"] == "US"
    assert "987.65" not in result.model_dump_json()


def test_evidence_contract_redacts_legacy_raw_close_input() -> None:
    """D99 defence in depth: pre-fix stored inputs are redacted on read."""
    from app.contracts.evidence import Evidence

    evidence = Evidence(
        source="SEC_EDGAR",
        filing_or_field="accn-test-2024",
        formula="Share price / Earnings per share",
        inputs={
            "share_price": "987.65",
            "current.share_price": "987.65",
            "share_price_provider": "twelve_data",
            "current.net_income": "120",
        },
        timestamp=datetime(2024, 10, 15, tzinfo=UTC),
        version="1.0.0",
        result="10",
        output_label="system_calculated",
    )
    assert evidence.inputs["share_price"] == "withheld"
    assert evidence.inputs["current.share_price"] == "withheld"
    assert evidence.inputs["share_price_provider"] == "twelve_data"
    assert evidence.inputs["current.net_income"] == "120"
    assert "987.65" not in evidence.model_dump_json()


def test_cash_flow_unit_is_the_statement_currency_not_hardcoded_usd() -> None:
    """MET-014/015 on a non-USD statement must not be labelled USD."""
    for metric_id in ("MET-014", "MET-015"):
        result = build_computed_result(
            _definition(metric_id),
            _statement(currency="PKR"),
            Decimal("180"),
            EXAMPLE_CURRENT,
            EXAMPLE_PRIOR,
            None,
        )
        assert result.unit == "PKR"


def test_non_price_metric_evidence_has_no_share_price_stamp() -> None:
    """AUD-048g: withheld marker + provenance only on price metrics.

    A non-price metric (MET-005 net margin) built while a priced close
    exists must not claim a share_price input it never used; the price
    metric (MET-020) keeps the withheld stamp.
    """
    non_price = build_computed_result(
        _definition("MET-005"),
        _statement(),
        Decimal("0.12"),
        EXAMPLE_CURRENT,
        EXAMPLE_PRIOR,
        Decimal("120"),
    )
    assert not any(key.startswith("share_price") for key in non_price.evidence.inputs)
    unavailable = build_unavailable_result(
        _definition("MET-005"),
        _statement(),
        "insufficient_data",
        "test reason",
        EXAMPLE_CURRENT,
        EXAMPLE_PRIOR,
        Decimal("120"),
    )
    assert not any(key.startswith("share_price") for key in unavailable.evidence.inputs)
    price = build_computed_result(
        _definition("MET-020"),
        _statement(),
        Decimal("10"),
        EXAMPLE_CURRENT,
        EXAMPLE_PRIOR,
        Decimal("120"),
    )
    assert price.evidence.inputs["share_price"] == "withheld"
