"""Unit tests for the M7 claim verifier (FR-11, M7-02)."""

import pytest

from app.contracts.assistant import ExplanationStatement
from app.modules.m7_explain_verify.domain.number_match import (
    values_match_at_stored_precision,
)
from app.modules.m7_explain_verify.domain.verifier import verify_statements
from tests.unit.m6_evidence.example_inputs import make_evidence, make_finding

pytestmark = pytest.mark.unit


def test_number_matches_at_stored_precision() -> None:
    """'0.12' and '0.120000' are the same stored figure (D29 rule)."""
    assert values_match_at_stored_precision("0.12", "0.120000") is True
    assert values_match_at_stored_precision("0.1111111111", "0.111111") is True
    assert values_match_at_stored_precision("0.12", "0.13") is False
    assert values_match_at_stored_precision("0.12", "test rule result") is False
    assert values_match_at_stored_precision("not a number", "0.12") is False


def test_number_statement_supported_when_evidence_matches() -> None:
    """A number matching its Evidence result is supported (M7-02)."""
    evidence = [make_evidence(result="0.120000")]
    statements = [
        ExplanationStatement(
            kind="number", text="Net margin is 0.12.", value="0.12", evidence_index=0
        )
    ]
    (check,) = verify_statements(statements, evidence)
    assert check.supported is True
    assert check.supporting_evidence_index == 0
    assert check.claim_text == "Net margin is 0.12."


def test_number_statement_blocked_when_value_mismatches() -> None:
    """A number that disagrees with its Evidence is blocked (M7-02)."""
    evidence = [make_evidence(result="0.120000")]
    statements = [
        ExplanationStatement(
            kind="number", text="Net margin is 0.99.", value="0.99", evidence_index=0
        )
    ]
    (check,) = verify_statements(statements, evidence)
    assert check.supported is False
    assert check.supporting_evidence_index == 0
    assert "does not match" in check.reason


def test_number_statement_blocked_with_no_evidence() -> None:
    """A number with no Evidence record at all is blocked (M7-02, M7-10)."""
    statements = [
        ExplanationStatement(
            kind="number", text="Net margin is 0.12.", value="0.12", evidence_index=0
        )
    ]
    (check,) = verify_statements(statements, [])
    assert check.supported is False
    assert "no evidence at index 0" in check.reason


def test_number_statement_blocked_when_evidence_result_is_text() -> None:
    """A free-text evidence result can never support a number (M7-02)."""
    evidence = [make_evidence(result="test rule result")]
    statements = [
        ExplanationStatement(kind="number", text="The result is 5.", value="5", evidence_index=0)
    ]
    (check,) = verify_statements(statements, evidence)
    assert check.supported is False


def test_malformed_number_statement_is_blocked_not_a_crash() -> None:
    """A number statement with no value or evidence index is blocked (m-P30).

    The contract validator normally forbids such a statement, so it is
    built with `model_construct` here; the check must return
    unsupported, never raise (an assert would vanish under `python -O`).
    """
    evidence = [make_evidence(result="0.120000")]
    malformed = ExplanationStatement.model_construct(
        kind="number", text="Net margin is 0.12.", value=None, evidence_index=None
    )
    (check,) = verify_statements([malformed], evidence)
    assert check.supported is False
    assert "no value or evidence index" in check.reason


def test_malformed_evaluative_statement_is_blocked_not_a_crash() -> None:
    """An evaluative statement with no finding id or label is blocked (m-P30)."""
    malformed = ExplanationStatement.model_construct(
        kind="evaluative",
        text="This is a risk finding.",
        finding_id=None,
        label=None,
    )
    (check,) = verify_statements([malformed], [])
    assert check.supported is False
    assert "no finding id or label" in check.reason


def test_evaluative_statement_matches_finding_label() -> None:
    """An evaluative claim matching a finding's label is supported (M7-02)."""
    finding = make_finding("RULE-001", triggered=True)
    statements = [
        ExplanationStatement(
            kind="evaluative",
            text="This is a risk finding.",
            finding_id="finding-RULE-001",
            label="risk_finding",
        )
    ]
    (check,) = verify_statements(statements, [], [finding])
    assert check.supported is True


def test_evaluative_statement_blocked_on_wrong_label_or_unknown_finding() -> None:
    """A wrong label or an unknown finding blocks the claim (M7-02)."""
    finding = make_finding("RULE-001", triggered=True)
    wrong_label = ExplanationStatement(
        kind="evaluative",
        text="This is neutral.",
        finding_id="finding-RULE-001",
        label="neutral_observation",
    )
    unknown = ExplanationStatement(
        kind="evaluative",
        text="This is a risk.",
        finding_id="finding-RULE-999",
        label="risk_finding",
    )
    wrong, missing = verify_statements([wrong_label, unknown], [], [finding])
    assert wrong.supported is False
    assert "label does not match" in wrong.reason
    assert missing.supported is False
    assert "no finding" in missing.reason


def test_causal_statement_needs_the_hypothesis_flag() -> None:
    """An unflagged causal claim is blocked; a flagged one passes (M7-02)."""
    unflagged = ExplanationStatement(
        kind="causal", text="Margins fell because costs rose.", hypothesis=False
    )
    flagged = ExplanationStatement(
        kind="causal", text="Margins fell because costs rose.", hypothesis=True
    )
    blocked, passed = verify_statements([unflagged, flagged], [])
    assert blocked.supported is False
    assert "hypothesis" in blocked.reason
    assert passed.supported is True


def test_plain_statement_always_supported() -> None:
    """Plain text with no claim passes verification (M7-02)."""
    statements = [ExplanationStatement(kind="plain", text="Background text.")]
    (check,) = verify_statements(statements, [])
    assert check.supported is True


def test_verify_returns_one_check_per_statement_in_order() -> None:
    """Checks line up one-to-one with the draft, in order (M7-02)."""
    evidence = [make_evidence(result="0.120000")]
    statements = [
        ExplanationStatement(kind="plain", text="Intro."),
        ExplanationStatement(
            kind="number", text="Net margin is 0.12.", value="0.12", evidence_index=0
        ),
        ExplanationStatement(
            kind="number", text="Net margin is 0.99.", value="0.99", evidence_index=0
        ),
    ]
    checks = verify_statements(statements, evidence)
    assert [check.supported for check in checks] == [True, True, False]
