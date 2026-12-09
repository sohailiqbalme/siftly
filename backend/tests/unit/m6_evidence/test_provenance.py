"""Unit tests for the M6 provenance completeness check (FR-9, M6-03)."""

from decimal import Decimal

import pytest

from app.contracts.evidence import Evidence
from app.modules.m6_evidence.domain.provenance import (
    check_evidence,
    collect_provenance_gaps,
)
from tests.unit.m6_evidence.example_inputs import (
    make_comparison,
    make_evidence,
    make_finding,
    make_metric,
    make_peer_metric,
)

pytestmark = pytest.mark.unit


def test_complete_evidence_passes() -> None:
    """A complete Evidence record with a matching result has no gap."""
    assert check_evidence(make_evidence(result="0.120000"), expected_result="0.120000") is None


def test_missing_evidence_is_a_gap() -> None:
    """A figure with no Evidence record at all is listed, never filled in."""
    assert check_evidence(None, expected_result="0.120000") == "evidence missing"


def test_empty_evidence_field_is_a_gap() -> None:
    """An Evidence record with an empty required field is incomplete."""
    empty_formula = make_evidence(result="0.120000").model_copy(update={"formula": ""})
    assert check_evidence(empty_formula, expected_result="0.120000") == (
        "evidence field 'formula' is empty"
    )
    empty_source = make_evidence(result="0.120000").model_copy(update={"source": "   "})
    assert check_evidence(empty_source, expected_result="0.120000") == (
        "evidence field 'source' is empty"
    )


def test_result_mismatch_is_a_gap() -> None:
    """Evidence whose result does not match the figure value is incomplete."""
    evidence = make_evidence(result="0.990000")
    assert check_evidence(evidence, expected_result="0.120000") == (
        "evidence result '0.990000' does not match the figure value '0.120000'"
    )


def test_result_match_uses_the_stored_precision() -> None:
    """Trailing zeros and sub-precision remainders are the same stored figure."""
    assert check_evidence(make_evidence(result="0.12"), expected_result="0.120000") is None
    assert (
        check_evidence(
            make_evidence(result="0.1111111111111111111111111111"),
            expected_result="0.111111",
        )
        is None
    )
    assert (
        check_evidence(make_evidence(result="0.111112"), expected_result="0.111111")
        == "evidence result '0.111112' does not match the figure value '0.111111'"
    )
    assert (
        check_evidence(make_evidence(result="insufficient_data"), expected_result="computed")
        == "evidence result 'insufficient_data' does not match the figure value 'computed'"
    )


def test_finding_carries_no_value_match() -> None:
    """A finding's result is free text, so no value match is asserted for it."""
    assert check_evidence(make_evidence(result="test rule result"), expected_result=None) is None


def test_collect_gaps_is_empty_for_a_complete_set() -> None:
    """Complete metrics, findings and peer comparisons produce no gaps."""
    gaps = collect_provenance_gaps(
        [make_metric("MET-005", Decimal("0.120000"))],
        [make_finding()],
        make_comparison(),
    )
    assert gaps == []


def test_collect_gaps_lists_a_metric_with_a_mismatched_result() -> None:
    """A computed metric whose evidence result mismatches is listed by figure id."""
    wrong = make_metric("MET-005", Decimal("0.120000"))
    wrong = wrong.model_copy(
        update={"evidence": wrong.evidence.model_copy(update={"result": "0.990000"})}
    )
    gaps = collect_provenance_gaps([wrong], [], None)
    assert [gap.figure_id for gap in gaps] == ["metric:MET-005:2024-09-30"]
    assert "does not match the figure value '0.120000'" in gaps[0].reason


def test_collect_gaps_accepts_an_unavailable_metric_result() -> None:
    """An unavailable metric's evidence result is its status, not a number."""
    metric = make_metric("MET-013", None, status="insufficient_data", reason="no interest expense")
    assert metric.evidence.result == "insufficient_data"
    assert collect_provenance_gaps([metric], [], None) == []


def test_collect_gaps_checks_peer_median_and_status_results() -> None:
    """A peer comparison's evidence result is its median, or its status."""
    comparison = make_comparison()
    assert collect_provenance_gaps([], [], comparison) == []
    no_median = make_peer_metric(peer_median=None, status="not_comparable")
    assert no_median.evidence.result == "not_comparable"
    assert collect_provenance_gaps([], [], make_comparison()) == []
    bad = make_peer_metric()
    bad = bad.model_copy(
        update={"evidence": bad.evidence.model_copy(update={"result": "0.990000"})}
    )
    comparison = make_comparison()
    comparison = comparison.model_copy(update={"comparisons": [bad]})
    gaps = collect_provenance_gaps([], [], comparison)
    assert [gap.figure_id for gap in gaps] == ["peer:MET-005"]


def test_collect_gaps_are_ordered_deterministically() -> None:
    """Gaps are listed metrics first, then findings, then peers, each sorted."""
    bad_metric = make_metric("MET-005", Decimal("0.120000"))
    bad_metric = bad_metric.model_copy(
        update={"evidence": bad_metric.evidence.model_copy(update={"result": "x"})}
    )
    bad_finding = make_finding("RULE-002")
    bad_finding = bad_finding.model_copy(
        update={"evidence": bad_finding.evidence.model_copy(update={"formula": ""})}
    )
    gaps = collect_provenance_gaps([bad_metric], [bad_finding], None)
    assert [gap.figure_id for gap in gaps] == ["metric:MET-005:2024-09-30", "finding:RULE-002"]


def test_collect_gaps_without_a_comparison_checks_nothing_for_peers() -> None:
    """No peer comparison means no peer figures to check."""
    assert collect_provenance_gaps([], [], None) == []


def test_evidence_must_not_be_invented_by_the_check() -> None:
    """The check only reads Evidence; it never creates a record for a gap."""
    evidence = make_evidence(result="0.120000")
    assert check_evidence(evidence, expected_result="0.120000") is None
    assert isinstance(evidence, Evidence)
    assert evidence.result == "0.120000"


def test_extreme_figure_that_cannot_quantize_is_a_gap() -> None:
    """A numeric result too extreme for the stored precision never matches."""
    huge = "123456789012345678901234567890.123456"
    assert check_evidence(make_evidence(result=huge), expected_result=huge) == (
        f"evidence result '{huge}' does not match the figure value '{huge}'"
    )
