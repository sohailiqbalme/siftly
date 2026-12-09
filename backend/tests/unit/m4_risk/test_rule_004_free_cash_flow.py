# m4_risk — unit tests for RULE-004 free cash flow risk (FR-5, FR-6).

from decimal import Decimal

import pytest

from app.modules.m4_risk.domain.rule_004_free_cash_flow import evaluate_free_cash_flow
from tests.unit.m4_risk.example_inputs import make_inputs, make_metric, set_thresholds

pytestmark = pytest.mark.unit


def test_free_cash_flow_fires_when_fcf_margin_is_below_threshold() -> None:
    """RULE-004: FCF margin 0.12 is below the test threshold 0.15, so it fires."""
    finding = evaluate_free_cash_flow(
        make_inputs(thresholds=set_thresholds(min_fcf_margin=Decimal("0.15")))
    )
    assert finding.rule_id == "RULE-004"
    assert finding.triggered is True
    assert "FCF margin 0.12 is below 0.15" in finding.reason


def test_free_cash_flow_fires_when_fcf_is_negative() -> None:
    """RULE-004: negative free cash flow fires even with the threshold set."""
    finding = evaluate_free_cash_flow(
        make_inputs(
            metrics={
                "MET-015": make_metric("MET-015", Decimal("-10")),
                "MET-016": make_metric("MET-016", Decimal("-0.01")),
            },
            thresholds=set_thresholds(min_fcf_margin=Decimal("0.05")),
        )
    )
    assert finding.triggered is True
    assert "free cash flow is negative (-10)" in finding.reason


def test_free_cash_flow_passes_when_fcf_and_margin_are_fine() -> None:
    """RULE-004: positive FCF and margin above the threshold is a clean pass."""
    finding = evaluate_free_cash_flow(
        make_inputs(thresholds=set_thresholds(min_fcf_margin=Decimal("0.05")))
    )
    assert finding.label == "neutral_observation"
    assert finding.triggered is False


def test_free_cash_flow_null_threshold_still_judges_negative_fcf() -> None:
    """RULE-004 (D1 refinement): negative FCF fires with a null threshold."""
    finding = evaluate_free_cash_flow(
        make_inputs(
            metrics={
                "MET-015": make_metric("MET-015", Decimal("-10")),
                "MET-016": make_metric("MET-016", Decimal("-0.01")),
            }
        )
    )
    assert finding.triggered is True
    assert "Free cash flow is negative (-10)" in finding.reason
    assert "margin leg was not judged" in finding.reason


def test_free_cash_flow_null_threshold_and_positive_fcf_makes_no_judgement() -> None:
    """RULE-004: positive FCF with a null threshold judges nothing."""
    finding = evaluate_free_cash_flow(make_inputs())
    assert finding.label == "neutral_observation"
    assert finding.triggered is False
    assert "Free cash flow is not negative (120)" in finding.reason
    assert "threshold is not set" in finding.reason


def test_free_cash_flow_null_threshold_and_missing_fcf_cannot_judge() -> None:
    """RULE-004: a null threshold plus no calculated FCF cannot judge."""
    finding = evaluate_free_cash_flow(
        make_inputs(
            metrics={
                "MET-015": make_metric(
                    "MET-015", None, status="insufficient_data", reason="missing input"
                ),
                "MET-016": make_metric(
                    "MET-016", None, status="insufficient_data", reason="missing input"
                ),
            }
        )
    )
    assert finding.label == "neutral_observation"
    assert finding.triggered is False
    assert "cannot judge" in finding.reason


def test_free_cash_flow_missing_margin_is_insufficient_data() -> None:
    """RULE-004: a threshold-set rule with no margin metric cannot judge."""
    finding = evaluate_free_cash_flow(
        make_inputs(
            metrics={
                "MET-015": make_metric("MET-015", Decimal("120")),
                "MET-016": make_metric(
                    "MET-016", None, status="insufficient_data", reason="missing input"
                ),
            },
            thresholds=set_thresholds(min_fcf_margin=Decimal("0.05")),
        )
    )
    assert finding.label == "neutral_observation"
    assert finding.triggered is False
    assert "Insufficient data" in finding.reason
    assert "MET-016" in finding.reason
