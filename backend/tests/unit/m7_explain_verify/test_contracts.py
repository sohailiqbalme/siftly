"""Unit tests for the M7 explanation contracts (FR-11, FR-14, NFR-9, M7-01, M7-05, M7-07)."""

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.contracts.assistant import (
    EDUCATIONAL_NOTICE_KEY,
    ExplanationStatement,
    LlmCallRecord,
    VerifiedExplanation,
)

pytestmark = pytest.mark.unit

UTC_NOW = datetime(2024, 10, 15, 12, 0, 0, tzinfo=UTC)


def test_notice_key_default_is_the_shared_i18n_key() -> None:
    """Every explanation carries the FR-14 notice key by default (M7-05)."""
    assert EDUCATIONAL_NOTICE_KEY == "app.educationalNotice"
    explanation = VerifiedExplanation(
        answer_text="Test explanation.",
        mode="llm_verified",
        generated_at=UTC_NOW,
    )
    assert explanation.notice_key == "app.educationalNotice"


def test_number_statement_needs_value_and_evidence_index() -> None:
    """A number statement without its check fields is rejected (M7-01)."""
    with pytest.raises(ValidationError):
        ExplanationStatement(kind="number", text="Net margin is 0.12.")
    with pytest.raises(ValidationError):
        ExplanationStatement(kind="number", text="Net margin is 0.12.", value="0.12")
    statement = ExplanationStatement(
        kind="number", text="Net margin is 0.12.", value="0.12", evidence_index=0
    )
    assert statement.value == "0.12"
    assert statement.evidence_index == 0


def test_evaluative_statement_needs_finding_id_and_label() -> None:
    """An evaluative statement without its check fields is rejected (M7-01)."""
    with pytest.raises(ValidationError):
        ExplanationStatement(kind="evaluative", text="This is a risk.")
    statement = ExplanationStatement(
        kind="evaluative",
        text="This is a risk.",
        finding_id="finding-RULE-001",
        label="risk_finding",
    )
    assert statement.label == "risk_finding"


def test_causal_and_plain_statements_need_no_check_fields() -> None:
    """Causal and plain statements validate with only their text (M7-01)."""
    causal = ExplanationStatement(kind="causal", text="Margins fell.", hypothesis=True)
    assert causal.hypothesis is True
    plain = ExplanationStatement(kind="plain", text="This is background.")
    assert plain.kind == "plain"


def test_llm_call_record_rejects_negative_tokens_and_cost() -> None:
    """An NFR-9 call record never carries negative tokens or time (M7-07)."""
    with pytest.raises(ValidationError):
        LlmCallRecord(
            model_name="fake-llm-adapter",
            model_version="1.0.0",
            tokens_used=-1,
            response_ms=1.0,
            estimated_cost=Decimal("0"),
        )
    record = LlmCallRecord(
        model_name="fake-llm-adapter",
        model_version="1.0.0",
        tokens_used=10,
        response_ms=2.5,
        estimated_cost=Decimal("0"),
    )
    assert record.estimated_cost == Decimal("0")
    assert record.currency == "USD"
