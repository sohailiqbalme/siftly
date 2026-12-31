"""Groq Whisper speech-to-text adapter (FR-16, free-providers spec §4).

Transcription only. Recorded audio is sent to Groq
(``POST {base_url}/audio/transcriptions``, OpenAI-compatible multipart)
with the model, timeout and retry count injected by the composition
root (`speech_factory.py`) — this adapter never reads config or
settings itself — and the language pinned from the user's English/Urdu
selection, never omitted, never auto-detected (auto-detect can
misclassify Urdu as Hindi and return the wrong script).

Model trade-off (recorded in the module README): the configured
``whisper-large-v3-turbo`` is the faster distilled model; the full
``whisper-large-v3`` is generally more accurate for Urdu at higher
latency. The pinned language plus the editable transcript in the UI
mitigate the accuracy gap; switching is a config-only change.

Disclosure: the recorded audio leaves this system and is sent to Groq
for transcription. Groq states it does not train on customer data;
request logs are possible for up to 30 days unless zero-retention is
enabled on the account. No personal data is sent — only the audio clip
the user recorded for this question. The API key is sent only in the
Authorization header, never in a URL or a log line.

Unknown audio containers are rejected by magic-byte check before any
request; known bytes are named by their real container so the
provider picks the right decoder. Transient failures (timeout,
network, 429, 5xx) get a bounded retry with a pause; other failures
fail closed immediately.

Text-to-speech is the browser's ``speechSynthesis`` with honest voice
detection (frontend assistant feature), so ``speak`` returns the
verified text unchanged with no audio bytes.
"""

import logging
import time
from collections.abc import Callable

import httpx

from app.core.http_client import build_http_client
from app.core.security_guards import validate_outbound_url
from app.modules.m8_assistant.adapters.speech_adapter import (
    SpeechOutput,
    SpeechProviderError,
)
from app.modules.m8_assistant.domain.audio_container import (
    detect_audio_extension,
)

logger = logging.getLogger(__name__)

# App language codes -> the Whisper language code pinned on every request.
# Only English and Urdu are supported (FR-17); anything else fails closed
# instead of silently falling back to auto-detection.
_LANGUAGE_CODES = {"en": "en", "ur": "ur"}

# Pause before the single bounded retry of a transient failure.
_RETRY_PAUSE_SECONDS = 0.5


def _pinned_language(language: str) -> str:
    """Map an app language code (en, en-US, ur, ur-PK, ...) to en|ur, or fail."""
    primary = language.strip().lower().replace("_", "-").split("-", 1)[0]
    pinned = _LANGUAGE_CODES.get(primary)
    if pinned is None:
        raise SpeechProviderError(f"unsupported voice language: {language!r}")
    return pinned


class GroqWhisperSpeechAdapter:
    """Groq Whisper transcription behind the SpeechAdapter port (FR-16).

    All configuration is injected by the caller. A missing key or
    malformed injected value raises SpeechProviderError at
    construction: voice fails closed as unavailable, never as a fake
    transcript.
    """

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str,
        timeout_seconds: float,
        max_retries: int = 1,
        http_client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not api_key.strip():
            raise SpeechProviderError("voice transcription is not configured (no Groq key)")
        if not model.strip():
            raise SpeechProviderError("voice provider config has no transcription model")
        try:
            # SSRF pin (P10-009): audio + header key go only to Groq.
            base_url = validate_outbound_url(
                base_url.strip(), allowed_hosts=frozenset({"api.groq.com"})
            )
        except ValueError:
            raise SpeechProviderError("voice provider config has no valid base URL") from None
        if timeout_seconds <= 0:
            raise SpeechProviderError("voice provider config has no valid timeout")
        if not 0 <= max_retries <= 3:
            raise SpeechProviderError("voice provider config has no valid retry count")
        self._api_key = api_key.strip()
        self._model = model.strip()
        self._base_url = base_url.strip().rstrip("/")
        self._timeout_seconds = float(timeout_seconds)
        self._max_retries = max_retries
        self._sleep = sleep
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

        Every failure — unsupported language, unknown audio container,
        network error, timeout, non-200 status, malformed or empty
        transcript — raises SpeechProviderError. Transient failures
        are retried a bounded number of times. The provider's
        response body and the API key are never included in the error
        or the log.
        """
        pinned = _pinned_language(language)
        if not audio:
            raise SpeechProviderError("no audio was recorded")
        extension = detect_audio_extension(audio)
        if extension is None:
            raise SpeechProviderError("unsupported audio container")
        started = time.monotonic()
        last_error: SpeechProviderError | None = None
        for attempt in range(self._max_retries + 1):
            if attempt:
                self._sleep(_RETRY_PAUSE_SECONDS)
            try:
                return self._transcribe_once(audio, extension, pinned, started)
            except SpeechProviderError as exc:
                last_error = exc
                if not exc.transient:
                    raise
        assert last_error is not None  # the loop always runs at least once
        raise last_error

    def _transcribe_once(self, audio: bytes, extension: str, pinned: str, started: float) -> str:
        """One transcription attempt; transient failures are marked as such."""
        try:
            url = validate_outbound_url(
                f"{self._base_url}/audio/transcriptions",
                allowed_hosts=frozenset({"api.groq.com"}),
            )
            response = self._client.post(
                url,
                headers={"Authorization": f"Bearer {self._api_key}"},
                files={"file": (f"audio.{extension}", audio, "application/octet-stream")},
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
            raise SpeechProviderError("voice transcription request failed", transient=True) from exc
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
                f"voice transcription failed (provider status {response.status_code})",
                transient=response.status_code == 429 or response.status_code >= 500,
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
