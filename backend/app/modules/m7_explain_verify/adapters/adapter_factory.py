"""Build the default LLM adapter from settings + config (FR-11).

Both keys present: failover (config primary, then backup). One key:
that provider alone. No keys: `None`, and the caller uses the
deterministic fallback — honestly, with no fake draft pretending to be
an LLM. Keys come from the environment via settings; models, timeouts,
and shadow prices come from config/providers.yaml.

The built adapter is cached per key/model combination so circuit
breaker state survives across requests; changing a key rebuilds it
(and closes the evicted adapter's HTTP clients). The cache key holds
only SHA-256 digests of the API keys, never the keys themselves. An
unknown provider name in config is a configuration error and raises
`ValueError` — malformed config fails closed to the fallback instead
of silently using whichever provider happens to be known.
"""

import hashlib

import httpx

from app.core.config import settings
from app.modules.m7_explain_verify.adapters.failover_llm_adapter import (
    FailoverLlmAdapter,
)
from app.modules.m7_explain_verify.adapters.gemini_llm_adapter import GeminiLlmAdapter
from app.modules.m7_explain_verify.adapters.groq_llm_adapter import GroqLlmAdapter
from app.modules.m7_explain_verify.adapters.llm_adapter import LlmAdapter
from app.modules.m7_explain_verify.adapters.provider_config import (
    LlmSettings,
    load_llm_settings,
)

_ADAPTER_CLASSES: dict[str, type[GeminiLlmAdapter] | type[GroqLlmAdapter]] = {
    "gemini": GeminiLlmAdapter,
    "groq": GroqLlmAdapter,
}

# (key digests, primary, backup, models...) -> built adapter. Only
# SHA-256 digests of the keys are held as cache identity, never the
# keys themselves, and nothing here is ever logged.
_cache: dict[tuple[str, ...], LlmAdapter | None] = {}


def _key_for(provider: str) -> str:
    """The configured API key for a provider, stripped; "" when unset."""
    raw = {
        "gemini": settings.gemini_api_key.get_secret_value(),
        "groq": settings.groq_api_key.get_secret_value(),
    }.get(provider, "")
    return raw.strip()


def build_default_llm_adapter(
    llm_settings: LlmSettings | None = None,
    http_client: httpx.Client | None = None,
) -> LlmAdapter | None:
    """Return the configured adapter, or None when no key is configured."""
    resolved = llm_settings if llm_settings is not None else load_llm_settings()
    order = [resolved.primary, resolved.backup]
    for name in order:
        if name and name not in _ADAPTER_CLASSES:
            raise ValueError(f"providers.yaml llm section names unknown provider {name!r}")
    available = [name for name in order if name and _key_for(name)]
    if not available:
        return None
    cache_key = (
        *(hashlib.sha256(_key_for(name).encode("utf-8")).hexdigest() for name in order),
        resolved.primary,
        resolved.backup,
        *(resolved.provider(name).model for name in order if name in resolved.providers),
    )
    if http_client is None and cache_key in _cache:
        return _cache[cache_key]
    adapters: list[LlmAdapter] = [
        _ADAPTER_CLASSES[name](resolved, _key_for(name), http_client=http_client)
        for name in available
    ]
    built: LlmAdapter = (
        adapters[0] if len(adapters) == 1 else FailoverLlmAdapter(adapters, resolved)
    )
    if http_client is None:
        for evicted in _cache.values():
            close = getattr(evicted, "close", None)
            if callable(close):
                close()
        _cache.clear()
        _cache[cache_key] = built
    return built
