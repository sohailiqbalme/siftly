# m3_analysis — unit tests for efficiency formulas (MET-017 to MET-019; FR-4).

from decimal import Decimal

import pytest

from app.modules.m3_analysis.domain.efficiency import (
    calculate_asset_turnover,
    calculate_inventory_turnover,
    calculate_receivables_turnover,
)
from app.modules.m3_analysis.domain.errors import MetricUnavailable
from tests.unit.m3_analysis.example_inputs import assert_close, make_inputs

pytestmark = pytest.mark.unit

TOL = Decimal("0.000001")


def test_efficiency_matches_catalogue_example() -> None:
    """MET-017/018/019: asset turnover 0.69, inventory 4.3, receivables 9.1 (catalogue)."""
    assert_close(calculate_asset_turnover(make_inputs("MET-017")), Decimal("0.689655"), TOL)
    assert_close(calculate_inventory_turnover(make_inputs("MET-018")), Decimal("4.285714"), TOL)
    assert_close(calculate_receivables_turnover(make_inputs("MET-019")), Decimal("9.090909"), TOL)


def test_inventory_turnover_with_no_inventory_is_not_applicable() -> None:
    """MET-018: a company reporting no inventory gets not_applicable."""
    current = {"cost_of_goods_sold": Decimal("600")}
    prior = {"cost_of_goods_sold": Decimal("550")}
    with pytest.raises(MetricUnavailable) as exc_info:
        calculate_inventory_turnover(make_inputs("MET-018", current=current, prior=prior))
    assert exc_info.value.status == "not_applicable"


def test_receivables_turnover_with_no_receivables_is_not_applicable() -> None:
    """MET-019: a company reporting no trade receivables gets not_applicable."""
    current = {"revenue": Decimal("1000")}
    prior = {"revenue": Decimal("900")}
    with pytest.raises(MetricUnavailable) as exc_info:
        calculate_receivables_turnover(make_inputs("MET-019", current=current, prior=prior))
    assert exc_info.value.status == "not_applicable"


def test_efficiency_missing_prior_average_is_insufficient_data() -> None:
    """MET-017: no prior total assets means the average cannot be formed."""
    with pytest.raises(MetricUnavailable) as exc_info:
        calculate_asset_turnover(make_inputs("MET-017", prior={}))
    assert exc_info.value.status == "insufficient_data"
