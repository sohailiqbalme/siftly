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

from pydantic import BaseModel


class SourceConfigured(BaseModel):
    """One source's configured flag (never a key value)."""

    configured: bool


class PriceSourceStatus(SourceConfigured):
    """Price source: configured flag plus the selected provider name."""

    provider: str | None = None


class MacroSourceStatus(SourceConfigured):
    """Macro source with per-part flags (Treasury/BLS keyless, BEA key)."""

    treasury: bool
    bls: bool
    bea: bool


class LlmSourceStatus(SourceConfigured):
    """Explanation source with per-provider key-presence flags."""

    gemini: bool
    groq: bool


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
    providers_config: Mapping[str, object] | None,
) -> SourcesStatus:
    """Derive configured-source booleans from settings + providers config.

    ``price_provider`` is the already-resolved selection (env over
    YAML, see m1 composition); an unknown/none selection or a missing
    key for the selected provider reads not configured. Macro parts
    mirror the macro composition root: Treasury needs its configured
    URL, BLS its URL + series, BEA its URL + key.
    """
    provider = price_provider.strip().lower()
    price_configured = (provider == "twelve_data" and twelve_data_key_present) or (
        provider == "massive" and massive_key_present
    )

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
        ),
        macro=MacroSourceStatus(
            configured=treasury and bls and bea,
            treasury=treasury,
            bls=bls,
            bea=bea,
        ),
        llm=LlmSourceStatus(
            configured=gemini_key_present or groq_key_present,
            gemini=gemini_key_present,
            groq=groq_key_present,
        ),
        # Voice transcription is Groq Whisper; read-aloud is the browser.
        voice=SourceConfigured(configured=groq_key_present),
    )
