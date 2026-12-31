# m4_risk — T10A threshold-distance tests (synthetic TEST company only).
"""Distances exist only where a threshold is configured. The shipped
null-threshold cases use a test-only null set; set-threshold cases
build their ThresholdSet in the test only, never in config."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.contracts.risk import ThresholdDistance
from app.modules.m4_risk.domain.engine import evaluate_all_rules, evaluate_one_rule
from app.modules.m4_risk.domain.threshold_distance import threshold_distances_for
from tests.unit.m4_risk.example_inputs import (
    EXAMPLE_METRICS,
    make_inputs,
    make_metric,
    null_thresholds,
    set_thresholds,
)


def test_shipped_null_thresholds_show_no_distance_anywhere() -> None:
    """With every threshold null, no leg invents a limit or a distance."""
    findings = evaluate_all_rules(make_inputs(thresholds=null_thresholds()))
    assert len(findings) == 8
    for finding in findings:
        assert finding.threshold_distances, finding.rule_id
        for distance in finding.threshold_distances:
            assert distance.status in ("limit_not_set", "no_limit_for_this_check")
            assert distance.threshold is None
            assert distance.difference is None
            assert distance.percent_of_limit is None
            assert distance.direction is None


def test_no_limit_rules_say_so() -> None:
    """RULE-006–008 use no threshold: one honest no-limit entry each."""
    for rule_id in ("RULE-006", "RULE-007", "RULE-008"):
        finding = evaluate_one_rule(rule_id, make_inputs())
        assert len(finding.threshold_distances) == 1
        assert finding.threshold_distances[0].status == "no_limit_for_this_check"
        assert "does not use a set limit" in finding.evidence.inputs["distance:none"]


def test_distance_above_and_below_a_set_minimum() -> None:
    """TEST thresholds only: current 2 vs min 1.5; quick 1.4 vs min 1.75."""
    inputs = make_inputs(
        thresholds=set_thresholds(min_current_ratio=Decimal("1.5"), min_quick_ratio=Decimal("1.75"))
    )
    current, quick = threshold_distances_for("RULE-001", inputs)
    assert current.status == "distance_available"
    assert current.value == Decimal("2")
    assert current.threshold == Decimal("1.5")
    assert current.difference == Decimal("0.5")
    assert current.direction == "above_limit"
    assert current.percent_of_limit == Decimal("33.3333")
    assert quick.difference == Decimal("0.35")
    assert quick.direction == "below_limit"
    assert quick.percent_of_limit == Decimal("20.0000")


def test_distance_for_a_maximum_and_at_the_limit() -> None:
    """Debt-to-equity 0.667 vs TEST max 0.5 is above; equal value is at."""
    inputs = make_inputs(thresholds=set_thresholds(max_debt_to_equity=Decimal("0.5")))
    debt, coverage = threshold_distances_for("RULE-003", inputs)
    assert debt.direction == "above_limit"
    assert debt.difference == Decimal("0.167")
    # The other leg's threshold is still null: honest limit_not_set.
    assert coverage.status == "limit_not_set"
    assert coverage.threshold is None

    at_limit = make_inputs(
        metrics={**{m: make_metric(m, v) for m, v in EXAMPLE_METRICS.items()}},
        thresholds=set_thresholds(min_current_ratio=Decimal("2")),
    )
    (current, _quick) = threshold_distances_for("RULE-001", at_limit)
    assert current.direction == "at_limit"
    assert current.difference == Decimal("0")
    assert current.percent_of_limit == Decimal("0.0000")


def test_percent_margin_difference_and_zero_limit_percent() -> None:
    """Margin gap is in fraction units; a zero limit has no percent."""
    inputs = make_inputs(thresholds=set_thresholds(min_net_margin=Decimal("0.10")))
    (margin,) = threshold_distances_for("RULE-002", inputs)
    assert margin.value_kind == "percent"
    assert margin.difference == Decimal("0.02")
    assert margin.percent_of_limit == Decimal("20.0000")

    zero = make_inputs(thresholds=set_thresholds(min_net_margin=Decimal("0")))
    (zero_margin,) = threshold_distances_for("RULE-002", zero)
    assert zero_margin.status == "distance_available"
    assert zero_margin.difference == Decimal("0.12")
    assert zero_margin.percent_of_limit is None


def test_figure_not_available_fails_closed() -> None:
    """A set limit with no computed figure shows no distance."""
    metrics = {m: make_metric(m, v) for m, v in EXAMPLE_METRICS.items()}
    metrics["MET-009"] = make_metric(
        "MET-009", None, status="insufficient_data", reason="missing input"
    )
    inputs = make_inputs(
        metrics=metrics, thresholds=set_thresholds(min_current_ratio=Decimal("1.5"))
    )
    (current, _quick) = threshold_distances_for("RULE-001", inputs)
    assert current.status == "figure_not_available"
    assert current.threshold == Decimal("1.5")
    assert current.value is None
    assert current.difference is None


def test_margin_pressure_period_distance() -> None:
    """Falls-in-a-row count vs the TEST period limit; percent not shown."""
    from datetime import date

    falling = tuple(
        make_metric("MET-003", value, period_end=date(year, 9, 30))
        for year, value in zip(
            (2020, 2021, 2022, 2023, 2024),
            (
                Decimal("0.42"),
                Decimal("0.40"),
                Decimal("0.41"),
                Decimal("0.38"),
                Decimal("0.35"),
            ),
        )
    )
    inputs = make_inputs(
        metric_history={"MET-003": falling},
        thresholds=set_thresholds(consecutive_declining_periods=3),
    )
    gross, operating = threshold_distances_for("RULE-005", inputs)
    assert gross.status == "distance_available"
    assert gross.value == Decimal(2)
    assert gross.threshold == Decimal(3)
    assert gross.difference == Decimal(1)
    assert gross.direction == "below_limit"
    assert gross.percent_of_limit is None
    # Operating margin history has only 3 values: not enough to judge 3 falls.
    assert operating.status == "not_enough_periods"


def test_margin_pressure_not_enough_periods() -> None:
    """Too little history for the set limit: no distance from a partial count."""
    inputs = make_inputs(thresholds=set_thresholds(consecutive_declining_periods=5))
    for distance in threshold_distances_for("RULE-005", inputs):
        assert distance.status == "not_enough_periods"
        assert distance.threshold == Decimal(5)
        assert distance.value is None
        assert distance.difference is None


def test_evidence_inputs_back_every_distance() -> None:
    """A shown distance number carries its inputs in the Evidence record."""
    finding = evaluate_one_rule(
        "RULE-001",
        make_inputs(thresholds=set_thresholds(min_current_ratio=Decimal("1.5"))),
    )
    line = finding.evidence.inputs["distance:min_current_ratio"]
    assert "value 2" in line
    assert "set limit 1.5" in line
    assert "difference 0.5" in line
    assert "limit not set in config" in finding.evidence.inputs["distance:min_quick_ratio"]


def test_contract_rejects_dishonest_distance_shapes() -> None:
    """The contract itself refuses inconsistent or invented distances."""
    with pytest.raises(ValidationError):
        ThresholdDistance(
            metric_id="MET-009",
            threshold_key="min_current_ratio",
            limit_kind="minimum",
            status="limit_not_set",
            threshold=Decimal("1.5"),
        )
    with pytest.raises(ValidationError):
        ThresholdDistance(
            metric_id="MET-009",
            threshold_key="min_current_ratio",
            limit_kind="minimum",
            status="distance_available",
            value=Decimal("2"),
            threshold=Decimal("1.5"),
            difference=Decimal("9"),
            direction="above_limit",
        )
    with pytest.raises(ValidationError):
        ThresholdDistance(
            metric_id="MET-009",
            threshold_key="min_current_ratio",
            limit_kind="minimum",
            status="distance_available",
            value=Decimal("2"),
            threshold=Decimal("1.5"),
            difference=Decimal("0.5"),
            direction="below_limit",
        )
    with pytest.raises(ValidationError):
        ThresholdDistance(status="no_limit_for_this_check", value=Decimal("2"))


def test_percent_of_limit_rounds_half_up_not_half_even() -> None:
    """AUD-048i: single ROUND_HALF_UP convention at exact halves.

    Gap 0.987652 on an 8 limit is 12.34565% of the limit: half-up
    gives 12.3457, the Decimal context default (half-even) 12.3456.
    """
    inputs = make_inputs(
        metrics={
            **{m: make_metric(m, v) for m, v in EXAMPLE_METRICS.items()},
            "MET-009": make_metric("MET-009", Decimal("8.987652")),
        },
        thresholds=set_thresholds(min_current_ratio=Decimal("8")),
    )
    (current, _quick) = threshold_distances_for("RULE-001", inputs)
    assert current.percent_of_limit == Decimal("12.3457")
