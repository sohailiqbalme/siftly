"""Unit tests for Groq Whisper voice transcription and wiring (FR-16).

Offline only: every Groq call goes through httpx MockTransport; no real
network, no real key. The fake adapter is injected explicitly where a
transcript is needed — the runtime default is never a fake.
"""

from datetime import UTC, datetime
from unittest.mock import MagicMock

import httpx
import pytest
from pydantic import SecretStr

from app.contracts.auth import User
from app.core.config import settings
from app.modules.m8_assistant import api as m8_api
from app.modules.m8_assistant.adapters.groq_speech_adapter import GroqWhisperSpeechAdapter
from app.modules.m8_assistant.adapters.speech_adapter import SpeechProviderError
from app.modules.m8_assistant.adapters.speech_factory import (
    build_default_speech_adapter,
    parse_voice_settings,
)
from app.modules.m8_assistant.domain.errors import AssistantDomainError

pytestmark = pytest.mark.unit

USER = User(
    id="user-test-1",
    name="Test User",
    email="user@example.com",
    role="User",
    created_at=datetime(2024, 10, 15, tzinfo=UTC),
)
WEBM_AUDIO = b"\x1a\x45\xdf\xa3synthetic-webm-audio"
TEST_MODEL = "whisper-test-model"
TEST_BASE_URL = "https://api.groq.com/openai/v1"


def _adapter(handler: object) -> GroqWhisperSpeechAdapter:
    """A Groq adapter wired to a MockTransport handler (no network)."""
    return GroqWhisperSpeechAdapter(
        api_key="test-groq-key",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),  # type: ignore[arg-type]
        model=TEST_MODEL,
        base_url=TEST_BASE_URL,
        timeout_seconds=10,
    )


def test_transcribe_posts_multipart_with_pinned_english() -> None:
    """Success: multipart file+model+language+response_format, Bearer key (FR-16)."""
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["authorization"] = request.headers.get("authorization")
        seen["content_type"] = request.headers.get("content-type", "")
        seen["body"] = request.content
        return httpx.Response(200, json={"text": "  What is the net margin?  "})

    transcript = _adapter(handler).transcribe(WEBM_AUDIO, "en")
    assert transcript == "What is the net margin?"
    assert seen["url"] == f"{TEST_BASE_URL}/audio/transcriptions"
    assert seen["authorization"] == "Bearer test-groq-key"
    assert str(seen["content_type"]).startswith("multipart/form-data")
    body = seen["body"]
    assert isinstance(body, bytes)
    assert b'name="model"' in body and TEST_MODEL.encode() in body
    assert b'name="language"' in body and b"\r\n\r\nen\r\n" in body
    assert b'name="response_format"' in body and b"\r\n\r\njson\r\n" in body
    assert b'filename="audio.webm"' in body
    assert WEBM_AUDIO in body


def test_transcribe_pins_urdu_from_app_language_code() -> None:
    """Urdu selection pins language=ur, never auto-detect (FR-16, FR-17)."""
    bodies: list[bytes] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(request.content)
        return httpx.Response(200, json={"text": "خالص منافع کیا ہے؟"})

    adapter = _adapter(handler)
    assert adapter.transcribe(WEBM_AUDIO, "ur") == "خالص منافع کیا ہے؟"
    assert adapter.transcribe(WEBM_AUDIO, "ur-PK") == "خالص منافع کیا ہے؟"
    assert len(bodies) == 2
    for body in bodies:
        assert b'name="language"' in body and b"\r\n\r\nur\r\n" in body


def test_transcribe_rejects_unsupported_language_without_a_request() -> None:
    """An unsupported language fails closed; no request is sent (FR-17)."""

    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("must not call the provider")

    with pytest.raises(SpeechProviderError):
        _adapter(handler).transcribe(WEBM_AUDIO, "fr")


@pytest.mark.parametrize("status", [400, 401, 429, 500])
def test_transcribe_provider_error_status_raises(status: int) -> None:
    """Non-200 provider statuses become SpeechProviderError, body not leaked."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json={"error": {"message": "secret provider detail"}})

    with pytest.raises(SpeechProviderError) as excinfo:
        _adapter(handler).transcribe(WEBM_AUDIO, "en")
    assert str(status) in str(excinfo.value)
    assert "secret provider detail" not in str(excinfo.value)
    assert "test-groq-key" not in str(excinfo.value)


def test_transcribe_transport_failure_raises() -> None:
    """Network/timeout failures become SpeechProviderError (FR-24)."""

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out", request=request)

    with pytest.raises(SpeechProviderError):
        _adapter(handler).transcribe(WEBM_AUDIO, "en")


@pytest.mark.parametrize(
    "payload",
    [{}, {"text": ""}, {"text": "   "}, {"text": 42}, ["not", "a", "dict"]],
)
def test_transcribe_unusable_result_raises(payload: object) -> None:
    """Missing/blank/non-text transcripts are provider failures, never guessed."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    with pytest.raises(SpeechProviderError):
        _adapter(handler).transcribe(WEBM_AUDIO, "en")


def test_transcribe_non_json_result_raises() -> None:
    """A non-JSON 200 body is a provider failure."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<html>not json</html>")

    with pytest.raises(SpeechProviderError):
        _adapter(handler).transcribe(WEBM_AUDIO, "en")


def test_adapter_without_key_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    """No key: construction and config parse both fail closed.

    Config is injected, never self-read: an empty injected key fails
    at construction, and the factory's config parse fails the same way.
    """
    monkeypatch.setattr(settings, "groq_api_key", SecretStr(""))
    with pytest.raises(SpeechProviderError):
        GroqWhisperSpeechAdapter(
            api_key="",
            model=TEST_MODEL,
            base_url=TEST_BASE_URL,
            timeout_seconds=10,
        )
    with pytest.raises(SpeechProviderError):
        parse_voice_settings(
            {
                "voice": {
                    "stt_provider": "groq",
                    "groq": {
                        "model": TEST_MODEL,
                        "base_url": TEST_BASE_URL,
                        "timeout_seconds": 10,
                    },
                }
            },
            "",
        )


def test_speak_returns_verified_text_unchanged_with_no_audio() -> None:
    """Browser TTS speaks the text; backend speak() adds no audio (FR-16)."""
    adapter = _adapter(lambda request: httpx.Response(200, json={"text": "x"}))
    spoken = adapter.speak("Verified answer text.", "ur")
    assert spoken.text == "Verified answer text."
    assert spoken.language == "ur"
    assert spoken.audio_base64 is None


def test_voice_ask_without_key_is_honestly_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No key and no injected adapter: 503 provider_unavailable, nothing asked."""
    monkeypatch.setattr(settings, "groq_api_key", SecretStr(""))
    with pytest.raises(AssistantDomainError) as excinfo:
        m8_api.ask_question_by_voice(MagicMock(), USER, "comp-test", WEBM_AUDIO)
    assert excinfo.value.code == "provider_unavailable"
    assert excinfo.value.status_code == 503


def test_default_adapter_with_key_is_groq(monkeypatch: pytest.MonkeyPatch) -> None:
    """With a key set, the runtime default is the Groq adapter (config model)."""
    monkeypatch.setattr(settings, "groq_api_key", SecretStr("test-groq-key"))
    adapter = build_default_speech_adapter()
    assert isinstance(adapter, GroqWhisperSpeechAdapter)
    # Cached for reuse across requests; not closed here.
    assert build_default_speech_adapter() is adapter


def test_voice_ask_provider_failure_maps_to_standard_error() -> None:
    """A SpeechProviderError from transcription maps to 503 provider_unavailable."""

    class _FailingTranscribeAdapter:
        def transcribe(self, audio: bytes, language: str) -> str:
            del audio, language
            raise SpeechProviderError("provider down")

        def speak(self, text: str, language: str) -> object:
            raise AssertionError("must not speak when transcription failed")

    with pytest.raises(AssistantDomainError) as excinfo:
        m8_api.ask_question_by_voice(
            MagicMock(),
            USER,
            "comp-test",
            WEBM_AUDIO,
            speech_adapter=_FailingTranscribeAdapter(),  # type: ignore[arg-type]
        )
    assert excinfo.value.code == "provider_unavailable"
    assert excinfo.value.status_code == 503


def test_voice_ask_rejects_oversized_audio_before_transcription() -> None:
    """The 5 MB clip cap (D75) is enforced before any provider call."""
    oversized = b"\x00" * (5 * 1024 * 1024 + 1)
    with pytest.raises(AssistantDomainError) as excinfo:
        m8_api.ask_question_by_voice(MagicMock(), USER, "comp-test", oversized)
    assert excinfo.value.code == "validation_error"
    assert excinfo.value.status_code == 422


def test_voice_ask_rejects_empty_audio() -> None:
    """Empty audio is a validation error, never sent to the provider."""
    with pytest.raises(AssistantDomainError) as excinfo:
        m8_api.ask_question_by_voice(MagicMock(), USER, "comp-test", b"")
    assert excinfo.value.code == "validation_error"
    assert excinfo.value.status_code == 422
