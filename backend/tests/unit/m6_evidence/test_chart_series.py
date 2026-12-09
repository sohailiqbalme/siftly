"""Unit tests for M6 chart-ready series (FR-10, M6-06)."""

from datetime import date
from decimal import Decimal

import pytest

from app.modules.m6_evidence.domain.chart_series import build_chart_series
from tests.unit.m6_evidence.example_inputs import (
    PERIOD_2023,
    PERIOD_2024,
    make_metric,
)

pytestmark = pytest.mark.unit


def test_series_groups_periods_ascending_with_values_and_labels() -> None:
    """One series per metric: periods ascend, values and labels line up."""
    results = [
        make_metric("MET-005", Decimal("0.120000"), period_end=PERIOD_2024),
        make_metric("MET-005", Decimal("0.100000"), period_end=PERIOD_2023),
        make_metric("MET-001", Decimal("1000.0000"), period_end=PERIOD_2024),
    ]
    series = build_chart_series(results)
    assert [item.metric_id for item in series] == ["MET-001", "MET-005"]
    metric_series = series[1]
    assert metric_series.periods == [PERIOD_2023, PERIOD_2024]
    assert metric_series.values == [Decimal("0.100000"), Decimal("0.120000")]
    assert metric_series.labels == ["2023-09-30", "2024-09-30"]
    assert metric_series.name == "Test MET-005"
    assert metric_series.unit == "ratio"


def test_series_carries_null_for_an_unavailable_period() -> None:
    """A period where the metric is unavailable carries a null value."""
    results = [
        make_metric(
            "MET-005", None, period_end=PERIOD_2023, status="insufficient_data", reason="no data"
        ),
        make_metric("MET-005", Decimal("0.120000"), period_end=PERIOD_2024),
    ]
    series = build_chart_series(results)
    assert len(series) == 1
    assert series[0].values == [None, Decimal("0.120000")]
    assert series[0].periods == [PERIOD_2023, PERIOD_2024]


def test_metric_with_no_computed_value_gets_no_series() -> None:
    """A metric that is never computed gets no series — its rows stay in the table."""
    results = [
        make_metric(
            "MET-013", None, period_end=PERIOD_2023, status="insufficient_data", reason="no data"
        ),
        make_metric(
            "MET-013", None, period_end=PERIOD_2024, status="insufficient_data", reason="no data"
        ),
        make_metric("MET-005", Decimal("0.120000"), period_end=PERIOD_2024),
    ]
    series = build_chart_series(results)
    assert [item.metric_id for item in series] == ["MET-005"]


def test_empty_results_build_no_series() -> None:
    """No metric results means no chart series."""
    assert build_chart_series([]) == []


def test_series_name_and_unit_come_from_the_latest_period() -> None:
    """Name and unit are taken from the latest period's row."""
    results = [
        make_metric("MET-005", Decimal("0.100000"), period_end=date(2023, 9, 30)),
        make_metric("MET-005", Decimal("0.120000"), period_end=date(2024, 9, 30)),
    ]
    series = build_chart_series(results)
    assert series[0].name == "Test MET-005"
    assert series[0].unit == "ratio"
