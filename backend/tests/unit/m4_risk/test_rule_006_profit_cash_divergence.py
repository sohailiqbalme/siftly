# m4_risk — unit tests for RULE-006 profit/cash divergence (FR-5).

from decimal import Decimal

import pytest

from app.modules.m4_risk.domain.rule_006_profit_cash_divergence import (
    evaluate_profit_cash_divergence,
)
from tests.unit.m4_risk.example_inputs import PRIOR_END, make_inputs

pytestmark = pytest.mark.unit


def test_divergence_fires_when_income_rises_and_cash_falls() -> None:
    """RULE-006: net income 100 -> 120 and cash 160 -> 150 fires."""
    finding = evaluate_profit_cash_divergence(
        make_inputs(
            current_items={"net_income": Decimal("120"), "operating_cash_flow": Decimal("150")},
            prior_items={"net_income": Decimal("100"), "operating_cash_flow": Decimal("160")},
        )
    )
    assert finding.rule_id == "RULE-006"
    assert finding.triggered is True
    assert "Net income rose from 100 to 120" in finding.reason
    assert "operating cash flow fell from 160 to 150" in finding.reason
    assert finding.affected_periods == [PRIOR_END, finding.period_end]


def test_divergence_does_not_fire_when_both_rise() -> None:
    """RULE-006: income and cash both rising is a clean pass."""
    finding = evaluate_profit_cash_divergence(
        make_inputs(
            current_items={"net_income": Decimal("120"), "operating_cash_flow": Decimal("180")},
            prior_items={"net_income": Decimal("100"), "operating_cash_flow": Decimal("160")},
        )
    )
    assert finding.label == "neutral_observation"
    assert finding.triggered is False


def test_divergence_does_not_fire_when_both_fall() -> None:
    """RULE-006: income falling with cash falling does not fire."""
    finding = evaluate_profit_cash_divergence(
        make_inputs(
            current_items={"net_income": Decimal("90"), "operating_cash_flow": Decimal("150")},
            prior_items={"net_income": Decimal("100"), "operating_cash_flow": Decimal("160")},
        )
    )
    assert finding.triggered is False


def test_divergence_flat_income_does_not_fire() -> None:
    """RULE-006: flat net income is not a rise, so it does not fire."""
    finding = evaluate_profit_cash_divergence(
        make_inputs(
            current_items={"net_income": Decimal("100"), "operating_cash_flow": Decimal("150")},
            prior_items={"net_income": Decimal("100"), "operating_cash_flow": Decimal("160")},
        )
    )
    assert finding.triggered is False


def test_divergence_missing_cash_flow_is_insufficient_data() -> None:
    """RULE-006: a missing prior cash-flow figure cannot be judged."""
    finding = evaluate_profit_cash_divergence(
        make_inputs(prior_items={"net_income": Decimal("100")})
    )
    assert finding.label == "neutral_observation"
    assert finding.triggered is False
    assert "Insufficient data" in finding.reason
    assert "operating_cash_flow was not reported for last period" in finding.reason


def test_divergence_with_no_prior_period_statement_is_insufficient_data() -> None:
    """m-T09: RULE-006 with no prior-period statement at all cannot be judged."""
    import dataclasses

    from tests.unit.m4_risk.example_inputs import make_inputs

    inputs = dataclasses.replace(make_inputs(), prior_statement=None)
    finding = evaluate_profit_cash_divergence(inputs)
    assert finding.rule_id == "RULE-006"
    assert finding.triggered is False
    assert "Insufficient data" in finding.reason
    assert "no prior-period statement" in finding.reason


def test_divergence_with_no_current_cash_flow_is_insufficient_data() -> None:
    """m-T09: RULE-006 with no current-period cash flow cannot be judged."""
    finding = evaluate_profit_cash_divergence(
        make_inputs(
            current_items={"net_income": Decimal("120")},
            prior_items={"net_income": Decimal("100"), "operating_cash_flow": Decimal("160")},
        )
    )
    assert finding.triggered is False
    assert "Insufficient data" in finding.reason
    assert "operating_cash_flow was not reported for this period" in finding.reason
