# m4_risk — unit tests for RULE-005 margin pressure (FR-5, FR-6).

from datetime import date
from decimal import Decimal

import pytest

from app.contracts.metrics import MetricResult
from app.modules.m4_risk.domain.rule_005_margin_pressure import evaluate_margin_pressure
from tests.unit.m4_risk.example_inputs import (
    PERIOD_END,
    PRIOR2_END,
    PRIOR_END,
    make_inputs,
    make_metric,
    set_thresholds,
)

pytestmark = pytest.mark.unit

ENDS = (PRIOR2_END, PRIOR_END, PERIOD_END)


def _history(
    metric_id: str, values: tuple[Decimal, Decimal, Decimal]
) -> dict[str, tuple[MetricResult, ...]]:
    """One margin history, oldest first, over the three TEST periods."""
    return {
        metric_id: tuple(
            make_metric(metric_id, value, period_end=end) for value, end in zip(values, ENDS)
        )
    }


def test_margin_pressure_fires_on_two_consecutive_falls() -> None:
    """RULE-005: gross margin 0.40 -> 0.38 -> 0.35 is 2 falls, so it fires at N=2."""
    finding = evaluate_margin_pressure(
        make_inputs(
            metric_history=_history("MET-003", (Decimal("0.40"), Decimal("0.38"), Decimal("0.35"))),
            thresholds=set_thresholds(consecutive_declining_periods=2),
        )
    )
    assert finding.rule_id == "RULE-005"
    assert finding.triggered is True
    assert "gross margin fell 2 period(s) in a row (needs 2)" in finding.reason
    assert finding.affected_periods == [PRIOR2_END, PRIOR_END, PERIOD_END]


def test_margin_pressure_does_not_fire_on_one_fall() -> None:
    """RULE-005: one fall (0.38 -> 0.40 -> 0.39) is not 2 in a row."""
    finding = evaluate_margin_pressure(
        make_inputs(
            metric_history=_history("MET-003", (Decimal("0.38"), Decimal("0.40"), Decimal("0.39"))),
            thresholds=set_thresholds(consecutive_declining_periods=2),
        )
    )
    assert finding.label == "neutral_observation"
    assert finding.triggered is False
    assert "gross margin fell 1 consecutive period(s) in a row (needs 2)" in finding.reason


def test_margin_pressure_needs_one_more_value_than_the_count() -> None:
    """RULE-005: N=3 needs 4 computed values; 3 values cannot judge."""
    finding = evaluate_margin_pressure(
        make_inputs(
            metric_history={
                **_history("MET-003", (Decimal("0.40"), Decimal("0.38"), Decimal("0.35"))),
                **_history("MET-004", (Decimal("0.20"), Decimal("0.18"), Decimal("0.15"))),
            },
            thresholds=set_thresholds(consecutive_declining_periods=3),
        )
    )
    assert finding.label == "neutral_observation"
    assert finding.triggered is False
    assert "Insufficient data" in finding.reason
    assert "needs 4 to judge 3 falls" in finding.reason


def test_margin_pressure_null_threshold_returns_no_judgement() -> None:
    """RULE-005: with the period count null, the finding states no judgement."""
    finding = evaluate_margin_pressure(
        make_inputs(
            metric_history=_history("MET-003", (Decimal("0.40"), Decimal("0.38"), Decimal("0.35")))
        )
    )
    assert finding.label == "neutral_observation"
    assert finding.triggered is False
    assert "not set" in finding.reason
    assert "not set in config" in finding.reason
    assert "no risk judgement was made" in finding.reason


def test_margin_pressure_fires_on_operating_margin_only() -> None:
    """RULE-005: a falling operating margin fires even when gross margin rises."""
    finding = evaluate_margin_pressure(
        make_inputs(
            metric_history=_history("MET-004", (Decimal("0.20"), Decimal("0.18"), Decimal("0.15"))),
            thresholds=set_thresholds(consecutive_declining_periods=2),
        )
    )
    assert finding.triggered is True
    assert "operating margin fell 2 period(s) in a row" in finding.reason


def test_margin_pressure_flat_margin_does_not_count_as_a_fall() -> None:
    """RULE-005: a flat margin (0.38 -> 0.38) breaks the falling run."""
    finding = evaluate_margin_pressure(
        make_inputs(
            metric_history=_history("MET-003", (Decimal("0.40"), Decimal("0.38"), Decimal("0.38"))),
            thresholds=set_thresholds(consecutive_declining_periods=2),
        )
    )
    assert finding.triggered is False
    assert "gross margin fell 0 consecutive period(s) in a row" in finding.reason


def test_margin_pressure_skips_uncomputed_periods() -> None:
    """RULE-005: only computed values count; an unavailable period is skipped."""
    history: dict[str, tuple[MetricResult, ...]] = {
        "MET-003": (
            make_metric("MET-003", Decimal("0.40"), period_end=PRIOR2_END),
            make_metric(
                "MET-003",
                None,
                period_end=PRIOR_END,
                status="insufficient_data",
                reason="missing input",
            ),
            make_metric("MET-003", Decimal("0.35"), period_end=PERIOD_END),
        ),
        "MET-004": (
            make_metric("MET-004", Decimal("0.20"), period_end=PRIOR2_END),
            make_metric("MET-004", Decimal("0.22"), period_end=PRIOR_END),
            make_metric("MET-004", Decimal("0.24"), period_end=PERIOD_END),
        ),
    }
    finding = evaluate_margin_pressure(
        make_inputs(
            metric_history=history,
            thresholds=set_thresholds(consecutive_declining_periods=2),
        )
    )
    # Gross margin has only 2 computed values, needs 3: insufficient for that
    # leg; operating margin rises, so the rule does not fire.
    assert finding.triggered is False
    assert "MET-003 has 2 computed value(s)" in finding.reason
    assert date(2024, 9, 30) in finding.affected_periods


def test_margin_pressure_evidence_carries_the_counts_its_reason_names() -> None:
    """RULE-005: values held, values needed and falls in a row are all
    named in the reason, so all of them are Evidence inputs."""
    finding = evaluate_margin_pressure(
        make_inputs(
            metric_history={
                **_history("MET-003", (Decimal("0.40"), Decimal("0.38"), Decimal("0.35"))),
                **_history("MET-004", (Decimal("0.20"), Decimal("0.18"), Decimal("0.15"))),
            },
            thresholds=set_thresholds(consecutive_declining_periods=3),
        )
    )
    assert "MET-003 has 3 computed value(s), needs 4 to judge 3 falls" in finding.reason
    evidence_inputs = finding.evidence.inputs
    assert evidence_inputs["MET-003 computed value count"] == "3"
    assert evidence_inputs["MET-004 computed value count"] == "3"
    assert evidence_inputs["computed values needed to judge"] == "4"
    assert evidence_inputs["threshold:consecutive_declining_periods"] == "3"
    assert evidence_inputs["MET-003 consecutive declines"] == "2"
    assert evidence_inputs["MET-004 consecutive declines"] == "2"
