# m3_analysis — unit tests for named-model formulas (MET-024 to MET-026; FR-4).

from decimal import Decimal

import pytest

from app.modules.m3_analysis.domain.errors import MetricUnavailable
from app.modules.m3_analysis.domain.named_models import (
    calculate_altman_z_score,
    calculate_piotroski_f_score,
    calculate_sloan_accrual_ratio,
)
from tests.unit.m3_analysis.example_inputs import assert_close, make_inputs

pytestmark = pytest.mark.unit

TOL = Decimal("0.000001")


def test_piotroski_matches_catalogue_example() -> None:
    """MET-024: catalogue example scores 8 of 9 under original signal 5.

    Long-term debt rises 380 -> 400 but leverage (debt / average assets)
    falls 380/1350 -> 400/1450, so signal 5 passes; only signal 7
    (shares 9.5m -> 10.0m) fails. RM-06 original-model fidelity.
    """
    assert_close(calculate_piotroski_f_score(make_inputs("MET-024")), Decimal("8"), TOL)


def test_piotroski_needs_three_periods() -> None:
    """MET-024: with only two periods the prior ROA cannot be formed."""
    with pytest.raises(MetricUnavailable) as exc_info:
        calculate_piotroski_f_score(make_inputs("MET-024", prior2={}))
    assert exc_info.value.status == "insufficient_data"


def test_altman_matches_catalogue_example() -> None:
    """MET-025: Z = 2.39, the grey zone (catalogue worked example)."""
    assert_close(calculate_altman_z_score(make_inputs("MET-025")), Decimal("2.386667"), TOL)


def test_altman_zero_total_liabilities_is_insufficient_data() -> None:
    """MET-025: total liabilities of zero (assets equal equity) is a zero denominator."""
    current = {
        "total_assets": Decimal("600"),
        "shareholders_equity": Decimal("600"),
        "retained_earnings": Decimal("300"),
        "operating_income": Decimal("200"),
        "revenue": Decimal("1000"),
        "shares_outstanding": Decimal("10.0"),
        "current_assets": Decimal("500"),
        "current_liabilities": Decimal("250"),
    }
    with pytest.raises(MetricUnavailable) as exc_info:
        calculate_altman_z_score(make_inputs("MET-025", current=current))
    assert exc_info.value.status == "insufficient_data"
    assert "total liabilities" in exc_info.value.reason


def test_sloan_matches_catalogue_example() -> None:
    """MET-026: (120 - 180) / 1450 = -4.1% (catalogue worked example)."""
    assert_close(calculate_sloan_accrual_ratio(make_inputs("MET-026")), Decimal("-0.041379"), TOL)


def test_sloan_missing_cash_flow_is_insufficient_data() -> None:
    """MET-026: missing operating cash flow means insufficient data."""
    current = {"net_income": Decimal("120"), "total_assets": Decimal("1500")}
    with pytest.raises(MetricUnavailable) as exc_info:
        calculate_sloan_accrual_ratio(make_inputs("MET-026", current=current))
    assert exc_info.value.status == "insufficient_data"
