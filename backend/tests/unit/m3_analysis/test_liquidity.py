# m3_analysis — unit tests for liquidity formulas (MET-009, MET-010; FR-4).

from decimal import Decimal

import pytest

from app.modules.m3_analysis.domain.errors import MetricUnavailable
from app.modules.m3_analysis.domain.liquidity import (
    calculate_current_ratio,
    calculate_quick_ratio,
)
from tests.unit.m3_analysis.example_inputs import assert_close, make_inputs

pytestmark = pytest.mark.unit

TOL = Decimal("0.000001")


def test_current_ratio_matches_catalogue_example() -> None:
    """MET-009: 500 / 250 = 2.0 (catalogue worked example)."""
    assert_close(calculate_current_ratio(make_inputs("MET-009")), Decimal("2"), TOL)


def test_quick_ratio_matches_catalogue_example() -> None:
    """MET-010: (500 - 150) / 250 = 1.4 (catalogue worked example)."""
    assert_close(calculate_quick_ratio(make_inputs("MET-010")), Decimal("1.4"), TOL)


def test_quick_ratio_with_no_inventory_is_not_applicable() -> None:
    """MET-010: a company reporting no inventory gets not_applicable, not a guess."""
    current = {"current_assets": Decimal("500"), "current_liabilities": Decimal("250")}
    prior = {"current_assets": Decimal("450"), "current_liabilities": Decimal("250")}
    with pytest.raises(MetricUnavailable) as exc_info:
        calculate_quick_ratio(make_inputs("MET-010", current=current, prior=prior))
    assert exc_info.value.status == "not_applicable"


def test_liquidity_zero_current_liabilities_is_insufficient_data() -> None:
    """MET-009: zero current liabilities is a zero denominator."""
    current = {"current_assets": Decimal("500"), "current_liabilities": Decimal("0")}
    with pytest.raises(MetricUnavailable) as exc_info:
        calculate_current_ratio(make_inputs("MET-009", current=current))
    assert exc_info.value.status == "insufficient_data"


def test_liquidity_missing_input_is_insufficient_data() -> None:
    """MET-009: missing current assets means insufficient data."""
    with pytest.raises(MetricUnavailable) as exc_info:
        calculate_current_ratio(make_inputs("MET-009", current={}))
    assert exc_info.value.status == "insufficient_data"
