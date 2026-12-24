# m4_risk — unit tests for RULE-003 leverage risk (FR-5, FR-6).

from decimal import Decimal

import pytest

from app.modules.m4_risk.domain.rule_003_leverage import evaluate_leverage
from tests.unit.m4_risk.example_inputs import make_inputs, make_metric, set_thresholds

pytestmark = pytest.mark.unit


def test_leverage_fires_when_debt_to_equity_is_above_threshold() -> None:
    """RULE-003: debt-to-equity 0.667 is above the test threshold 0.5, so it fires."""
    finding = evaluate_leverage(
        make_inputs(thresholds=set_thresholds(max_debt_to_equity=Decimal("0.5")))
    )
    assert finding.rule_id == "RULE-003"
    assert finding.triggered is True
    assert "debt-to-equity 0.667 is above 0.5" in finding.reason


def test_leverage_fires_when_interest_coverage_is_below_threshold() -> None:
    """RULE-003: interest coverage 10 is below the test threshold 12, so it fires."""
    finding = evaluate_leverage(
        make_inputs(thresholds=set_thresholds(min_interest_coverage=Decimal("12")))
    )
    assert finding.triggered is True
    assert "interest coverage 10 is below 12" in finding.reason


def test_leverage_passes_when_both_legs_are_fine() -> None:
    """RULE-003: low debt and high coverage is a clean pass."""
    finding = evaluate_leverage(
        make_inputs(
            thresholds=set_thresholds(
                max_debt_to_equity=Decimal("2"), min_interest_coverage=Decimal("3")
            )
        )
    )
    assert finding.label == "neutral_observation"
    assert finding.triggered is False


def test_leverage_threshold_at_the_value_does_not_fire() -> None:
    """RULE-003: debt-to-equity equal to its threshold is not above it (edge case)."""
    finding = evaluate_leverage(
        make_inputs(thresholds=set_thresholds(max_debt_to_equity=Decimal("0.667")))
    )
    assert finding.triggered is False


def test_leverage_null_threshold_returns_no_judgement() -> None:
    """RULE-003: with both thresholds null, the finding states no judgement."""
    finding = evaluate_leverage(make_inputs())
    assert finding.label == "neutral_observation"
    assert finding.triggered is False
    assert "not set" in finding.reason
    assert "not set in config" in finding.reason
    assert "no risk judgement was made" in finding.reason


def test_leverage_missing_metric_is_insufficient_data() -> None:
    """RULE-003: a threshold-set rule with no metric cannot judge."""
    finding = evaluate_leverage(
        make_inputs(
            metrics={
                "MET-011": make_metric(
                    "MET-011", None, status="insufficient_data", reason="missing input"
                ),
                "MET-013": make_metric(
                    "MET-013", None, status="insufficient_data", reason="missing input"
                ),
            },
            thresholds=set_thresholds(
                max_debt_to_equity=Decimal("2"), min_interest_coverage=Decimal("3")
            ),
        )
    )
    assert finding.label == "neutral_observation"
    assert finding.triggered is False
    assert "Insufficient data" in finding.reason
    assert "MET-011" in finding.reason
    assert "MET-013" in finding.reason


def test_leverage_one_null_threshold_leg_is_not_evaluated() -> None:
    """Issue 7: one null leg reports not-evaluated; no clean pass claimed."""
    finding = evaluate_leverage(
        make_inputs(thresholds=set_thresholds(max_debt_to_equity=Decimal("2")))
    )
    assert finding.triggered is False
    assert "threshold not set" in finding.evidence.result
    assert "did not fire" not in finding.evidence.result
    assert "Not evaluated" in finding.reason
    assert "min_interest_coverage" in finding.reason
    assert "is not set, so no judgement was made" in finding.reason
