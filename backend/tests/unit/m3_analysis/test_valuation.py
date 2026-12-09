# m3_analysis — unit tests for valuation formulas (MET-020 to MET-023; FR-4).

from decimal import Decimal

import pytest

from app.modules.m3_analysis.domain.errors import MetricUnavailable
from app.modules.m3_analysis.domain.valuation import (
    calculate_dividend_yield,
    calculate_ev_to_ebitda,
    calculate_price_to_book,
    calculate_price_to_earnings,
)
from tests.unit.m3_analysis.example_inputs import assert_close, make_inputs

pytestmark = pytest.mark.unit

TOL = Decimal("0.000001")


def test_valuation_matches_catalogue_example() -> None:
    """MET-020/021/022/023: P/E 10.0, P/B 2.0, EV/EBITDA 6.0, yield 2.5% (catalogue)."""
    assert_close(calculate_price_to_earnings(make_inputs("MET-020")), Decimal("10"), TOL)
    assert_close(calculate_price_to_book(make_inputs("MET-021")), Decimal("2"), TOL)
    assert_close(calculate_ev_to_ebitda(make_inputs("MET-022")), Decimal("6"), TOL)
    assert_close(calculate_dividend_yield(make_inputs("MET-023")), Decimal("0.025"), TOL)


def test_valuation_without_a_stored_price_is_insufficient_data() -> None:
    """MET-020–023: no stored price bar means no share price and no valuation."""
    for fn, metric_id in (
        (calculate_price_to_earnings, "MET-020"),
        (calculate_price_to_book, "MET-021"),
        (calculate_ev_to_ebitda, "MET-022"),
        (calculate_dividend_yield, "MET-023"),
    ):
        with pytest.raises(MetricUnavailable) as exc_info:
            fn(make_inputs(metric_id, share_price=None))
        assert exc_info.value.status == "insufficient_data"
        assert "share_price" in exc_info.value.reason


def test_pe_with_zero_earnings_per_share_is_insufficient_data() -> None:
    """MET-020: zero net income gives zero EPS, a zero denominator."""
    current = {"net_income": Decimal("0"), "shares_outstanding": Decimal("10.0")}
    with pytest.raises(MetricUnavailable) as exc_info:
        calculate_price_to_earnings(make_inputs("MET-020", current=current))
    assert exc_info.value.status == "insufficient_data"


def test_dividend_yield_uses_dividends_paid_over_shares_when_no_per_share_item() -> None:
    """MET-023: DPS resolves from dividends_paid / shares_outstanding (30 / 10 = 3)."""
    current = {"dividends_paid": Decimal("30"), "shares_outstanding": Decimal("10.0")}
    assert_close(
        calculate_dividend_yield(make_inputs("MET-023", current=current)),
        Decimal("0.025"),
        TOL,
    )
