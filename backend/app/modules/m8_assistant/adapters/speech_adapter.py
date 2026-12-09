"""Speech adapter interface (FR-16, M8-05).

Voice is an input/output method only: a spoken question is transcribed
and then asked exactly like a typed question, and the spoken answer is
the same verified text. The adapter never sees the database and never
decides anything — it only turns audio into text and verified text into
speech output. No provider is chosen in this step (ADR-0004); the only
implementation is the deterministic fake adapter.
"""

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class SpeechOutput:
    """What a speech adapter returns for one spoken answer.

    `text` is the text to speak; `audio_base64` carries spoken audio
    when the adapter produced any — the fake adapter produces none, so
    it stays null until a real provider is chosen.
    """

    text: str
    language: str
    audio_base64: str | None = None


@runtime_checkable
class SpeechAdapter(Protocol):
    """A speech service: transcribe audio, speak verified text. Implementations only."""

    def transcribe(self, audio: bytes, language: str) -> str:
        """Transcribe spoken audio to question text (no side effects)."""
        ...

    def speak(self, text: str, language: str) -> SpeechOutput:
        """Speak verified text; the returned text must be the text given."""
        ...
