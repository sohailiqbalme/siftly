"""Unit tests for M6 figure ids (FR-10, M6-01)."""

from datetime import date

import pytest

from app.modules.m6_evidence.domain.figure_ids import (
    finding_figure_id,
    metric_figure_id,
    peer_figure_id,
)

pytestmark = pytest.mark.unit


def test_metric_figure_id_names_metric_and_period() -> None:
    """A metric figure id names the metric and its period end."""
    assert metric_figure_id("MET-005", date(2024, 9, 30)) == "metric:MET-005:2024-09-30"


def test_finding_figure_id_names_the_rule() -> None:
    """A finding figure id names the rule that produced it."""
    assert finding_figure_id("RULE-001") == "finding:RULE-001"


def test_peer_figure_id_names_the_metric() -> None:
    """A peer figure id names the compared metric."""
    assert peer_figure_id("MET-005") == "peer:MET-005"


def test_figure_ids_are_distinct_across_kinds() -> None:
    """Metric, finding and peer ids never collide for the same metric."""
    assert (
        len(
            {
                metric_figure_id("MET-005", date(2024, 9, 30)),
                finding_figure_id("MET-005"),
                peer_figure_id("MET-005"),
            }
        )
        == 3
    )
