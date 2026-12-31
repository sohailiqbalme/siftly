"""Configured-source status for the health endpoints (Sources cards).

Reports which data sources are configured, as booleans only — key
values never leave the process. "Configured" means the same thing the
adapters mean: a selected provider with its key present, or a keyless
source (SEC EDGAR filings, US Treasury, BLS) whose endpoint config is
present. Macro is partial when Treasury/BLS are live-capable but the
BEA key is missing; the per-part booleans let the UI say so honestly
instead of "built — key needed" for the whole card.
"""

from collections.abc import Mapping
from typing import Literal

from pydantic import BaseModel

# Price-provider state for the health payload. The primary price
# provider is still TBD (AGENTS rule 6): "none" is the honest shipped
# state, "configured" means a known provider is selected with its key
# present, and "error" means a provider was selected but cannot be
# used (unknown name, or its key is missing). Price-dependent figures
# stay "Not available" in the none and error states; no provider is
# picked or enabled here.
PriceProviderState = Literal["none", "configured", "error"]


class SourceConfigured(BaseModel):
    """One source's configured flag (never a key value)."""

    configured: bool


class PriceSourceStatus(SourceConfigured):
    """Price source: configured flag, selected provider, state, reason.

    ``state`` is one of none/configured/error (see PriceProviderState)
    and ``reason`` is a stable machine-readable code naming why, never
    a key value and never user-facing prose (the UI words it in
    English and Urdu from its own i18n catalogue). ``configured``
    stays as the boolean older clients already read; it is True only
    in the configured state.
    """

    provider: str | None = None
    state: PriceProviderState = "none"
    reason: str = "no_price_provider_selected"


class MacroSourceStatus(SourceConfigured):
    """Macro source with per-part flags (Treasury/BLS keyless, BEA key)."""

    treasury: bool
    bls: bool
    bea: bool


class LlmSourceStatus(SourceConfigured):
    """Explanation source with per-provider configured flags.

    ``local`` (AUD-048j) is the optional self-hosted provider: True
    only when config/llm.yaml enables it with a model AND
    config/providers.yaml names it primary/backup — the same
    conditions under which M7 would actually use it. No URL or model
    name is reported, booleans only like every other source.
    """

    gemini: bool
    groq: bool
    local: bool = False


class SourcesStatus(BaseModel):
    """Every source card's configured state."""

    edgar: SourceConfigured
    price: PriceSourceStatus
    macro: MacroSourceStatus
    llm: LlmSourceStatus
    voice: SourceConfigured


class HealthResponse(BaseModel):
    """Health payload: app status plus configured sources."""

    status: str
    sources: SourcesStatus


_KNOWN_PRICE_PROVIDERS = ("twelve_data", "massive")


def _mapping(value: object) -> Mapping[str, object]:
    return value if isinstance(value, Mapping) else {}


def _has_text(mapping: Mapping[str, object], key: str) -> bool:
    value = mapping.get(key)
    return isinstance(value, str) and bool(value.strip())


def build_sources_status(
    *,
    sec_user_agent: str,
    price_provider: str,
    twelve_data_key_present: bool,
    massive_key_present: bool,
    bea_key_present: bool,
    gemini_key_present: bool,
    groq_key_present: bool,
    local_llm_configured: bool = False,
    providers_config: Mapping[str, object] | None,
) -> SourcesStatus:
    """Derive configured-source booleans from settings + providers config.

    ``price_provider`` is the already-resolved selection (env over
    YAML, see m1 composition). Its state is reported explicitly:
    none/blank selection -> state "none"; a known provider with its
    key present -> "configured"; a known provider without its key or
    an unknown selection -> "error" (fail closed, never a fallback
    provider). Macro parts mirror the macro composition root:
    Treasury needs its configured URL, BLS its URL + series, BEA its
    URL + key.
    """
    provider = price_provider.strip().lower()
    if provider in ("", "none"):
        price_state: PriceProviderState = "none"
        price_reason = "no_price_provider_selected"
    elif provider not in _KNOWN_PRICE_PROVIDERS:
        price_state = "error"
        price_reason = "unknown_price_provider"
    elif (provider == "twelve_data" and twelve_data_key_present) or (
        provider == "massive" and massive_key_present
    ):
        price_state = "configured"
        price_reason = "price_provider_configured"
    else:
        price_state = "error"
        price_reason = "price_provider_key_missing"
    price_configured = price_state == "configured"

    macro_cfg = _mapping(_mapping(providers_config).get("macro"))
    treasury = _has_text(_mapping(macro_cfg.get("treasury")), "yield_curve_url")
    bls_cfg = _mapping(macro_cfg.get("bls"))
    bls_series = _mapping(bls_cfg.get("series"))
    bls = _has_text(bls_cfg, "base_url") and all(
        _has_text(bls_series, key) for key in ("cpi", "core_cpi", "unemployment_rate")
    )
    bea = _has_text(_mapping(macro_cfg.get("bea")), "base_url") and bea_key_present

    return SourcesStatus(
        edgar=SourceConfigured(configured=bool(sec_user_agent.strip())),
        price=PriceSourceStatus(
            configured=price_configured,
            provider=provider if provider in _KNOWN_PRICE_PROVIDERS else None,
            state=price_state,
            reason=price_reason,
        ),
        macro=MacroSourceStatus(
            configured=treasury and bls and bea,
            treasury=treasury,
            bls=bls,
            bea=bea,
        ),
        llm=LlmSourceStatus(
            configured=gemini_key_present or groq_key_present or local_llm_configured,
            gemini=gemini_key_present,
            groq=groq_key_present,
            local=local_llm_configured,
        ),
        # Voice transcription is Groq Whisper; read-aloud is the browser.
        voice=SourceConfigured(configured=groq_key_present),
    )
