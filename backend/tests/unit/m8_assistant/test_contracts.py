"""Unit tests for the M8 assistant contracts (FR-12, FR-22, M8-02)."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.contracts.assistant import (
    AssistantAnswer,
    AssistantHistoryEntry,
    VerifiedExplanation,
)
from app.modules.m8_assistant.schemas import AskRequest
from tests.unit.m6_evidence.example_inputs import make_evidence

pytestmark = pytest.mark.unit

UTC_NOW = datetime(2024, 10, 15, 12, 0, 0, tzinfo=UTC)


def _make_explanation(*, language: str = "en") -> VerifiedExplanation:
    """Build one verified explanation over synthetic TEST evidence."""
    return VerifiedExplanation(
        answer_text="Test answer.",
        mode="llm_verified",
        language=language,  # type: ignore[arg-type]
        claims=[],
        cited_evidence=[make_evidence(result="0.120000")],
        generated_at=UTC_NOW,
    )


def test_assistant_answer_defaults_to_no_speech() -> None:
    """A typed ask response carries no speech text or audio by default (M8-02)."""
    answer = AssistantAnswer(
        answer=_make_explanation(),
        history_id="hist-test-1",
        input_method="typed",
    )
    assert answer.speak_text is None
    assert answer.audio_base64 is None
    assert answer.contract_version == "1.0.0"


def test_assistant_answer_speak_text_is_the_verified_text() -> None:
    """A spoken ask response marks the same verified text for speech (M8-05)."""
    explanation = _make_explanation()
    answer = AssistantAnswer(
        answer=explanation,
        history_id="hist-test-2",
        input_method="spoken",
        speak_text=explanation.answer_text,
    )
    assert answer.speak_text == answer.answer.answer_text


def test_assistant_answer_rejects_an_unknown_input_method() -> None:
    """Only typed or spoken input methods are allowed (M8-02)."""
    with pytest.raises(ValidationError):
        AssistantAnswer(
            answer=_make_explanation(),
            history_id="hist-test-3",
            input_method="telepathy",  # type: ignore[arg-type]
        )


def test_history_entry_round_trips_through_json() -> None:
    """A history entry survives JSON storage and rebuild (M8-04)."""
    entry = AssistantHistoryEntry(
        id="hist-test-4",
        user_id="user-test-1",
        company_id="comp-test",
        question="What is the net margin?",
        input_method="typed",
        language="ur",
        answer=_make_explanation(language="ur"),
        created_at=UTC_NOW,
    )
    rebuilt = AssistantHistoryEntry.model_validate_json(entry.model_dump_json())
    assert rebuilt == entry
    assert rebuilt.answer.language == "ur"
    assert rebuilt.answer.cited_evidence[0].result == "0.120000"


def test_history_entry_rejects_an_empty_question() -> None:
    """A history entry needs a real question (M8-04)."""
    with pytest.raises(ValidationError):
        AssistantHistoryEntry(
            id="hist-test-5",
            user_id="user-test-1",
            company_id="comp-test",
            question="",
            input_method="typed",
            answer=_make_explanation(),
            created_at=UTC_NOW,
        )


def test_ask_request_question_has_a_length_bound() -> None:
    """A question over 1000 characters is rejected (m-P20)."""
    assert AskRequest(question="x" * 1000).question == "x" * 1000
    with pytest.raises(ValidationError):
        AskRequest(question="x" * 1001)
