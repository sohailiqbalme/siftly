# m3_analysis — unit tests for profitability formulas (MET-003 to MET-008; FR-4).

from decimal import Decimal

import pytest

from app.modules.m3_analysis.domain.errors import MetricUnavailable
from app.modules.m3_analysis.domain.profitability import (
    calculate_gross_margin,
    calculate_net_margin,
    calculate_operating_margin,
    calculate_return_on_assets,
    calculate_return_on_equity,
    calculate_return_on_invested_capital,
)
from tests.unit.m3_analysis.example_inputs import assert_close, make_inputs

pytestmark = pytest.mark.unit

TOL = Decimal("0.000001")


def test_margins_match_catalogue_example() -> None:
    """MET-003/004/005: gross 40.0%, operating 20.0%, net 12.0% (catalogue example)."""
    assert_close(calculate_gross_margin(make_inputs("MET-003")), Decimal("0.4"), TOL)
    assert_close(calculate_operating_margin(make_inputs("MET-004")), Decimal("0.2"), TOL)
    assert_close(calculate_net_margin(make_inputs("MET-005")), Decimal("0.12"), TOL)


def test_roe_roa_match_catalogue_example() -> None:
    """MET-006/007: ROE 120/570 = 21.1%, ROA 120/1450 = 8.3% (catalogue example)."""
    assert_close(calculate_return_on_equity(make_inputs("MET-006")), Decimal("0.210526"), TOL)
    assert_close(calculate_return_on_assets(make_inputs("MET-007")), Decimal("0.082759"), TOL)


def test_roic_matches_catalogue_example() -> None:
    """MET-008: NOPAT 150 / invested capital 1000 = 15.0% (catalogue example)."""
    assert_close(calculate_return_on_invested_capital(make_inputs("MET-008")), Decimal("0.15"), TOL)


def test_roic_uses_tax_expense_over_pre_tax_income_when_no_tax_rate_item() -> None:
    """MET-008: tax rate resolves from income_tax_expense / pre_tax_income (40/160)."""
    current = {
        "operating_income": Decimal("200"),
        "shareholders_equity": Decimal("600"),
        "interest_bearing_debt": Decimal("400"),
        "income_tax_expense": Decimal("40"),
        "pre_tax_income": Decimal("160"),
    }
    assert_close(
        calculate_return_on_invested_capital(make_inputs("MET-008", current=current)),
        Decimal("0.15"),
        TOL,
    )


def test_profitability_zero_revenue_is_insufficient_data() -> None:
    """MET-003: zero revenue is a zero denominator, never a guess."""
    current = {"gross_profit": Decimal("400"), "revenue": Decimal("0")}
    with pytest.raises(MetricUnavailable) as exc_info:
        calculate_gross_margin(make_inputs("MET-003", current=current))
    assert exc_info.value.status == "insufficient_data"


def test_profitability_missing_input_is_insufficient_data() -> None:
    """MET-006: missing prior equity means insufficient data."""
    with pytest.raises(MetricUnavailable) as exc_info:
        calculate_return_on_equity(make_inputs("MET-006", prior={}))
    assert exc_info.value.status == "insufficient_data"
    assert "shareholders_equity" in exc_info.value.reason


def test_roic_missing_debt_is_insufficient_data() -> None:
    """MET-008: no debt item at all means insufficient data."""
    current = {
        "operating_income": Decimal("200"),
        "tax_rate": Decimal("0.25"),
        "shareholders_equity": Decimal("600"),
    }
    with pytest.raises(MetricUnavailable) as exc_info:
        calculate_return_on_invested_capital(make_inputs("MET-008", current=current))
    assert exc_info.value.status == "insufficient_data"
