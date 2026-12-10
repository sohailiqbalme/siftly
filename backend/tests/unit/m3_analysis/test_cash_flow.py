# m3_analysis — unit tests for cash flow formulas (MET-014 to MET-016; FR-4).

from decimal import Decimal

import pytest

from app.modules.m3_analysis.domain.cash_flow import (
    calculate_free_cash_flow,
    calculate_free_cash_flow_margin,
    calculate_operating_cash_flow,
)
from app.modules.m3_analysis.domain.errors import MetricUnavailable
from tests.unit.m3_analysis.example_inputs import assert_close, make_inputs

pytestmark = pytest.mark.unit

TOL = Decimal("0.000001")


def test_cash_flow_matches_catalogue_example() -> None:
    """MET-014/015/016: OCF 180, FCF 120, FCF margin 12.0% (catalogue example)."""
    assert_close(calculate_operating_cash_flow(make_inputs("MET-014")), Decimal("180"), TOL)
    assert_close(calculate_free_cash_flow(make_inputs("MET-015")), Decimal("120"), TOL)
    assert_close(calculate_free_cash_flow_margin(make_inputs("MET-016")), Decimal("0.12"), TOL)


def test_operating_cash_flow_is_reported_not_calculated() -> None:
    """MET-014: the reported figure passes through unchanged, even when negative."""
    current = {"operating_cash_flow": Decimal("-25")}
    assert_close(
        calculate_operating_cash_flow(make_inputs("MET-014", current=current)),
        Decimal("-25"),
        TOL,
    )


def test_cash_flow_missing_capex_is_insufficient_data() -> None:
    """MET-015: missing capital spending means insufficient data."""
    current = {"operating_cash_flow": Decimal("180")}
    with pytest.raises(MetricUnavailable) as exc_info:
        calculate_free_cash_flow(make_inputs("MET-015", current=current))
    assert exc_info.value.status == "insufficient_data"
    assert "capital_expenditure" in exc_info.value.reason


def test_free_cash_flow_uses_capex_alias_when_capital_expenditure_absent() -> None:
    """MET-015: the "capex" alias stands in for "capital_expenditure" (180 - 60 = 120)."""
    current = {"operating_cash_flow": Decimal("180"), "capex": Decimal("60")}
    assert_close(
        calculate_free_cash_flow(make_inputs("MET-015", current=current)),
        Decimal("120"),
        TOL,
    )


def test_fcf_margin_uses_capex_alias_when_capital_expenditure_absent() -> None:
    """MET-016: FCF margin also computes from the "capex" alias (120 / 1000 = 12%)."""
    current = {
        "operating_cash_flow": Decimal("180"),
        "capex": Decimal("60"),
        "revenue": Decimal("1000"),
    }
    assert_close(
        calculate_free_cash_flow_margin(make_inputs("MET-016", current=current)),
        Decimal("0.12"),
        TOL,
    )


def test_fcf_margin_zero_revenue_is_insufficient_data() -> None:
    """MET-016: zero revenue is a zero denominator."""
    current = {
        "operating_cash_flow": Decimal("180"),
        "capital_expenditure": Decimal("60"),
        "revenue": Decimal("0"),
    }
    with pytest.raises(MetricUnavailable) as exc_info:
        calculate_free_cash_flow_margin(make_inputs("MET-016", current=current))
    assert exc_info.value.status == "insufficient_data"
