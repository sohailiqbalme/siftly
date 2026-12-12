"""Build the default LLM adapter from settings + config (FR-11).

Both keys present: failover (config primary, then backup). One key:
that provider alone. No keys: `None`, and the caller uses the
deterministic fallback — honestly, with no fake draft pretending to be
an LLM. Keys come from the environment via settings; models, timeouts,
and shadow prices come from config/providers.yaml.

The built adapter is cached per key/model combination so circuit
breaker state survives across requests; changing a key rebuilds it.
"""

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

# (gemini key, groq key, primary, backup, models...) -> built adapter.
# Keys are held in memory only as cache identity; never logged.
_cache: dict[tuple[str, ...], LlmAdapter | None] = {}


def _key_for(provider: str) -> str:
    """The configured API key for a provider, stripped; "" when unset."""
    raw = {
        "gemini": settings.gemini_api_key,
        "groq": settings.groq_api_key,
    }.get(provider, "")
    return raw.strip()


def build_default_llm_adapter(
    llm_settings: LlmSettings | None = None,
    http_client: httpx.Client | None = None,
) -> LlmAdapter | None:
    """Return the configured adapter, or None when no key is configured."""
    resolved = llm_settings if llm_settings is not None else load_llm_settings()
    order = [resolved.primary, resolved.backup]
    available = [name for name in order if name in _ADAPTER_CLASSES and _key_for(name)]
    if not available:
        return None
    cache_key = (
        *(_key_for(name) for name in order),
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
        _cache.clear()
        _cache[cache_key] = built
    return built
