# m4_risk — unit tests for the RuleInputs helpers (FR-5).

from decimal import Decimal

import pytest

from app.modules.m4_risk.domain.inputs import (
    computed_value,
    metric_unavailable_reason,
    statement_item,
)
from tests.unit.m4_risk.example_inputs import make_inputs, make_metric

pytestmark = pytest.mark.unit


def test_computed_value_returns_the_value_when_computed() -> None:
    """A computed metric is usable by a rule."""
    assert computed_value(make_inputs(), "MET-009") == Decimal("2")


def test_computed_value_is_none_when_the_metric_is_unavailable() -> None:
    """A metric that did not compute is unavailable, never a guessed value."""
    inputs = make_inputs(
        metrics={
            "MET-009": make_metric(
                "MET-009", None, status="insufficient_data", reason="missing input"
            )
        }
    )
    assert computed_value(inputs, "MET-009") is None
    assert "insufficient_data" in metric_unavailable_reason(inputs, "MET-009")


def test_computed_value_is_none_when_the_metric_was_never_calculated() -> None:
    """A metric with no result at all is unavailable."""
    inputs = make_inputs(metrics={})
    assert computed_value(inputs, "MET-009") is None
    assert "not calculated" in metric_unavailable_reason(inputs, "MET-009")


def test_statement_item_returns_the_reported_item() -> None:
    """A reported statement item is readable by a rule."""
    assert statement_item(make_inputs().current_statement, "net_income") == Decimal("120")


def test_statement_item_is_none_when_not_reported() -> None:
    """An unreported statement item is None, never a guessed value."""
    assert statement_item(make_inputs().current_statement, "not_an_item") is None
    assert statement_item(None, "net_income") is None
