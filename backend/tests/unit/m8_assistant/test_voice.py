"""Unit tests for the M8 voice adapters and spoken ask flow (FR-16, M8-05)."""

import base64
from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from app.contracts.assistant import VerifiedExplanation
from app.contracts.auth import User
from app.modules.m8_assistant import api as m8_api
from app.modules.m8_assistant.adapters.fake_speech_adapter import (
    FAKE_TRANSCRIPT,
    FakeSpeechAdapter,
)
from tests.unit.m6_evidence.example_inputs import make_metric

pytestmark = pytest.mark.unit

COMPANY_ID = "comp-test"
USER = User(
    id="user-test-1",
    name="Test User",
    email="user@example.com",
    role="User",
    created_at=datetime(2024, 10, 15, tzinfo=UTC),
)
UTC_NOW = datetime(2024, 10, 15, 12, 0, 0, tzinfo=UTC)
FAKE_AUDIO = base64.b64decode("VEVTVC1BVURJTw==")  # "TEST-AUDIO" fixture bytes


def _in_scope_guard() -> VerifiedExplanation:
    """An in-scope guard result: the explanation is discarded, only the mode matters."""
    return VerifiedExplanation(
        answer_text="Guard passed.",
        mode="llm_verified",
        generated_at=UTC_NOW,
    )


def _declined_guard() -> VerifiedExplanation:
    """An out-of-scope guard result (M7's decline text)."""
    return VerifiedExplanation(
        answer_text=(
            "I can't answer that. I can explain the figures and findings in "
            "this company's analysis, using only the verified evidence. I don't "
            "give buy, sell or hold advice, price predictions, or personal advice."
        ),
        mode="scope_declined",
        generated_at=UTC_NOW,
    )


def test_fake_adapter_transcribes_the_canned_transcript() -> None:
    """The fake adapter returns its transcript whatever the audio bytes are (M8-05)."""
    adapter = FakeSpeechAdapter()
    assert adapter.transcribe(FAKE_AUDIO, "en") == FAKE_TRANSCRIPT
    assert adapter.transcribe(b"other bytes", "ur") == FAKE_TRANSCRIPT


def test_fake_adapter_speaks_the_verified_text_unchanged() -> None:
    """The fake adapter returns the text unchanged, with no audio bytes (M8-05)."""
    adapter = FakeSpeechAdapter()
    spoken = adapter.speak("Test answer.", "ur")
    assert spoken.text == "Test answer."
    assert spoken.language == "ur"
    assert spoken.audio_base64 is None


def test_spoken_question_follows_the_typed_path() -> None:
    """A spoken question is classified, verified and answered like a typed one (FR-16)."""
    db = MagicMock()
    metric = make_metric("MET-005", Decimal("0.120000"))
    with (
        patch.object(m8_api, "explain_report", return_value=_in_scope_guard()),
        patch.object(m8_api, "list_latest_metrics", return_value=[metric]),
    ):
        answer = m8_api.ask_question_by_voice(db, USER, COMPANY_ID, FAKE_AUDIO)
    assert answer.answer.mode == "llm_verified"
    assert "0.120000" in answer.answer.answer_text
    assert answer.input_method == "spoken"
    assert answer.speak_text == answer.answer.answer_text
    assert answer.audio_base64 is None


def test_spoken_answer_is_the_same_verified_text_in_urdu() -> None:
    """A spoken Urdu answer is the same verified Urdu text (FR-16, FR-17)."""
    db = MagicMock()
    metric = make_metric("MET-005", Decimal("0.120000"))
    with (
        patch.object(m8_api, "explain_report", return_value=_in_scope_guard()),
        patch.object(m8_api, "list_latest_metrics", return_value=[metric]),
    ):
        answer = m8_api.ask_question_by_voice(
            db, USER, COMPANY_ID, FAKE_AUDIO, language="ur"
        )
    assert answer.answer.language == "ur"
    assert "برائے" in answer.answer.answer_text
    assert answer.speak_text == answer.answer.answer_text


def test_spoken_out_of_scope_question_is_declined() -> None:
    """A spoken advice question is declined through the same guard (FR-13, FR-16)."""
    db = MagicMock()
    adapter = FakeSpeechAdapter(transcript="Should I buy this company?")
    with patch.object(m8_api, "explain_report", return_value=_declined_guard()):
        answer = m8_api.ask_question_by_voice(
            db, USER, COMPANY_ID, FAKE_AUDIO, speech_adapter=adapter
        )
    assert answer.answer.mode == "scope_declined"
    assert answer.input_method == "spoken"
    assert answer.speak_text == answer.answer.answer_text
