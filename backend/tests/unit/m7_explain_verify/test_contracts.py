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
from app.modules.m7_explain_verify.schemas import ExplainRequest, VerifyRequest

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


def test_evidence_timestamp_parses_from_json_iso_string() -> None:
    """UtcDatetime accepts an ISO string in JSON mode (needed by /verify)."""
    from app.contracts.evidence import Evidence

    evidence = Evidence.model_validate_json(
        '{"source": "SEC_EDGAR", "filing_or_field": "accn-2024", '
        '"formula": "net_income / revenue", "inputs": {}, '
        '"timestamp": "2024-10-15T00:00:00Z", "version": "1.0.0", '
        '"result": "0.120000", "output_label": "system_calculated"}'
    )
    assert evidence.timestamp == UTC_NOW.replace(hour=0, minute=0)
    with pytest.raises(ValidationError):
        Evidence.model_validate_json(
            '{"source": "SEC_EDGAR", "filing_or_field": "accn-2024", '
            '"formula": "x", "inputs": {}, '
            '"timestamp": "2024-10-15T00:00:00", "version": "1.0.0", '
            '"result": "0.12", "output_label": "system_calculated"}'
        )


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


def test_explain_request_question_has_a_length_bound() -> None:
    """An explanation question over 1000 characters is rejected (m-P20)."""
    assert ExplainRequest(question="x" * 1000).question == "x" * 1000
    with pytest.raises(ValidationError):
        ExplainRequest(question="x" * 1001)


def test_verify_request_statements_have_a_count_bound() -> None:
    """A draft over 256 statements is rejected (m-P20)."""
    plain = ExplanationStatement(kind="plain", text="Background.")
    assert len(VerifyRequest(statements=[plain] * 256).statements) == 256
    with pytest.raises(ValidationError):
        VerifyRequest(statements=[plain] * 257)
