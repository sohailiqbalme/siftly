"""Unit tests for the M8 cited-answer draft builder (FR-12, M8-02)."""

from decimal import Decimal

import pytest

from app.modules.m5_peers.domain.comparison import compare_all_metrics
from app.modules.m7_explain_verify import api as m7_api
from app.modules.m8_assistant.domain import draft_builder
from tests.unit.m5_peers.example_inputs import make_inputs as make_peer_inputs
from tests.unit.m6_evidence.example_inputs import (
    make_finding,
    make_metric,
    make_peer_metric,
)

pytestmark = pytest.mark.unit


def test_metric_draft_verifies_through_m7() -> None:
    """A metric draft verifies: the number matches its Evidence (M8-02)."""
    result = make_metric("MET-005", Decimal("0.120000"))
    draft = draft_builder.draft_for_metrics("en", [result])
    # Number statement (exact value only) plus its citation statement.
    assert len(draft.statements) == 2
    assert draft.statements[0].kind == "number"
    assert draft.statements[1].kind == "plain"
    assert draft.statements[0].value == "0.120000"
    explanation = m7_api.verify_statements(
        draft.statements, draft.evidence, None, list(draft.contexts)
    )
    assert explanation.mode == "llm_verified"
    assert "12.0%" in explanation.answer_text
    assert "Net margin" in explanation.answer_text
    assert "30 September 2024" in explanation.answer_text
    assert explanation.cited_evidence == draft.evidence


def test_unavailable_metric_draft_is_plain_text() -> None:
    """A metric with no value drafts plain text, never a number claim (M8-02)."""
    result = make_metric("MET-013", None, status="insufficient_data", reason="no interest")
    draft = draft_builder.draft_for_metrics("en", [result])
    assert draft.statements[0].kind == "plain"
    assert "not available" in draft.statements[0].text
    explanation = m7_api.verify_statements(
        draft.statements, draft.evidence, None, list(draft.contexts)
    )
    assert explanation.mode == "llm_verified"


def test_finding_draft_verifies_evaluative_and_number_claims() -> None:
    """A finding draft checks the label and the decimal result (M8-02)."""
    finding = make_finding("RULE-001", triggered=True, result="0.500000")
    draft = draft_builder.draft_for_findings("en", [finding])
    assert draft.statements[0].kind == "evaluative"
    assert draft.statements[1].kind == "number"
    explanation = m7_api.verify_statements(
        draft.statements, draft.evidence, draft.findings, list(draft.contexts)
    )
    assert explanation.mode == "llm_verified"
    assert "liquidity finding was raised" in explanation.answer_text


def test_finding_draft_with_free_text_result_has_no_number_claim() -> None:
    """A finding whose result is free text drafts no number claim (M8-02)."""
    finding = make_finding("RULE-001", triggered=True, result="test rule result")
    draft = draft_builder.draft_for_findings("en", [finding])
    assert len(draft.statements) == 1
    assert draft.statements[0].kind == "evaluative"


def test_comparison_draft_verifies_target_and_median() -> None:
    """A comparison draft checks the target value and the peer median (M8-02)."""
    comparison = make_peer_metric("MET-005")
    target = make_metric("MET-005", Decimal("0.120000"))
    draft = draft_builder.draft_for_comparison("en", [comparison], {"MET-005": target})
    # Target, median, range min/max, gap, citation, cohort note.
    assert len(draft.statements) == 7
    assert all(statement.kind == "number" for statement in draft.statements[:5])
    assert draft.statements[5].kind == "plain"
    assert "2.0% (percentage points)" in draft.statements[4].text
    explanation = m7_api.verify_statements(
        draft.statements, draft.evidence, None, list(draft.contexts)
    )
    assert explanation.mode == "llm_verified"
    assert "12.0%" in explanation.answer_text
    assert "10.0%" in explanation.answer_text
    assert "6.0%" in explanation.answer_text
    assert "20.0%" in explanation.answer_text
    assert (
        "gap to the peer median Net margin is 2.0% (percentage points)" in explanation.answer_text
    )
    assert "peer median Net margin is 10.0%" in explanation.answer_text
    assert "peer range minimum Net margin is 6.0%" in explanation.answer_text
    assert "peer range maximum Net margin is 20.0%" in explanation.answer_text


def test_comparison_draft_with_a_wrong_range_is_not_comparable() -> None:
    """A range that does not match the peer values is never shown (M8-02)."""
    comparison = make_peer_metric("MET-005").model_copy(
        update={"peer_min": Decimal("0.010000")}  # not the min of the peer values
    )
    target = make_metric("MET-005", Decimal("0.120000"))
    draft = draft_builder.draft_for_comparison("en", [comparison], {"MET-005": target})
    assert len(draft.statements) == 2  # not-comparable line plus its citation
    assert draft.statements[0].kind == "plain"
    assert "not comparable" in draft.statements[0].text


def test_definition_draft_is_plain_text_from_the_formula() -> None:
    """A definition draft states the formula with no number claim (M8-02)."""
    result = make_metric("MET-005", Decimal("0.120000"))
    draft = draft_builder.draft_for_definitions("en", [result])
    assert draft.statements[0].kind == "plain"
    assert "test formula" in draft.statements[0].text
    assert draft.evidence == [result.evidence]


def test_tampered_draft_value_fails_verification() -> None:
    """A draft number that does not match its Evidence is blocked (M8-02)."""
    result = make_metric("MET-005", Decimal("0.120000"))
    draft = draft_builder.draft_for_metrics("en", [result])
    tampered = [
        statement.model_copy(update={"value": "0.990000", "text": "Net margin is 0.99."})
        for statement in draft.statements
    ]
    explanation = m7_api.verify_statements(tampered, draft.evidence, None, list(draft.contexts))
    assert explanation.mode == "deterministic_fallback"
    assert "0.99" not in explanation.answer_text


def test_urdu_draft_verifies_the_same_way() -> None:
    """A Urdu draft verifies exactly like the English one (M8-02, FR-17)."""
    result = make_metric("MET-005", Decimal("0.120000"))
    draft = draft_builder.draft_for_metrics("ur", [result])
    explanation = m7_api.verify_statements(
        draft.statements, draft.evidence, None, list(draft.contexts)
    )
    assert explanation.mode == "llm_verified"
    assert "12.0%" in explanation.answer_text
    assert "برائے" in explanation.answer_text


def test_insufficient_peers_comparison_answer_verifies() -> None:
    """Two peers, minimum three: the plain not-comparable line carries
    no counts or codes and verifies as llm_verified."""
    inputs = make_peer_inputs(Decimal("0.12"), [Decimal("0.10"), Decimal("0.20")])
    assert inputs.target_result is not None
    (comparison,) = compare_all_metrics((inputs,))
    assert comparison.status == "insufficient_peers"
    draft = draft_builder.draft_for_comparison(
        "en", [comparison], {"MET-005": inputs.target_result}
    )
    assert "not enough comparable peer figures" in draft.statements[0].text
    assert "peer(s)" not in draft.statements[0].text
    explanation = m7_api.verify_statements(
        draft.statements, draft.evidence, None, list(draft.contexts)
    )
    assert explanation.mode == "llm_verified"
    assert "not enough comparable peer figures" in explanation.answer_text
    assert explanation.cited_evidence == draft.evidence


@pytest.mark.parametrize("tampered", ["at least 7", "Only 5 peer(s)"])
def test_insufficient_peers_tampered_count_still_blocks(tampered: str) -> None:
    """The plain line carries no count; injecting one is an invented
    number and blocks under the M7 text guard."""
    inputs = make_peer_inputs(Decimal("0.12"), [Decimal("0.10"), Decimal("0.20")])
    assert inputs.target_result is not None
    (comparison,) = compare_all_metrics((inputs,))
    draft = draft_builder.draft_for_comparison(
        "en", [comparison], {"MET-005": inputs.target_result}
    )
    statements = [
        statement.model_copy(update={"text": f"{statement.text} {tampered}."})
        for statement in draft.statements
    ]
    assert tampered in statements[0].text
    explanation = m7_api.verify_statements(statements, draft.evidence, None, list(draft.contexts))
    assert explanation.mode == "deterministic_fallback"
    assert tampered not in explanation.answer_text
