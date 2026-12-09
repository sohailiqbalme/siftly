# m4_risk — unit tests for RULE-002 profitability risk (FR-5, FR-6).

from decimal import Decimal

import pytest

from app.modules.m4_risk.domain.rule_002_profitability import evaluate_profitability
from tests.unit.m4_risk.example_inputs import make_inputs, make_metric, set_thresholds

pytestmark = pytest.mark.unit


def test_profitability_fires_when_net_margin_is_below_threshold() -> None:
    """RULE-002: net margin 0.12 is below the test threshold 0.15, so it fires."""
    finding = evaluate_profitability(
        make_inputs(thresholds=set_thresholds(min_net_margin=Decimal("0.15")))
    )
    assert finding.rule_id == "RULE-002"
    assert finding.triggered is True
    assert "net margin 0.12 is below 0.15" in finding.reason


def test_profitability_fires_when_net_income_is_negative() -> None:
    """RULE-002: negative net income fires even with the threshold set."""
    finding = evaluate_profitability(
        make_inputs(
            current_items={"net_income": Decimal("-5"), "revenue": Decimal("1000")},
            thresholds=set_thresholds(min_net_margin=Decimal("0.05")),
        )
    )
    assert finding.triggered is True
    assert "net income is negative (-5)" in finding.reason


def test_profitability_passes_when_margin_and_income_are_fine() -> None:
    """RULE-002: margin above the threshold and positive income is a clean pass."""
    finding = evaluate_profitability(
        make_inputs(thresholds=set_thresholds(min_net_margin=Decimal("0.05")))
    )
    assert finding.label == "neutral_observation"
    assert finding.triggered is False


def test_profitability_null_threshold_still_judges_negative_income() -> None:
    """RULE-002 (D1 refinement): negative income fires with a null threshold."""
    finding = evaluate_profitability(
        make_inputs(current_items={"net_income": Decimal("-5"), "revenue": Decimal("1000")})
    )
    assert finding.triggered is True
    assert "Net income is negative (-5)" in finding.reason
    assert "margin leg was not judged" in finding.reason


def test_profitability_null_threshold_and_positive_income_makes_no_judgement() -> None:
    """RULE-002: positive income with a null threshold judges nothing."""
    finding = evaluate_profitability(make_inputs())
    assert finding.label == "neutral_observation"
    assert finding.triggered is False
    assert "Net income is not negative (120)" in finding.reason
    assert "threshold is not set" in finding.reason


def test_profitability_null_threshold_and_missing_income_cannot_judge() -> None:
    """RULE-002: a null threshold plus no reported net income cannot judge."""
    finding = evaluate_profitability(make_inputs(current_items={"revenue": Decimal("1000")}))
    assert finding.label == "neutral_observation"
    assert finding.triggered is False
    assert "cannot judge" in finding.reason


def test_profitability_missing_margin_is_insufficient_data() -> None:
    """RULE-002: a threshold-set rule with no margin metric cannot judge."""
    finding = evaluate_profitability(
        make_inputs(
            metrics={
                "MET-005": make_metric(
                    "MET-005", None, status="insufficient_data", reason="missing input"
                )
            },
            current_items={"revenue": Decimal("1000")},
            thresholds=set_thresholds(min_net_margin=Decimal("0.05")),
        )
    )
    assert finding.label == "neutral_observation"
    assert finding.triggered is False
    assert "Insufficient data" in finding.reason
    assert "MET-005" in finding.reason
    assert "net_income" in finding.reason
