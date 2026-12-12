"""Voice backend safety tests (FR-16, FR-24).

Unknown audio containers are rejected before any provider call, the
base64 body is length-capped before decoding, transcription is usable
separately from ask (transcribe -> edit -> ask), transient provider
failures get a bounded retry, malformed voice config fails closed,
and per-user rate limits guard the transcription quota.
"""

from datetime import UTC, datetime
from unittest.mock import MagicMock

import httpx
import pytest
from pydantic import ValidationError

from app.contracts.auth import User
from app.modules.m8_assistant import api as m8_api
from app.modules.m8_assistant.adapters.fake_speech_adapter import FakeSpeechAdapter
from app.modules.m8_assistant.adapters.groq_speech_adapter import (
    GroqWhisperSpeechAdapter,
)
from app.modules.m8_assistant.adapters.speech_adapter import SpeechProviderError
from app.modules.m8_assistant.adapters.speech_factory import parse_voice_settings
from app.modules.m8_assistant.domain.audio_container import detect_audio_extension
from app.modules.m8_assistant.domain.errors import AssistantDomainError
from app.modules.m8_assistant.domain.rate_limit import check_voice_rate_limit
from app.modules.m8_assistant.schemas import (
    MAX_AUDIO_BASE64_LENGTH,
    TranscribeRequest,
    VoiceAskRequest,
)

pytestmark = pytest.mark.unit

USER = User(
    id="user-voice-safety",
    name="Test User",
    email="user@example.com",
    role="User",
    created_at=datetime(2024, 10, 15, tzinfo=UTC),
)
WEBM_AUDIO = b"\x1a\x45\xdf\xa3synthetic-webm-audio"
TEST_MODEL = "whisper-test-model"
TEST_BASE_URL = "https://api.groq.com/openai/v1"


def _adapter(handler: object, **kwargs: object) -> GroqWhisperSpeechAdapter:
    return GroqWhisperSpeechAdapter(
        api_key="test-groq-key",
        model=TEST_MODEL,
        base_url=TEST_BASE_URL,
        timeout_seconds=10,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),  # type: ignore[arg-type]
        sleep=lambda _seconds: None,
        **kwargs,  # type: ignore[arg-type]
    )


# --- Container detection ---


@pytest.mark.parametrize(
    ("audio", "extension"),
    [
        (b"\x1a\x45\xdf\xa3rest", "webm"),
        (b"OggSrest", "ogg"),
        (b"RIFF\x00\x00\x00\x00WAVErest", "wav"),
        (b"fLaCrest", "flac"),
        (b"ID3rest", "mp3"),
        (b"\x00\x00\x00\x18ftypmp42rest", "m4a"),
        (b"TEST-AUDIO", None),
        (b"", None),
        (b"RIFF\x00\x00\x00\x00AVI rest", None),
    ],
)
def test_detect_audio_extension(audio: bytes, extension: str | None) -> None:
    assert detect_audio_extension(audio) == extension


def test_unknown_container_rejected_before_provider_call() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("must not call the provider")

    with pytest.raises(SpeechProviderError, match="unsupported audio container"):
        _adapter(handler).transcribe(b"not-audio-at-all", "en")


def test_unknown_container_is_validation_error_at_api() -> None:
    with pytest.raises(AssistantDomainError) as exc_info:
        m8_api.transcribe_audio(USER, b"not-audio-at-all", speech_adapter=FakeSpeechAdapter())
    assert exc_info.value.code == "validation_error"
    assert exc_info.value.status_code == 422


def test_known_containers_named_by_real_extension() -> None:
    seen: list[bytes] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.content)
        return httpx.Response(200, json={"text": "What is the net margin?"})

    adapter = _adapter(handler)
    adapter.transcribe(b"OggSsynthetic-ogg", "en")
    adapter.transcribe(b"\x00\x00\x00\x18ftypmp42synthetic", "en")
    assert b'filename="audio.ogg"' in seen[0]
    assert b'filename="audio.m4a"' in seen[1]


# --- Base64 cap before decode ---


def test_audio_base64_length_capped_by_schema() -> None:
    oversized = "A" * (MAX_AUDIO_BASE64_LENGTH + 1)
    with pytest.raises(ValidationError):
        VoiceAskRequest(audio_base64=oversized)
    with pytest.raises(ValidationError):
        TranscribeRequest(audio_base64=oversized)


def test_audio_schemas_forbid_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        TranscribeRequest(audio_base64="AAAA", surprise=1)  # type: ignore[call-arg]


# --- Transcribe separately from ask ---


def test_transcribe_audio_returns_editable_transcript() -> None:
    transcription = m8_api.transcribe_audio(
        USER, WEBM_AUDIO, language="ur", speech_adapter=FakeSpeechAdapter()
    )
    assert transcription.transcript == "What is the net margin?"
    assert transcription.language == "ur"


def test_transcribe_audio_provider_failure_is_503() -> None:
    class _FailingAdapter:
        def transcribe(self, audio: bytes, language: str) -> str:
            raise SpeechProviderError("provider down")

        def speak(self, text: str, language: str) -> object:
            raise AssertionError("must not speak")

    with pytest.raises(AssistantDomainError) as exc_info:
        m8_api.transcribe_audio(
            USER,
            WEBM_AUDIO,
            speech_adapter=_FailingAdapter(),  # type: ignore[arg-type]
        )
    assert exc_info.value.code == "provider_unavailable"
    assert exc_info.value.status_code == 503


def test_transcribe_audio_rejects_oversized_and_empty() -> None:
    for audio in (b"", b"\x1a\x45\xdf\xa3" + b"\x00" * (5 * 1024 * 1024)):
        with pytest.raises(AssistantDomainError) as exc_info:
            m8_api.transcribe_audio(USER, audio, speech_adapter=FakeSpeechAdapter())
        assert exc_info.value.code == "validation_error"


# --- Bounded retry ---


def test_transient_failure_retried_once_then_succeeds() -> None:
    calls = [0]

    def handler(request: httpx.Request) -> httpx.Response:
        calls[0] += 1
        if calls[0] == 1:
            return httpx.Response(503, json={"error": "busy"})
        return httpx.Response(200, json={"text": "What is the net margin?"})

    assert _adapter(handler).transcribe(WEBM_AUDIO, "en") == "What is the net margin?"
    assert calls[0] == 2


def test_transport_failure_retried_then_raises() -> None:
    calls = [0]

    def handler(request: httpx.Request) -> httpx.Response:
        calls[0] += 1
        raise httpx.ConnectTimeout("slow", request=request)

    with pytest.raises(SpeechProviderError):
        _adapter(handler).transcribe(WEBM_AUDIO, "en")
    assert calls[0] == 2  # one attempt + one bounded retry


def test_non_transient_failure_not_retried() -> None:
    calls = [0]

    def handler(request: httpx.Request) -> httpx.Response:
        calls[0] += 1
        return httpx.Response(400, json={"error": "bad audio"})

    with pytest.raises(SpeechProviderError):
        _adapter(handler).transcribe(WEBM_AUDIO, "en")
    assert calls[0] == 1


# --- Injected config validation + factory fail-closed ---


@pytest.mark.parametrize(
    "kwargs",
    [
        {"api_key": "  "},
        {"model": ""},
        {"base_url": "http://api.groq.com/openai/v1"},
        {"timeout_seconds": 0},
        {"max_retries": 99},
    ],
)
def test_adapter_rejects_malformed_injected_config(kwargs: dict[str, object]) -> None:
    values: dict[str, object] = {
        "api_key": "test-groq-key",
        "model": TEST_MODEL,
        "base_url": TEST_BASE_URL,
        "timeout_seconds": 10,
    }
    values.update(kwargs)
    with pytest.raises(SpeechProviderError):
        GroqWhisperSpeechAdapter(**values)  # type: ignore[arg-type]


def _voice_config(**overrides: object) -> dict[str, object]:
    voice: dict[str, object] = {
        "stt_provider": "groq",
        "groq": {
            "model": TEST_MODEL,
            "base_url": TEST_BASE_URL,
            "timeout_seconds": 60,
        },
    }
    voice.update(overrides)
    return {"voice": voice}


@pytest.mark.parametrize(
    "config",
    [
        {},
        {"voice": "groq"},
        _voice_config(stt_provider="other"),
        _voice_config(groq={"model": "", "base_url": TEST_BASE_URL, "timeout_seconds": 60}),
        _voice_config(groq={"model": TEST_MODEL, "base_url": "http://x", "timeout_seconds": 60}),
        _voice_config(groq={"model": TEST_MODEL, "base_url": TEST_BASE_URL, "timeout_seconds": 0}),
        _voice_config(
            groq={
                "model": TEST_MODEL,
                "base_url": TEST_BASE_URL,
                "timeout_seconds": 60,
                "max_retries": 99,
            }
        ),
    ],
)
def test_malformed_voice_config_fails_closed(config: dict[str, object]) -> None:
    with pytest.raises(SpeechProviderError):
        parse_voice_settings(config, "test-groq-key")


def test_voice_settings_caps_from_config() -> None:
    settings = parse_voice_settings(
        _voice_config(max_audio_bytes=1024, max_duration_seconds=30),
        "test-groq-key",
    )
    assert settings.max_audio_bytes == 1024
    assert settings.max_duration_seconds == 30
    assert settings.timeout_seconds == 60
    assert settings.max_retries == 1


# --- Per-user voice rate limit ---


def test_voice_rate_limit_raises_429() -> None:
    user_id = "user-rate-limit-test"
    for _ in range(10):
        check_voice_rate_limit(user_id)
    with pytest.raises(AssistantDomainError) as exc_info:
        check_voice_rate_limit(user_id)
    assert exc_info.value.code == "rate_limited"
    assert exc_info.value.status_code == 429


def test_voice_ask_unknown_container_never_asks() -> None:
    with pytest.raises(AssistantDomainError) as exc_info:
        m8_api.ask_question_by_voice(
            MagicMock(),
            USER,
            "comp-test",
            b"not-audio-at-all",
            speech_adapter=FakeSpeechAdapter(),
        )
    assert exc_info.value.code == "validation_error"
