"""Speech adapter interface (FR-16, M8-05).

Voice is an input/output method only: a spoken question is transcribed
and then asked exactly like a typed question, and the spoken answer is
the same verified text. The adapter never sees the database and never
decides anything — it only turns audio into text and verified text into
speech output.

Implementations: Groq Whisper transcription with browser
``speechSynthesis`` for read-aloud (``groq_speech_adapter.py``,
free-providers spec §4) and the deterministic fake for tests
(``fake_speech_adapter.py``). Adopting another provider later — paid or
local — is a new class behind this port plus a config change; see
``adapters/README.md``.
"""

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


class SpeechProviderError(Exception):
    """Voice provider failure: unconfigured, unreachable, or unusable result.

    Raised by speech adapters instead of returning invented text. The
    M8 API maps it to the standard bilingual ``provider_unavailable``
    error (FR-24); the message here is for logs only and must never
    carry an API key, audio content, or a provider response body.
    `transient` marks failures worth one bounded retry (timeout,
    network, 429, 5xx) inside the adapter.
    """

    def __init__(self, message: str, *, transient: bool = False) -> None:
        super().__init__(message)
        self.transient = transient


@dataclass(frozen=True)
class SpeechOutput:
    """What a speech adapter returns for one spoken answer.

    `text` is the text to speak; `audio_base64` carries spoken audio
    when the adapter produced any. The Groq/browser adapter produces
    none — the browser speaks `text` itself — so it stays null.
    """

    text: str
    language: str
    audio_base64: str | None = None


@runtime_checkable
class SpeechAdapter(Protocol):
    """A speech service: transcribe audio, speak verified text. Implementations only."""

    def transcribe(self, audio: bytes, language: str) -> str:
        """Transcribe spoken audio to question text.

        Raises SpeechProviderError when transcription is unavailable or
        fails; never returns a guessed transcript.
        """
        ...

    def speak(self, text: str, language: str) -> SpeechOutput:
        """Speak verified text; the returned text must be the text given."""
        ...
