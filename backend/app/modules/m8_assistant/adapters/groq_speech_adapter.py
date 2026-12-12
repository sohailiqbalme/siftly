"""Groq Whisper speech-to-text adapter (FR-16, free-providers spec §4).

Transcription only. Recorded audio is sent to Groq
(``POST {base_url}/audio/transcriptions``, OpenAI-compatible multipart)
with the model and timeout from ``config/providers.yaml`` (``voice.groq``)
and the language pinned from the user's English/Urdu selection — never
omitted, never auto-detected (auto-detect can misclassify Urdu as Hindi
and return the wrong script).

Disclosure: the recorded audio leaves this system and is sent to Groq
for transcription. Groq states it does not train on customer data;
request logs are possible for up to 30 days unless zero-retention is
enabled on the account. No personal data is sent — only the audio clip
the user recorded for this question. The API key comes from the
environment (``GROQ_API_KEY``) and is sent only in the Authorization
header, never in a URL or a log line.

Text-to-speech is the browser's ``speechSynthesis`` with honest voice
detection (frontend assistant feature), so ``speak`` returns the
verified text unchanged with no audio bytes.
"""

import logging
import time

import httpx

from app.core.config import load_domain_config, settings
from app.core.http_client import build_http_client
from app.modules.m8_assistant.adapters.speech_adapter import (
    SpeechOutput,
    SpeechProviderError,
)

logger = logging.getLogger(__name__)

# App language codes -> the Whisper language code pinned on every request.
# Only English and Urdu are supported (FR-17); anything else fails closed
# instead of silently falling back to auto-detection.
_LANGUAGE_CODES = {"en": "en", "ur": "ur"}


def _pinned_language(language: str) -> str:
    """Map an app language code (en, en-US, ur, ur-PK, ...) to en|ur, or fail."""
    primary = language.strip().lower().replace("_", "-").split("-", 1)[0]
    pinned = _LANGUAGE_CODES.get(primary)
    if pinned is None:
        raise SpeechProviderError(f"unsupported voice language: {language!r}")
    return pinned


def _audio_filename(audio: bytes) -> str:
    """Name the upload by its container magic bytes.

    The voice endpoint receives bare audio bytes (no MIME type), and the
    transcription API uses the filename extension to pick a decoder.
    Browser MediaRecorder produces WebM (Chrome/Edge/Firefox) or MP4
    (Safari); the other checks cover common recorder outputs. Unknown
    bytes keep the WebM name, the MediaRecorder default.
    """
    if audio.startswith(b"\x1a\x45\xdf\xa3"):
        return "audio.webm"
    if audio.startswith(b"OggS"):
        return "audio.ogg"
    if audio.startswith(b"RIFF"):
        return "audio.wav"
    if audio.startswith(b"fLaC"):
        return "audio.flac"
    if audio.startswith(b"ID3") or audio[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return "audio.mp3"
    if audio[4:8] == b"ftyp":
        return "audio.m4a"
    return "audio.webm"


def _voice_config() -> dict[str, object]:
    """Return the ``voice.groq`` mapping from config/providers.yaml, or fail closed."""
    try:
        providers = load_domain_config("providers.yaml")
    except (OSError, ValueError) as exc:
        raise SpeechProviderError("voice provider config is unavailable") from exc
    voice = providers.get("voice")
    groq = voice.get("groq") if isinstance(voice, dict) else None
    if not isinstance(groq, dict):
        raise SpeechProviderError("voice provider config is unavailable")
    return groq


class GroqWhisperSpeechAdapter:
    """Groq Whisper transcription behind the SpeechAdapter port (FR-16).

    Model, base URL and timeout come from ``config/providers.yaml``
    unless overridden (tests inject a MockTransport client). A missing
    key or missing config raises SpeechProviderError at construction:
    voice fails closed as unavailable, never as a fake transcript.
    """

    def __init__(
        self,
        *,
        api_key: str | None = None,
        http_client: httpx.Client | None = None,
        model: str | None = None,
        base_url: str | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        key = (api_key if api_key is not None else settings.groq_api_key).strip()
        if not key:
            raise SpeechProviderError("voice transcription is not configured (no Groq key)")
        self._api_key = key
        config = (
            _voice_config() if model is None or base_url is None or timeout_seconds is None else {}
        )
        resolved_model = model if model is not None else config.get("model")
        if not isinstance(resolved_model, str) or not resolved_model.strip():
            raise SpeechProviderError("voice provider config has no transcription model")
        self._model = resolved_model.strip()
        resolved_base = base_url if base_url is not None else config.get("base_url")
        if not isinstance(resolved_base, str) or not resolved_base.strip():
            raise SpeechProviderError("voice provider config has no base URL")
        self._base_url = resolved_base.strip().rstrip("/")
        resolved_timeout = (
            timeout_seconds if timeout_seconds is not None else config.get("timeout_seconds")
        )
        if not isinstance(resolved_timeout, int | float) or resolved_timeout <= 0:
            raise SpeechProviderError("voice provider config has no valid timeout")
        self._timeout_seconds = float(resolved_timeout)
        self._owns_client = http_client is None
        self._client = (
            http_client
            if http_client is not None
            else build_http_client(timeout_seconds=self._timeout_seconds)
        )

    def close(self) -> None:
        """Close the underlying httpx client if this adapter created it."""
        if self._owns_client:
            self._client.close()

    def transcribe(self, audio: bytes, language: str) -> str:
        """Transcribe one recorded clip with the language pinned (en|ur).

        Every failure — unsupported language, network error, timeout,
        non-200 status, malformed or empty transcript — raises
        SpeechProviderError. The provider's response body and the API
        key are never included in the error or the log.
        """
        pinned = _pinned_language(language)
        if not audio:
            raise SpeechProviderError("no audio was recorded")
        started = time.monotonic()
        try:
            response = self._client.post(
                f"{self._base_url}/audio/transcriptions",
                headers={"Authorization": f"Bearer {self._api_key}"},
                files={"file": (_audio_filename(audio), audio, "application/octet-stream")},
                data={
                    "model": self._model,
                    "language": pinned,
                    "response_format": "json",
                },
                timeout=self._timeout_seconds,
            )
        except httpx.HTTPError as exc:
            logger.warning(
                "Groq transcription request failed: provider=groq model=%s language=%s "
                "audio_bytes=%d error=%s",
                self._model,
                pinned,
                len(audio),
                type(exc).__name__,
            )
            raise SpeechProviderError("voice transcription request failed") from exc
        latency_ms = round((time.monotonic() - started) * 1000)
        if response.status_code != 200:
            logger.warning(
                "Groq transcription rejected: provider=groq model=%s language=%s "
                "audio_bytes=%d status=%d latency_ms=%d",
                self._model,
                pinned,
                len(audio),
                response.status_code,
                latency_ms,
            )
            raise SpeechProviderError(
                f"voice transcription failed (provider status {response.status_code})"
            )
        try:
            payload = response.json()
        except ValueError as exc:
            raise SpeechProviderError("voice transcription returned an unreadable result") from exc
        text = payload.get("text") if isinstance(payload, dict) else None
        if not isinstance(text, str) or not text.strip():
            raise SpeechProviderError("voice transcription returned no text")
        logger.info(
            "Groq transcription done: provider=groq model=%s language=%s audio_bytes=%d "
            "latency_ms=%d cost=0",
            self._model,
            pinned,
            len(audio),
            latency_ms,
        )
        return text.strip()

    def speak(self, text: str, language: str) -> SpeechOutput:
        """Return the verified text unchanged; the browser speaks it (no audio bytes)."""
        return SpeechOutput(text=text, language=language, audio_base64=None)
