"""Composition root for M1 free-provider adapters (selection + wiring).

One job: turn (settings values, config/providers.yaml mapping) into a
configured MarketDataSource and MacroService. This lives outside domain/
so domain code never imports concrete adapters; api.py is the only caller.

Selection precedence (fixed, documented in config/providers.yaml and
.env.example): a non-empty env PRICE_PROVIDER wins over YAML
``price.provider``; ``PRICE_PROVIDER=none`` explicitly disables prices;
unset/blank env uses YAML; an unknown value fails closed and never falls
back. Missing/malformed config, an invalid base URL, or an out-of-range
numeric value fails closed to an unavailable adapter — hard-coded
endpoints are never resurrected.
"""

from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from urllib.parse import urlparse

from app.contracts.canonical import MarketDataSource
from app.core.security_guards import validate_outbound_url
from app.modules.m1_acquisition.adapters.bea_macro_source import BeaMacroSource
from app.modules.m1_acquisition.adapters.bls_macro_source import BlsMacroSource
from app.modules.m1_acquisition.adapters.massive_price_source import MassivePriceSource
from app.modules.m1_acquisition.adapters.treasury_macro_source import TreasuryMacroSource
from app.modules.m1_acquisition.adapters.twelve_data_price_source import (
    TwelveDataPriceSource,
)
from app.modules.m1_acquisition.adapters.unavailable_macro_source import (
    UnavailableMacroSource,
)
from app.modules.m1_acquisition.adapters.unavailable_price_source import (
    UnavailablePriceSource,
)
from app.modules.m1_acquisition.domain.macro_port import (
    BEA_INDICATOR_IDS,
    BLS_INDICATOR_IDS,
    TREASURY_INDICATOR_IDS,
    MacroDataSource,
)
from app.modules.m1_acquisition.domain.macro_service import MacroService

REAL_PRICE_PROVIDERS = ("twelve_data", "massive")


def _mapping(value: object) -> Mapping[str, object] | None:
    return value if isinstance(value, Mapping) else None


def _text(value: object) -> str | None:
    return value.strip() if isinstance(value, str) and value.strip() else None


def _number(value: object, *, minimum: float, maximum: float) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if minimum <= number <= maximum else None


def _integer(value: object, *, minimum: int, maximum: int) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if minimum <= value <= maximum else None


def _valid_https_url(value: object, *, allow_query: bool = False) -> str | None:
    """Absolute https URL with a host and no credentials/fragment."""
    text = _text(value)
    if text is None:
        return None
    parsed = urlparse(text)
    if parsed.scheme != "https" or not parsed.netloc or not parsed.hostname:
        return None
    if parsed.username or parsed.password or parsed.fragment:
        return None
    if parsed.query and not allow_query:
        return None
    return text


def _pinned(url: str | None, hosts: frozenset[str]) -> str | None:
    """Config URL only when its host is the provider's pinned host.

    A config edit pointing a provider at another host (SSRF via
    config) fails closed to the unavailable adapter, never fetches.
    """
    if url is None:
        return None
    try:
        return validate_outbound_url(url, allowed_hosts=hosts)
    except ValueError:
        return None


def selected_price_provider(settings_provider: str, config: Mapping[str, object] | None) -> str:
    """Resolve the effective price provider name (env wins, then YAML)."""
    env_value = settings_provider.strip().lower()
    if env_value:
        return env_value  # real, none, or unknown (unknown fails closed later)
    price_cfg = _mapping(config.get("price")) if config is not None else None
    yaml_value = _text(price_cfg.get("provider")) if price_cfg is not None else None
    return yaml_value.lower() if yaml_value else "none"


def _unconfigured(provider: str) -> UnavailablePriceSource:
    return UnavailablePriceSource(
        f"{provider}-unconfigured",
        "The selected price provider is not configured correctly; "
        "price metrics stay Not available.",
    )


def build_market_data_source(
    *,
    settings_provider: str,
    twelve_data_api_key: str,
    massive_api_key: str,
    config: Mapping[str, object] | None,
) -> MarketDataSource:
    """Build the configured price adapter, failing closed when unusable."""
    provider = selected_price_provider(settings_provider, config)
    if provider == "none":
        return UnavailablePriceSource()
    if provider not in REAL_PRICE_PROVIDERS:
        return UnavailablePriceSource(
            "none-configured",
            "The configured price provider is not recognised; price metrics stay Not available.",
        )
    api_key = twelve_data_api_key if provider == "twelve_data" else massive_api_key
    if not api_key.strip():
        return _unconfigured(provider)
    price_cfg = _mapping(config.get("price")) if config is not None else None
    if price_cfg is None:
        return _unconfigured(provider)
    timeout = _number(price_cfg.get("timeout_seconds"), minimum=0.1, maximum=120)
    max_retries = _integer(price_cfg.get("max_retries"), minimum=0, maximum=5)
    max_response_bytes = _integer(
        price_cfg.get("max_response_bytes"), minimum=1024, maximum=64 * 1024 * 1024
    )
    provider_cfg = _mapping(price_cfg.get(provider))
    if timeout is None or max_retries is None or max_response_bytes is None or provider_cfg is None:
        return _unconfigured(provider)
    base_url = _pinned(
        _valid_https_url(provider_cfg.get("base_url")),
        frozenset({"api.twelvedata.com"})
        if provider == "twelve_data"
        else frozenset({"api.massive.com"}),
    )
    min_interval = _number(provider_cfg.get("min_interval_seconds"), minimum=0, maximum=3600)
    daily_quota = _integer(provider_cfg.get("daily_call_quota"), minimum=1, maximum=1_000_000)
    if base_url is None or min_interval is None or daily_quota is None:
        return _unconfigured(provider)
    if provider == "twelve_data":
        max_output_size = _integer(provider_cfg.get("max_output_size"), minimum=1, maximum=5000)
        if max_output_size is None:
            return _unconfigured(provider)
        return TwelveDataPriceSource(
            api_key,
            base_url=base_url,
            timeout_seconds=timeout,
            max_retries=max_retries,
            min_interval_seconds=min_interval,
            max_output_size=max_output_size,
            max_response_bytes=max_response_bytes,
            daily_call_quota=daily_quota,
        )
    max_history_days = _integer(provider_cfg.get("max_history_days"), minimum=1, maximum=36500)
    page_limit = _integer(provider_cfg.get("page_limit"), minimum=1, maximum=50000)
    raw_mics = provider_cfg.get("supported_exchange_mics")
    mics = (
        [mic.strip().upper() for mic in raw_mics if isinstance(mic, str) and mic.strip()]
        if isinstance(raw_mics, list)
        else []
    )
    if max_history_days is None or page_limit is None or not mics:
        return _unconfigured(provider)
    return MassivePriceSource(
        api_key,
        base_url=base_url,
        timeout_seconds=timeout,
        max_retries=max_retries,
        min_interval_seconds=min_interval,
        max_history_days=max_history_days,
        page_limit=page_limit,
        max_response_bytes=max_response_bytes,
        daily_call_quota=daily_quota,
        supported_exchange_mics=mics,
    )


def _freshness_days(value: object) -> dict[str, int] | None:
    mapping = _mapping(value)
    if mapping is None:
        return None
    result: dict[str, int] = {}
    for key, raw in mapping.items():
        days = _integer(raw, minimum=1, maximum=3650)
        if days is None:
            return None
        result[str(key)] = days
    return result


def _plausible_ranges(value: object) -> dict[str, tuple[Decimal, Decimal]] | None:
    mapping = _mapping(value)
    if mapping is None:
        return None
    result: dict[str, tuple[Decimal, Decimal]] = {}
    for key, raw in mapping.items():
        if not isinstance(raw, list) or len(raw) != 2:
            return None
        try:
            low, high = Decimal(str(raw[0])), Decimal(str(raw[1]))
        except InvalidOperation:
            return None
        if not (low.is_finite() and high.is_finite() and low <= high):
            return None
        result[str(key)] = (low, high)
    return result


def build_macro_service(
    *,
    bls_api_key: str,
    bea_api_key: str,
    config: Mapping[str, object] | None,
) -> MacroService:
    """Build the Treasury+BLS+BEA macro service from config/providers.yaml.

    Any source whose endpoint/series config is missing or invalid becomes
    an UnavailableMacroSource (not_configured); the rest still serve.
    """
    macro_cfg = _mapping(config.get("macro")) if config is not None else None
    if macro_cfg is None:
        sources: list[MacroDataSource] = [
            UnavailableMacroSource("US Treasury", TREASURY_INDICATOR_IDS),
            UnavailableMacroSource("BLS", BLS_INDICATOR_IDS),
            UnavailableMacroSource("BEA", BEA_INDICATOR_IDS),
        ]
        return MacroService(sources, cache_ttl_seconds=0, negative_cache_ttl_seconds=0)

    market_code = (_text(macro_cfg.get("market_code")) or "US").upper()
    cache_ttl = _number(macro_cfg.get("cache_ttl_seconds"), minimum=0, maximum=7 * 86400)
    negative_ttl = _number(macro_cfg.get("negative_cache_ttl_seconds"), minimum=0, maximum=86400)
    # Optional failure-class TTLs (AUD-013); absent/invalid falls back to
    # MacroService defaults rather than disabling the whole service.
    permanent_ttl = _number(
        macro_cfg.get("permanent_cache_ttl_seconds"), minimum=0, maximum=7 * 86400
    )
    rate_limited_ttl = _number(
        macro_cfg.get("rate_limited_cache_ttl_seconds"), minimum=0, maximum=86400
    )
    authentication_ttl = _number(
        macro_cfg.get("authentication_cache_ttl_seconds"), minimum=0, maximum=7 * 86400
    )
    quota_ttl = _number(macro_cfg.get("quota_cache_ttl_seconds"), minimum=0, maximum=7 * 86400)
    timeout = _number(macro_cfg.get("timeout_seconds"), minimum=0.1, maximum=120)
    max_retries = _integer(macro_cfg.get("max_retries"), minimum=0, maximum=5)
    max_response_bytes = _integer(
        macro_cfg.get("max_response_bytes"), minimum=1024, maximum=64 * 1024 * 1024
    )
    freshness = _freshness_days(macro_cfg.get("freshness_days"))
    ranges = _plausible_ranges(macro_cfg.get("plausible_ranges"))
    if (
        cache_ttl is None
        or negative_ttl is None
        or timeout is None
        or max_retries is None
        or max_response_bytes is None
        or freshness is None
        or ranges is None
    ):
        sources = [
            UnavailableMacroSource("US Treasury", TREASURY_INDICATOR_IDS),
            UnavailableMacroSource("BLS", BLS_INDICATOR_IDS),
            UnavailableMacroSource("BEA", BEA_INDICATOR_IDS),
        ]
        return MacroService(
            sources, market_code=market_code, cache_ttl_seconds=0, negative_cache_ttl_seconds=0
        )

    treasury_cfg = _mapping(macro_cfg.get("treasury")) or {}
    treasury_url = _pinned(
        _valid_https_url(treasury_cfg.get("yield_curve_url"), allow_query=True),
        frozenset({"home.treasury.gov"}),
    )
    treasury_quota = _integer(treasury_cfg.get("daily_call_quota"), minimum=1, maximum=1_000_000)
    treasury: MacroDataSource = (
        TreasuryMacroSource(
            yield_curve_url=treasury_url,
            timeout_seconds=timeout,
            max_retries=max_retries,
            max_response_bytes=max_response_bytes,
            daily_call_quota=treasury_quota,
        )
        if treasury_url is not None and treasury_quota is not None and "{month}" in treasury_url
        else UnavailableMacroSource("US Treasury", TREASURY_INDICATOR_IDS)
    )

    bls_cfg = _mapping(macro_cfg.get("bls")) or {}
    bls_url = _pinned(_valid_https_url(bls_cfg.get("base_url")), frozenset({"api.bls.gov"}))
    bls_quota = _integer(bls_cfg.get("daily_call_quota"), minimum=1, maximum=1_000_000)
    series_cfg = _mapping(bls_cfg.get("series")) or {}
    bls_series = {
        key: value
        for key in ("cpi", "core_cpi", "unemployment_rate")
        if (value := _text(series_cfg.get(key))) is not None
    }
    bls: MacroDataSource = (
        BlsMacroSource(
            base_url=bls_url,
            api_key=bls_api_key,
            series=bls_series,
            timeout_seconds=timeout,
            max_retries=max_retries,
            max_response_bytes=max_response_bytes,
            daily_call_quota=bls_quota,
        )
        if bls_url is not None and bls_quota is not None and len(bls_series) == 3
        else UnavailableMacroSource("BLS", BLS_INDICATOR_IDS)
    )

    bea_cfg = _mapping(macro_cfg.get("bea")) or {}
    bea_url = _pinned(_valid_https_url(bea_cfg.get("base_url")), frozenset({"apps.bea.gov"}))
    bea_quota = _integer(bea_cfg.get("daily_call_quota"), minimum=1, maximum=1_000_000)
    bea_gdp_table = _text(bea_cfg.get("gdp_table"))
    bea_pce_table = _text(bea_cfg.get("pce_table"))
    bea: MacroDataSource = (
        BeaMacroSource(
            base_url=bea_url,
            api_key=bea_api_key,
            timeout_seconds=timeout,
            max_retries=max_retries,
            max_response_bytes=max_response_bytes,
            daily_call_quota=bea_quota,
            gdp_table=bea_gdp_table or "T10101",
            pce_table=bea_pce_table or "T20804",
        )
        if bea_url is not None and bea_quota is not None
        else UnavailableMacroSource("BEA", BEA_INDICATOR_IDS)
    )

    return MacroService(
        [treasury, bls, bea],
        market_code=market_code,
        cache_ttl_seconds=cache_ttl,
        negative_cache_ttl_seconds=negative_ttl,
        permanent_cache_ttl_seconds=permanent_ttl,
        rate_limited_cache_ttl_seconds=(
            rate_limited_ttl if rate_limited_ttl is not None else 3600.0
        ),
        authentication_cache_ttl_seconds=authentication_ttl,
        quota_cache_ttl_seconds=quota_ttl if quota_ttl is not None else 21600.0,
        freshness_days=freshness,
        plausible_ranges=ranges,
    )
