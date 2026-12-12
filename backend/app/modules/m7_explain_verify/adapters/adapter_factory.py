"""Build the default LLM adapter from settings + config (FR-11).

Both providers available: failover (config primary, then backup). One
available: that provider alone. None available: `None`, and the caller
uses the deterministic fallback — honestly, with no fake draft
pretending to be an LLM. Keys come from the environment via settings;
models, timeouts, and shadow prices come from config/providers.yaml.
The optional `local` provider (a server the user runs themselves)
needs no key — it is available when config/providers.yaml names it
and config/llm.yaml enables it; its optional key is LOCAL_SERVER_API_KEY.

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
from app.modules.m7_explain_verify.adapters.local_llm_adapter import LocalLlmAdapter
from app.modules.m7_explain_verify.adapters.provider_config import (
    LlmSettings,
    load_llm_settings,
)

_ADAPTER_CLASSES: dict[
    str, type[GeminiLlmAdapter] | type[GroqLlmAdapter] | type[LocalLlmAdapter]
] = {
    "gemini": GeminiLlmAdapter,
    "groq": GroqLlmAdapter,
    "local": LocalLlmAdapter,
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
        "local": settings.local_server_api_key.get_secret_value(),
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

    def _available(name: str) -> bool:
        if not name:
            return False
        if name == "local":
            # No key needed: enabled in config/llm.yaml is the switch.
            return resolved.local is not None and resolved.local.enabled
        return bool(_key_for(name))

    available = [name for name in order if _available(name)]
    if not available:
        return None
    local_identity: tuple[str, ...] = ()
    if resolved.local is not None:
        # A changed local URL/model/limit must rebuild the adapter, so
        # evidence can never keep going to a previously configured host.
        local = resolved.local
        local_identity = (
            local.base_url,
            local.model,
            str(local.timeout_seconds),
            str(local.total_budget_seconds),
            str(local.max_output_tokens),
            str(local.temperature),
            str(local.allow_non_local),
            str(local.request_json_object),
        )
    cache_key = (
        *(hashlib.sha256(_key_for(name).encode("utf-8")).hexdigest() for name in order),
        resolved.primary,
        resolved.backup,
        *(resolved.provider(name).model for name in order if name in resolved.providers),
        *local_identity,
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
