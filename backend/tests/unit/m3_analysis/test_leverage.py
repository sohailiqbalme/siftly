# m3_analysis — unit tests for leverage formulas (MET-011 to MET-013; FR-4).

from decimal import Decimal

import pytest

from app.modules.m3_analysis.domain.errors import MetricUnavailable
from app.modules.m3_analysis.domain.leverage import (
    calculate_debt_to_assets,
    calculate_debt_to_equity,
    calculate_interest_coverage,
)
from tests.unit.m3_analysis.example_inputs import assert_close, make_inputs

pytestmark = pytest.mark.unit

TOL = Decimal("0.000001")


def test_leverage_matches_catalogue_example() -> None:
    """MET-011/012/013: D/E 0.67, D/A 26.7%, coverage 10.0x (catalogue example)."""
    assert_close(calculate_debt_to_equity(make_inputs("MET-011")), Decimal("0.666667"), TOL)
    assert_close(calculate_debt_to_assets(make_inputs("MET-012")), Decimal("0.266667"), TOL)
    assert_close(calculate_interest_coverage(make_inputs("MET-013")), Decimal("10"), TOL)


def test_debt_resolves_from_long_plus_short_term_debt() -> None:
    """MET-011: without an interest_bearing_debt item, long + short term debt is used."""
    current = {
        "long_term_debt": Decimal("300"),
        "short_term_debt": Decimal("100"),
        "shareholders_equity": Decimal("600"),
    }
    assert_close(
        calculate_debt_to_equity(make_inputs("MET-011", current=current)),
        Decimal("0.666667"),
        TOL,
    )


def test_leverage_zero_equity_is_insufficient_data() -> None:
    """MET-011: zero equity is a zero denominator."""
    current = {"interest_bearing_debt": Decimal("400"), "shareholders_equity": Decimal("0")}
    with pytest.raises(MetricUnavailable) as exc_info:
        calculate_debt_to_equity(make_inputs("MET-011", current=current))
    assert exc_info.value.status == "insufficient_data"


def test_interest_coverage_missing_interest_is_insufficient_data() -> None:
    """MET-013: missing interest expense means insufficient data."""
    current = {"operating_income": Decimal("200")}
    with pytest.raises(MetricUnavailable) as exc_info:
        calculate_interest_coverage(make_inputs("MET-013", current=current))
    assert exc_info.value.status == "insufficient_data"
