"""Voice provider selection and config parsing (FR-16, composition root).

All `voice` config parsing lives here, not in `api.py` and not in the
adapter: the Groq adapter receives its model, base URL, timeout and
key explicitly (config injected, never self-configuring). Malformed
config fails closed as `SpeechProviderError`, which the API maps to
the standard bilingual `provider_unavailable` error — voice is
honestly unavailable and typing remains the fallback; a fake
transcript is never returned.

The built adapter is cached (keyed by config plus a digest of the API
key) so its HTTP client is reused across requests instead of leaking
one client per request; an evicted adapter is closed.
"""

import hashlib
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import load_domain_config, settings
from app.modules.m8_assistant.adapters.groq_speech_adapter import (
    GroqWhisperSpeechAdapter,
)
from app.modules.m8_assistant.adapters.speech_adapter import (
    SpeechAdapter,
    SpeechProviderError,
)

# Voice clip caps (D75, provisional): 120 seconds / 5 MB. The frontend
# recorder enforces both; the backend enforces the byte cap because
# clip duration cannot be verified from bare audio bytes without
# decoding. Config may override via voice.max_audio_bytes /
# voice.max_duration_seconds when those keys are added.
DEFAULT_MAX_AUDIO_BYTES = 5 * 1024 * 1024
DEFAULT_MAX_DURATION_SECONDS = 120
# One bounded retry on a transient provider failure (timeout, network,
# 429, 5xx). Config may override via voice.groq.max_retries.
DEFAULT_MAX_RETRIES = 1


@dataclass(frozen=True)
class VoiceSettings:
    """Resolved voice provider settings plus clip caps."""

    provider: str
    model: str
    base_url: str
    timeout_seconds: float
    max_retries: int
    max_audio_bytes: int
    max_duration_seconds: int


def _voice_section(raw_config: dict[str, Any]) -> dict[str, Any]:
    voice = raw_config.get("voice")
    if not isinstance(voice, dict):
        raise SpeechProviderError("voice provider config is unavailable")
    return voice


def _positive_int(value: Any, default: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        return default
    return value


def voice_caps() -> tuple[int, int]:
    """Return (max_audio_bytes, max_duration_seconds) from config or defaults.

    Caps must be enforceable before provider availability is checked
    (an oversized clip is a validation error even when voice is
    unconfigured), so this reads config leniently and never raises.
    """
    try:
        voice = _voice_section(load_domain_config("providers.yaml"))
    except (OSError, ValueError, SpeechProviderError):
        return DEFAULT_MAX_AUDIO_BYTES, DEFAULT_MAX_DURATION_SECONDS
    return (
        _positive_int(voice.get("max_audio_bytes"), DEFAULT_MAX_AUDIO_BYTES),
        _positive_int(voice.get("max_duration_seconds"), DEFAULT_MAX_DURATION_SECONDS),
    )


def parse_voice_settings(raw_config: dict[str, Any], groq_api_key: str) -> VoiceSettings:
    """Parse the `voice` config section; malformed config fails closed."""
    voice = _voice_section(raw_config)
    provider = voice.get("stt_provider")
    if provider != "groq":
        raise SpeechProviderError("voice transcription provider is not configured")
    if not groq_api_key.strip():
        raise SpeechProviderError("voice transcription is not configured (no Groq key)")
    groq = voice.get("groq")
    if not isinstance(groq, dict):
        raise SpeechProviderError("voice provider config is unavailable")
    model = groq.get("model")
    if not isinstance(model, str) or not model.strip():
        raise SpeechProviderError("voice provider config has no transcription model")
    base_url = groq.get("base_url")
    if not isinstance(base_url, str) or not base_url.strip().startswith("https://"):
        # The key travels in a header to this URL; plain HTTP would leak it.
        raise SpeechProviderError("voice provider config has no valid base URL")
    timeout = groq.get("timeout_seconds")
    if isinstance(timeout, bool) or not isinstance(timeout, int | float) or timeout <= 0:
        raise SpeechProviderError("voice provider config has no valid timeout")
    max_retries = groq.get("max_retries", DEFAULT_MAX_RETRIES)
    if (
        isinstance(max_retries, bool)
        or not isinstance(max_retries, int)
        or not 0 <= max_retries <= 3
    ):
        raise SpeechProviderError("voice provider config has no valid retry count")
    max_audio_bytes, max_duration_seconds = (
        _positive_int(voice.get("max_audio_bytes"), DEFAULT_MAX_AUDIO_BYTES),
        _positive_int(voice.get("max_duration_seconds"), DEFAULT_MAX_DURATION_SECONDS),
    )
    return VoiceSettings(
        provider="groq",
        model=model.strip(),
        base_url=base_url.strip().rstrip("/"),
        timeout_seconds=float(timeout),
        max_retries=max_retries,
        max_audio_bytes=max_audio_bytes,
        max_duration_seconds=max_duration_seconds,
    )


def load_voice_settings() -> VoiceSettings:
    """Load voice settings from config/providers.yaml + environment key."""
    try:
        raw_config = load_domain_config("providers.yaml")
    except (OSError, ValueError) as exc:
        raise SpeechProviderError("voice provider config is unavailable") from exc
    return parse_voice_settings(raw_config, settings.groq_api_key.get_secret_value())


# (model, base_url, timeout, retries, key digest) -> built adapter.
# Only a SHA-256 digest of the key is held, never the key itself.
_cache: dict[tuple[str, str, float, int, str], SpeechAdapter] = {}


def build_default_speech_adapter(
    http_client: httpx.Client | None = None,
) -> SpeechAdapter:
    """Return the configured speech adapter, cached; fail closed if unset.

    Raises `SpeechProviderError` when voice is unconfigured or the
    config is malformed; the caller maps it to `provider_unavailable`.
    """
    voice_settings = load_voice_settings()
    api_key = settings.groq_api_key.get_secret_value().strip()
    cache_key = (
        voice_settings.model,
        voice_settings.base_url,
        voice_settings.timeout_seconds,
        voice_settings.max_retries,
        hashlib.sha256(api_key.encode("utf-8")).hexdigest(),
    )
    if http_client is None and cache_key in _cache:
        return _cache[cache_key]
    adapter = GroqWhisperSpeechAdapter(
        api_key=api_key,
        model=voice_settings.model,
        base_url=voice_settings.base_url,
        timeout_seconds=voice_settings.timeout_seconds,
        max_retries=voice_settings.max_retries,
        http_client=http_client,
    )
    if http_client is None:
        for evicted in _cache.values():
            close = getattr(evicted, "close", None)
            if callable(close):
                close()
        _cache.clear()
        _cache[cache_key] = adapter
    return adapter
