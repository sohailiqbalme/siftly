"""Unit tests for the M6 evidence view lookup (FR-10, M6-05)."""

import pytest

from app.modules.m6_evidence.domain.evidence_view import find_figure_evidence
from tests.unit.m6_evidence.example_inputs import make_report

pytestmark = pytest.mark.unit


def test_evidence_view_returns_a_metric_figure() -> None:
    """The evidence view returns the full Evidence record for a metric figure."""
    report = make_report()
    evidence = find_figure_evidence(report, "metric:MET-005:2024-09-30")
    assert evidence is not None
    assert evidence.result == "0.120000"
    assert evidence.output_label == "system_calculated"
    assert evidence.source == "SEC_EDGAR"


def test_evidence_view_returns_a_finding_figure() -> None:
    """The evidence view returns the full Evidence record for a finding."""
    report = make_report()
    evidence = find_figure_evidence(report, "finding:RULE-001")
    assert evidence is not None
    assert evidence.result == "test rule result"
    assert evidence.output_label == "rule_produced"


def test_evidence_view_returns_a_peer_figure() -> None:
    """The evidence view returns the full Evidence record for a peer figure."""
    report = make_report()
    evidence = find_figure_evidence(report, "peer:MET-005")
    assert evidence is not None
    assert evidence.result == "0.100000"
    assert evidence.output_label == "system_calculated"


def test_evidence_view_returns_none_for_an_unknown_figure() -> None:
    """A figure id that is not in the report has no evidence view."""
    report = make_report()
    assert find_figure_evidence(report, "metric:MET-999:2024-09-30") is None
    assert find_figure_evidence(report, "finding:RULE-999") is None
    assert find_figure_evidence(report, "peer:MET-999") is None
    assert find_figure_evidence(report, "not-a-figure-id") is None
