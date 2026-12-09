"""Unit tests for the M8 cited-answer draft builder (FR-12, M8-02)."""

from decimal import Decimal

import pytest

from app.modules.m7_explain_verify import api as m7_api
from app.modules.m8_assistant.domain import draft_builder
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
    assert len(draft.statements) == 1
    assert draft.statements[0].kind == "number"
    assert draft.statements[0].value == "0.120000"
    explanation = m7_api.verify_statements(draft.statements, draft.evidence)
    assert explanation.mode == "llm_verified"
    assert "0.120000" in explanation.answer_text
    assert "MET-005" in explanation.answer_text
    assert "2024-09-30" in explanation.answer_text
    assert explanation.cited_evidence == draft.evidence


def test_unavailable_metric_draft_is_plain_text() -> None:
    """A metric with no value drafts plain text, never a number claim (M8-02)."""
    result = make_metric("MET-013", None, status="insufficient_data", reason="no interest")
    draft = draft_builder.draft_for_metrics("en", [result])
    assert draft.statements[0].kind == "plain"
    assert "not available" in draft.statements[0].text
    explanation = m7_api.verify_statements(draft.statements, draft.evidence)
    assert explanation.mode == "llm_verified"


def test_finding_draft_verifies_evaluative_and_number_claims() -> None:
    """A finding draft checks the label and the decimal result (M8-02)."""
    finding = make_finding("RULE-001", triggered=True, result="0.500000")
    draft = draft_builder.draft_for_findings("en", [finding])
    assert draft.statements[0].kind == "evaluative"
    assert draft.statements[1].kind == "number"
    explanation = m7_api.verify_statements(
        draft.statements, draft.evidence, draft.findings
    )
    assert explanation.mode == "llm_verified"
    assert "RULE-001" in explanation.answer_text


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
    assert len(draft.statements) == 2
    assert all(statement.kind == "number" for statement in draft.statements)
    explanation = m7_api.verify_statements(draft.statements, draft.evidence)
    assert explanation.mode == "llm_verified"
    assert "0.120000" in explanation.answer_text
    assert "0.100000" in explanation.answer_text
    assert "0.060000" in explanation.answer_text
    assert "0.200000" in explanation.answer_text


def test_comparison_draft_with_a_wrong_range_is_not_comparable() -> None:
    """A range that does not match the peer values is never shown (M8-02)."""
    comparison = make_peer_metric("MET-005").model_copy(
        update={"peer_min": Decimal("0.010000")}  # not the min of the peer values
    )
    target = make_metric("MET-005", Decimal("0.120000"))
    draft = draft_builder.draft_for_comparison("en", [comparison], {"MET-005": target})
    assert len(draft.statements) == 1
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
    explanation = m7_api.verify_statements(tampered, draft.evidence)
    assert explanation.mode == "deterministic_fallback"
    assert "0.99" not in explanation.answer_text


def test_urdu_draft_verifies_the_same_way() -> None:
    """A Urdu draft verifies exactly like the English one (M8-02, FR-17)."""
    result = make_metric("MET-005", Decimal("0.120000"))
    draft = draft_builder.draft_for_metrics("ur", [result])
    explanation = m7_api.verify_statements(draft.statements, draft.evidence)
    assert explanation.mode == "llm_verified"
    assert "0.120000" in explanation.answer_text
    assert "برائے" in explanation.answer_text
