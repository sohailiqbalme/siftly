# m3_analysis — unit tests for growth formulas (MET-001, MET-002; FR-4).

from decimal import Decimal

import pytest

from app.modules.m3_analysis.domain.errors import MetricUnavailable
from app.modules.m3_analysis.domain.growth import (
    calculate_net_income_growth,
    calculate_revenue_growth,
)
from tests.unit.m3_analysis.example_inputs import assert_close, make_inputs

pytestmark = pytest.mark.unit

TOL = Decimal("0.000001")


def test_revenue_growth_matches_catalogue_example() -> None:
    """MET-001: (1000 - 900) / 900 = 11.1% (catalogue worked example)."""
    assert_close(calculate_revenue_growth(make_inputs("MET-001")), Decimal("0.111111"), TOL)


def test_net_income_growth_matches_catalogue_example() -> None:
    """MET-002: (120 - 100) / 100 = 20.0% (catalogue worked example)."""
    assert_close(calculate_net_income_growth(make_inputs("MET-002")), Decimal("0.2"), TOL)


def test_growth_missing_prior_period_is_insufficient_data() -> None:
    """MET-001/002: no prior period means insufficient data, never a guess."""
    for fn, metric_id in (
        (calculate_revenue_growth, "MET-001"),
        (calculate_net_income_growth, "MET-002"),
    ):
        with pytest.raises(MetricUnavailable) as exc_info:
            fn(make_inputs(metric_id, prior={}))
        assert exc_info.value.status == "insufficient_data"


def test_growth_zero_prior_denominator_is_insufficient_data() -> None:
    """MET-001/002: a zero prior-period value is a zero denominator, not a guess."""
    prior_zero_revenue = {"revenue": Decimal("0")}
    with pytest.raises(MetricUnavailable) as exc_info:
        calculate_revenue_growth(make_inputs("MET-001", prior=prior_zero_revenue))
    assert exc_info.value.status == "insufficient_data"
    assert "zero" in exc_info.value.reason


def test_growth_missing_current_input_is_insufficient_data() -> None:
    """MET-002: a missing current net income means insufficient data."""
    current = {"net_income": Decimal("120")}
    with pytest.raises(MetricUnavailable) as exc_info:
        calculate_net_income_growth(make_inputs("MET-002", current=current, prior={}))
    assert exc_info.value.status == "insufficient_data"
