# m3_analysis — unit tests for shared input helpers (FR-4).

from datetime import date
from decimal import Decimal

import pytest

from app.contracts.canonical import PriceBar
from app.modules.m3_analysis.domain.errors import MetricUnavailable
from app.modules.m3_analysis.domain.inputs import (
    divide,
    latest_close_on_or_before,
    latest_close_on_or_before_sorted,
    require_input,
    resolve_interest_bearing_debt,
    resolve_tax_rate,
)
from tests.unit.m3_analysis.example_inputs import EXAMPLE_CURRENT

pytestmark = pytest.mark.unit


def _price_bar(close: str, trade_date: date) -> PriceBar:
    """Build one stored price bar with the given close and date."""
    return PriceBar(
        instrument_id="us:XNAS:TEST",
        company_id="comp-test",
        trade_date=trade_date,
        currency="USD",
        open=Decimal(close),
        high=Decimal(close),
        low=Decimal(close),
        close=Decimal(close),
        volume=100,
        provider="SYNTHETIC",
    )


def test_require_input_names_the_missing_input() -> None:
    """A missing input fails closed with its name in the reason."""
    with pytest.raises(MetricUnavailable) as exc_info:
        require_input({}, "revenue", "MET-001")
    assert exc_info.value.status == "insufficient_data"
    assert "revenue" in exc_info.value.reason


def test_divide_by_zero_is_insufficient_data() -> None:
    """Division by zero never raises ZeroDivisionError to the caller."""
    with pytest.raises(MetricUnavailable) as exc_info:
        divide(Decimal("5"), Decimal("0"), metric_id="MET-003", denominator_name="revenue")
    assert exc_info.value.status == "insufficient_data"


def test_resolve_tax_rate_prefers_the_item_then_the_ratio() -> None:
    """Tax rate comes from the tax_rate item, else tax expense / pre-tax income."""
    assert resolve_tax_rate(EXAMPLE_CURRENT, "MET-008") == Decimal("0.25")
    items = {"income_tax_expense": Decimal("30"), "pre_tax_income": Decimal("120")}
    assert resolve_tax_rate(items, "MET-008") == Decimal("0.25")
    with pytest.raises(MetricUnavailable):
        resolve_tax_rate({}, "MET-008")


def test_resolve_interest_bearing_debt_prefers_the_item_then_the_sum() -> None:
    """Debt comes from the item itself, else long-term + short-term debt."""
    assert resolve_interest_bearing_debt(EXAMPLE_CURRENT, "MET-011") == Decimal("400")
    items = {"long_term_debt": Decimal("300"), "short_term_debt": Decimal("100")}
    assert resolve_interest_bearing_debt(items, "MET-011") == Decimal("400")
    with pytest.raises(MetricUnavailable):
        resolve_interest_bearing_debt({"long_term_debt": Decimal("300")}, "MET-011")


def test_latest_close_uses_the_last_bar_on_or_before_period_end() -> None:
    """Share price is the latest stored close on or before the period end."""
    bars = (
        _price_bar("100", date(2024, 9, 27)),
        _price_bar("110", date(2024, 9, 30)),
        _price_bar("120", date(2024, 10, 5)),
    )
    assert latest_close_on_or_before(bars, date(2024, 9, 30)) == Decimal("110")
    assert latest_close_on_or_before(bars, date(2024, 9, 1)) is None


def test_latest_close_ignores_bar_order() -> None:
    """The latest close is picked by trade_date, never by list position."""
    bars = (
        _price_bar("110", date(2024, 6, 28)),
        _price_bar("120", date(2024, 9, 27)),
        _price_bar("100", date(2024, 3, 28)),
    )
    assert latest_close_on_or_before(bars, date(2024, 9, 30)) == Decimal("120")


def test_latest_close_sorted_matches_the_scan() -> None:
    """The binary-searched lookup agrees with the scan on sorted bars."""
    bars = tuple(
        sorted(
            (
                _price_bar("110", date(2024, 6, 28)),
                _price_bar("120", date(2024, 9, 27)),
                _price_bar("100", date(2024, 3, 28)),
            ),
            key=lambda bar: bar.trade_date,
        )
    )
    assert latest_close_on_or_before_sorted(bars, date(2024, 9, 30)) == Decimal("120")
    assert latest_close_on_or_before_sorted(bars, date(2024, 6, 28)) == Decimal("110")
    assert latest_close_on_or_before_sorted(bars, date(2024, 1, 1)) is None
