# m4_risk — unit tests for RULE-001 liquidity risk (FR-5, FR-6).

from decimal import Decimal

import pytest

from app.modules.m4_risk.domain.rule_001_liquidity import evaluate_liquidity
from tests.unit.m4_risk.example_inputs import make_inputs, make_metric, set_thresholds

pytestmark = pytest.mark.unit


def test_liquidity_fires_when_current_ratio_is_below_threshold() -> None:
    """RULE-001: current ratio 2 is below the test threshold 2.5, so it fires."""
    finding = evaluate_liquidity(
        make_inputs(thresholds=set_thresholds(min_current_ratio=Decimal("2.5")))
    )
    assert finding.rule_id == "RULE-001"
    assert finding.label == "risk_finding"
    assert finding.triggered is True
    assert "current ratio 2 is below 2.5" in finding.reason
    assert finding.evidence.output_label == "rule_produced"


def test_liquidity_fires_when_quick_ratio_is_below_threshold() -> None:
    """RULE-001: quick ratio 1.4 is below the test threshold 1.5, so it fires."""
    finding = evaluate_liquidity(
        make_inputs(thresholds=set_thresholds(min_quick_ratio=Decimal("1.5")))
    )
    assert finding.triggered is True
    assert "quick ratio 1.4 is below 1.5" in finding.reason


def test_liquidity_passes_when_ratios_are_above_threshold() -> None:
    """RULE-001: both ratios above their test thresholds is a clean pass."""
    finding = evaluate_liquidity(
        make_inputs(
            thresholds=set_thresholds(
                min_current_ratio=Decimal("1.5"), min_quick_ratio=Decimal("1")
            )
        )
    )
    assert finding.label == "neutral_observation"
    assert finding.triggered is False
    assert "did not fire" in finding.evidence.result


def test_liquidity_threshold_at_the_ratio_does_not_fire() -> None:
    """RULE-001: a ratio equal to its threshold is not below it (edge case)."""
    finding = evaluate_liquidity(
        make_inputs(thresholds=set_thresholds(min_current_ratio=Decimal("2")))
    )
    assert finding.triggered is False


def test_liquidity_null_threshold_returns_no_judgement() -> None:
    """RULE-001: with both thresholds null, the finding states no judgement."""
    finding = evaluate_liquidity(make_inputs())
    assert finding.label == "neutral_observation"
    assert finding.triggered is False
    assert "not set" in finding.reason
    assert "not set in config" in finding.reason
    assert "no risk judgement was made" in finding.reason
    assert finding.threshold_version == "0.1.0-provisional"


def test_liquidity_missing_metric_is_insufficient_data() -> None:
    """RULE-001: a threshold-set rule with no metric cannot judge."""
    finding = evaluate_liquidity(
        make_inputs(
            metrics={
                "MET-009": make_metric(
                    "MET-009", None, status="insufficient_data", reason="missing input"
                ),
                "MET-010": make_metric(
                    "MET-010", None, status="insufficient_data", reason="missing input"
                ),
            },
            thresholds=set_thresholds(
                min_current_ratio=Decimal("1.5"), min_quick_ratio=Decimal("1")
            ),
        )
    )
    assert finding.label == "neutral_observation"
    assert finding.triggered is False
    assert "Insufficient data" in finding.reason
    assert "MET-009" in finding.reason
    assert "MET-010" in finding.reason


def test_liquidity_fires_on_one_leg_and_names_the_missing_leg() -> None:
    """RULE-001: a fired leg fires the rule even when the other leg is missing."""
    finding = evaluate_liquidity(
        make_inputs(
            metrics={
                "MET-009": make_metric("MET-009", Decimal("1")),
                "MET-010": make_metric(
                    "MET-010", None, status="insufficient_data", reason="missing input"
                ),
            },
            thresholds=set_thresholds(
                min_current_ratio=Decimal("1.5"), min_quick_ratio=Decimal("1")
            ),
        )
    )
    assert finding.triggered is True
    assert "current ratio 1 is below 1.5" in finding.reason
    assert "Not judged" in finding.reason


def test_liquidity_one_null_threshold_leg_is_not_evaluated() -> None:
    """Issue 7: one null leg reports not-evaluated; no clean pass claimed."""
    finding = evaluate_liquidity(
        make_inputs(thresholds=set_thresholds(min_current_ratio=Decimal("1.5")))
    )
    assert finding.triggered is False
    assert "threshold not set" in finding.evidence.result
    assert "did not fire" not in finding.evidence.result
    assert "Not evaluated" in finding.reason
    assert "min_quick_ratio" in finding.reason
    assert "is not set, so no judgement was made" in finding.reason


def test_liquidity_fired_leg_still_names_the_not_evaluated_leg() -> None:
    """Issue 7: the set leg may fire; the null leg is named not evaluated."""
    finding = evaluate_liquidity(
        make_inputs(thresholds=set_thresholds(min_current_ratio=Decimal("2.5")))
    )
    assert finding.triggered is True
    assert "Not evaluated" in finding.reason
    assert "min_quick_ratio" in finding.reason
