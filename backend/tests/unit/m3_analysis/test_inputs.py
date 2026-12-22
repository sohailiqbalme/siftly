# m3_analysis — unit tests for shared input helpers (FR-4).

from datetime import date
from decimal import Decimal

import pytest

from app.contracts.canonical import PriceBar
from app.modules.m3_analysis.domain.errors import MetricUnavailable
from app.modules.m3_analysis.domain.inputs import (
    FormulaInputs,
    divide,
    latest_close_on_or_before,
    latest_close_on_or_before_sorted,
    latest_close_on_or_before_sorted_diagnosed,
    require_input,
    require_share_price,
    resolve_interest_bearing_debt,
    resolve_latest_close_diagnosed,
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


def test_diagnosed_close_names_each_not_available_case() -> None:
    """Issue 6: each unusable-price case gets its own clear reason."""
    period_end = date(2024, 9, 30)

    priced, reason = resolve_latest_close_diagnosed((), period_end)
    assert priced is None
    assert reason == "no stored price bar for this company"

    priced, reason = resolve_latest_close_diagnosed(
        (_price_bar("120", date(2024, 10, 5)),), period_end
    )
    assert priced is None
    assert reason is not None and "no stored price bar on or before" in reason
    assert "2024-10-05" in reason

    priced, reason = resolve_latest_close_diagnosed(
        (_price_bar("100", date(2024, 1, 5)),), period_end
    )
    assert priced is None
    assert reason is not None and "too old to use" in reason
    assert "2024-01-05" in reason

    invalid = _price_bar("0", date(2024, 9, 27))
    priced, reason = resolve_latest_close_diagnosed((invalid,), period_end)
    assert priced is None
    assert reason is not None and "failed price validation" in reason

    fake = _price_bar("100", date(2024, 9, 27)).model_copy(
        update={"provider": "FAKE_TEST_PROVIDER"}
    )
    priced, reason = resolve_latest_close_diagnosed((fake,), period_end)
    assert priced is None
    assert reason is not None and "test-only" in reason

    pkr = _price_bar("100", date(2024, 9, 27)).model_copy(update={"currency": "PKR"})
    priced, reason = resolve_latest_close_diagnosed((pkr,), period_end, statement_currency="USD")
    assert priced is None
    assert reason is not None and "not in the statement currency USD" in reason

    other = _price_bar("101", date(2024, 9, 27)).model_copy(
        update={"provider": "OTHER_SYNTHETIC", "instrument_id": "us:XNAS:TEST2"}
    )
    priced, reason = resolve_latest_close_diagnosed(
        (_price_bar("100", date(2024, 9, 27)), other),
        period_end,
        provider_precedence=(),
    )
    assert priced is None
    assert reason is not None and "disagree" in reason
    # The raw closes never appear in a reason (D99 non-display).
    assert "100" not in reason and "101" not in reason


def test_diagnosed_close_success_has_no_reason() -> None:
    """A usable validated bar resolves with provenance and no reason."""
    priced, reason = resolve_latest_close_diagnosed(
        (_price_bar("110", date(2024, 9, 27)),), date(2024, 9, 30)
    )
    assert priced == Decimal("110")
    assert reason is None


def test_sorted_diagnosed_close_distinguishes_stale_from_missing() -> None:
    """The engine's binary-searched path keeps the same clear reasons."""
    bars = (_price_bar("100", date(2024, 1, 5)),)
    priced, reason = latest_close_on_or_before_sorted_diagnosed(bars, date(2024, 9, 30))
    assert priced is None
    assert reason is not None and "too old to use" in reason

    priced, reason = latest_close_on_or_before_sorted_diagnosed((), date(2024, 9, 30))
    assert priced is None
    assert reason == "no stored price bar for this company"

    priced, reason = latest_close_on_or_before_sorted_diagnosed(bars, date(2023, 9, 30))
    assert priced is None
    assert reason is not None and "earliest stored bar is 2024-01-05" in reason


def test_require_share_price_surfaces_the_diagnosed_reason() -> None:
    """Price formulas report the diagnosed reason, not a generic line."""
    inputs = FormulaInputs(
        metric_id="MET-020",
        current={},
        prior=None,
        prior2=None,
        share_price=None,
        sector="Technology",
        price_unavailable_reason="no stored price bar for this company",
    )
    with pytest.raises(MetricUnavailable) as exc_info:
        require_share_price(inputs)
    assert exc_info.value.status == "insufficient_data"
    assert "no stored price bar for this company" in exc_info.value.reason
    assert "MET-020" in exc_info.value.reason
