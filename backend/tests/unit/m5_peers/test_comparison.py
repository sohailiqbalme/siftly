# m5_peers — unit tests for the one-metric comparison (FR-8).

from datetime import date
from decimal import Decimal

import pytest

from app.modules.m5_peers.domain.comparison import compare_all_metrics, compare_one_metric
from tests.unit.m5_peers.example_inputs import PERIOD_END, make_inputs, make_peer

pytestmark = pytest.mark.unit


def test_target_above_median_with_odd_peer_count() -> None:
    """Target 0.30 vs peers 0.10/0.12/0.20: median 0.12, range 0.10–0.20, above."""
    outcome = compare_one_metric(
        make_inputs(
            Decimal("0.30"),
            [Decimal("0.10"), Decimal("0.12"), Decimal("0.20")],
        )
    )
    assert outcome.status == "comparable"
    assert outcome.peer_median == Decimal("0.12")
    assert outcome.peer_min == Decimal("0.10")
    assert outcome.peer_max == Decimal("0.20")
    assert outcome.difference == Decimal("0.18")
    assert outcome.target_position == "above_median"
    assert outcome.fiscal_year_mismatch_flagged is False
    assert [value.status for value in outcome.peer_values] == ["comparable"] * 3


def test_target_below_median() -> None:
    """Target 0.05 vs peers 0.10/0.12/0.20: below the median."""
    outcome = compare_one_metric(
        make_inputs(
            Decimal("0.05"),
            [Decimal("0.10"), Decimal("0.12"), Decimal("0.20")],
        )
    )
    assert outcome.target_position == "below_median"
    assert outcome.difference == Decimal("-0.07")


def test_target_at_median() -> None:
    """Target equal to the peer median: at the median, difference zero."""
    outcome = compare_one_metric(
        make_inputs(
            Decimal("0.12"),
            [Decimal("0.10"), Decimal("0.12"), Decimal("0.20")],
        )
    )
    assert outcome.target_position == "at_median"
    assert outcome.difference == Decimal("0")


def test_even_peer_count_median_is_mean_of_two_middle_values() -> None:
    """Four peers 0.10/0.12/0.20/0.30: median is 0.16, target 0.16 is at it."""
    outcome = compare_one_metric(
        make_inputs(
            Decimal("0.16"),
            [Decimal("0.10"), Decimal("0.12"), Decimal("0.20"), Decimal("0.30")],
        )
    )
    assert outcome.peer_median == Decimal("0.16")
    assert outcome.target_position == "at_median"


def test_one_peer_reports_insufficient_peers() -> None:
    """One peer is below the minimum of 3: no median, reason names the count."""
    outcome = compare_one_metric(make_inputs(Decimal("0.12"), [Decimal("0.10")]))
    assert outcome.status == "insufficient_peers"
    assert outcome.peer_median is None
    assert outcome.peer_min is None
    assert outcome.peer_max is None
    assert "1 eligible peer(s) of 1 supplied" in outcome.reason
    assert "at least 3" in outcome.reason


def test_two_peers_reports_insufficient_peers() -> None:
    """Two peers are below the minimum of 3: no median is computed."""
    outcome = compare_one_metric(make_inputs(Decimal("0.12"), [Decimal("0.10"), Decimal("0.20")]))
    assert outcome.status == "insufficient_peers"
    assert outcome.peer_median is None


def test_zero_peers_reports_insufficient_peers() -> None:
    """No peers at all: insufficient_peers with count 0, never a median."""
    outcome = compare_one_metric(make_inputs(Decimal("0.12"), []))
    assert outcome.status == "insufficient_peers"
    assert "0 eligible peer(s) of 0 supplied" in outcome.reason


def test_target_not_applicable_reports_not_comparable() -> None:
    """Target metric not_applicable: not_comparable, no median or range."""
    outcome = compare_one_metric(
        make_inputs(
            None,
            [Decimal("0.10"), Decimal("0.12"), Decimal("0.20")],
            target_status="not_applicable",
            target_reason="MET-005 does not apply to the Technology sector.",
        )
    )
    assert outcome.status == "not_comparable"
    assert outcome.target_position == "not_comparable"
    assert outcome.peer_median is None
    assert "not_applicable" in outcome.reason


def test_target_insufficient_data_reports_not_comparable() -> None:
    """Target metric insufficient_data: not_comparable with the M3 reason."""
    outcome = compare_one_metric(
        make_inputs(
            None,
            [Decimal("0.10"), Decimal("0.12"), Decimal("0.20")],
            target_status="insufficient_data",
            target_reason="missing input 'revenue' for MET-005",
        )
    )
    assert outcome.status == "not_comparable"
    assert "insufficient_data" in outcome.reason


def test_peer_not_applicable_reports_not_comparable() -> None:
    """AUD-022: one peer not_applicable is excluded with a reason; with only
    2 eligible peers left the metric is insufficient_peers, not aborted."""
    outcome = compare_one_metric(
        make_inputs(
            Decimal("0.12"),
            [Decimal("0.10"), None, Decimal("0.20")],
            peer_statuses=["computed", "not_applicable", "computed"],
        )
    )
    assert outcome.status == "insufficient_peers"
    assert outcome.peer_median is None
    assert outcome.eligible_peer_count == 2
    assert outcome.excluded_peer_count == 1
    assert "comp-peer-2" in outcome.reason
    assert outcome.peer_values[1].status == "not_comparable"


def test_peer_insufficient_data_reports_not_comparable() -> None:
    """AUD-022: one peer insufficient_data is excluded; 2 eligible < minimum."""
    outcome = compare_one_metric(
        make_inputs(
            Decimal("0.12"),
            [Decimal("0.10"), None, Decimal("0.20")],
            peer_statuses=["computed", "insufficient_data", "computed"],
        )
    )
    assert outcome.status == "insufficient_peers"
    assert outcome.eligible_peer_count == 2
    assert outcome.peer_values[1].status == "insufficient_data"


def test_target_unavailable_beats_insufficient_peers() -> None:
    """Target unavailable with only one peer: not_comparable, not insufficient_peers."""
    outcome = compare_one_metric(
        make_inputs(
            None,
            [Decimal("0.10")],
            target_status="insufficient_data",
            target_reason="missing input 'revenue' for MET-005",
        )
    )
    assert outcome.status == "not_comparable"


def test_fiscal_year_end_difference_is_flagged() -> None:
    """A peer with a different fiscal year-end month flags the comparison."""
    outcome = compare_one_metric(
        make_inputs(
            Decimal("0.12"),
            [Decimal("0.10"), Decimal("0.12"), Decimal("0.20")],
            peer_fiscal_months=[9, 12, 9],
        )
    )
    assert outcome.fiscal_year_mismatch_flagged is True


def test_matched_period_difference_is_flagged() -> None:
    """A peer matched on an earlier period flags the comparison."""
    outcome = compare_one_metric(
        make_inputs(
            Decimal("0.12"),
            [Decimal("0.10"), Decimal("0.12"), Decimal("0.20")],
            peer_period_ends=[PERIOD_END, date(2023, 9, 30), PERIOD_END],
        )
    )
    assert outcome.fiscal_year_mismatch_flagged is True


def test_market_data_date_difference_is_flagged() -> None:
    """A peer with a different market-data date flags the comparison."""
    outcome = compare_one_metric(
        make_inputs(
            Decimal("0.12"),
            [Decimal("0.10"), Decimal("0.12"), Decimal("0.20")],
            peer_price_dates=[date(2024, 9, 27), date(2024, 9, 26), date(2024, 9, 27)],
        )
    )
    assert outcome.fiscal_year_mismatch_flagged is True


def test_peer_with_no_market_data_date_is_flagged() -> None:
    """A peer with no stored price bar has no market-data date: flagged."""
    outcome = compare_one_metric(
        make_inputs(
            Decimal("0.12"),
            [Decimal("0.10"), Decimal("0.12"), Decimal("0.20")],
            peer_price_dates=[date(2024, 9, 27), None, date(2024, 9, 27)],
        )
    )
    assert outcome.fiscal_year_mismatch_flagged is True


def test_compare_all_metrics_returns_one_comparison_per_metric_in_order() -> None:
    """Two metric bundles in: two comparisons out, in the same order."""
    first = make_inputs(Decimal("0.12"), [Decimal("0.10"), Decimal("0.12")])
    second = make_inputs(Decimal("2"), [Decimal("1"), Decimal("2")], metric_id="MET-009")
    comparisons = compare_all_metrics((first, second))
    assert [comparison.metric_id for comparison in comparisons] == ["MET-005", "MET-009"]
    assert comparisons[0].status == "insufficient_peers"
    assert comparisons[1].status == "insufficient_peers"
    assert all(
        comparison.evidence.output_label == "system_calculated" for comparison in comparisons
    )


def test_peer_value_carries_period_and_price_date() -> None:
    """Each peer value carries its matched period end and market-data date."""
    outcome = compare_one_metric(
        make_inputs(
            Decimal("0.12"),
            [Decimal("0.10"), Decimal("0.12"), Decimal("0.20")],
        )
    )
    assert all(value.period_end == PERIOD_END for value in outcome.peer_values)
    assert all(value.price_date == date(2024, 9, 27) for value in outcome.peer_values)
    assert [value.ticker for value in outcome.peer_values] == [
        "TEST-1",
        "TEST-2",
        "TEST-3",
    ]
    assert make_peer("comp-peer-9", Decimal("0.5")).ticker == "TEST-9"
