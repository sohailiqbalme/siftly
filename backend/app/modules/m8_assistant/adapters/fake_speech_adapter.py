"""Deterministic fake speech adapter for tests (FR-16, M8-05).

The only speech implementation in this step. `transcribe` ignores the
audio bytes and returns a fixed canned transcript for the test fixture;
`speak` returns the verified text unchanged, marked for speech, with no
audio bytes. No provider, no SDK, no network call.
"""

from app.modules.m8_assistant.adapters.speech_adapter import SpeechAdapter, SpeechOutput

FAKE_TRANSCRIPT = "What is the net margin?"


class FakeSpeechAdapter:
    """A stand-in for speech services. Deterministic, offline, text-faithful."""

    def __init__(self, transcript: str = FAKE_TRANSCRIPT) -> None:
        self._transcript = transcript

    def transcribe(self, audio: bytes, language: str) -> str:
        """Return the canned transcript; the audio bytes are a test fixture only."""
        del audio, language
        return self._transcript

    def speak(self, text: str, language: str) -> SpeechOutput:
        """Return the verified text unchanged, marked for speech, with no audio."""
        return SpeechOutput(text=text, language=language, audio_base64=None)


assert isinstance(FakeSpeechAdapter(), SpeechAdapter)
