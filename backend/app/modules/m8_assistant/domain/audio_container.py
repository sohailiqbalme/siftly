"""Audio container detection by magic bytes (FR-16).

The voice endpoints receive bare audio bytes (no MIME type). Only
known recorder containers are accepted — WebM (Chrome/Edge/Firefox
MediaRecorder), MP4/M4A (Safari), Ogg, WAV, FLAC and MP3. Unknown
bytes are rejected before any provider call instead of being forwarded
under a guessed filename: the transcription provider picks its decoder
from the filename extension, so a wrong guess is both a correctness
and a safety problem.
"""


def detect_audio_extension(audio: bytes) -> str | None:
    """Return the file extension for a known container, else None."""
    if audio.startswith(b"\x1a\x45\xdf\xa3"):
        return "webm"
    if audio.startswith(b"OggS"):
        return "ogg"
    if audio.startswith(b"RIFF") and audio[8:12] == b"WAVE":
        return "wav"
    if audio.startswith(b"fLaC"):
        return "flac"
    if audio.startswith(b"ID3") or audio[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return "mp3"
    if len(audio) >= 12 and audio[4:8] == b"ftyp":
        return "m4a"
    return None
