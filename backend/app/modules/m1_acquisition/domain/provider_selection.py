"""Free-provider selection from config/providers.yaml + env keys.

One job: turn (settings values, providers.yaml mapping) into a configured
MarketDataSource and MacroService. Selection rules (spec free-providers):
PRICE_PROVIDER env (settings.price_provider) wins when it names a real
provider; otherwise config price.provider is used; ``none``, an unknown
value, or a missing API key all fail closed to UnavailablePriceSource.
settings.price_provider defaults to "" (use YAML); an explicit
PRICE_PROVIDER=none overrides a provider set in YAML and disables prices.
"""

from collections.abc import Mapping

from app.contracts.canonical import MarketDataSource
from app.modules.m1_acquisition.adapters.bea_macro_source import BeaMacroSource
from app.modules.m1_acquisition.adapters.bls_macro_source import BlsMacroSource
from app.modules.m1_acquisition.adapters.massive_price_source import MassivePriceSource
from app.modules.m1_acquisition.adapters.treasury_macro_source import TreasuryMacroSource
from app.modules.m1_acquisition.adapters.twelve_data_price_source import (
    TwelveDataPriceSource,
)
from app.modules.m1_acquisition.adapters.unavailable_price_source import (
    UnavailablePriceSource,
)
from app.modules.m1_acquisition.domain.macro_service import MacroService

REAL_PRICE_PROVIDERS = ("twelve_data", "massive")


def _mapping(value: object) -> Mapping[str, object]:
    return value if isinstance(value, Mapping) else {}


def _text(value: object, default: str) -> str:
    return value if isinstance(value, str) and value.strip() else default


def _number(value: object, default: float) -> float:
    if isinstance(value, bool):
        return default
    if isinstance(value, (int, float)) and value >= 0:
        return float(value)
    return default


def selected_price_provider(settings_provider: str, config: Mapping[str, object]) -> str:
    """Resolve the effective price provider name (env wins, then YAML)."""
    env_value = settings_provider.strip().lower()
    if env_value in REAL_PRICE_PROVIDERS or env_value == "none":
        return env_value
    if env_value != "":
        return env_value  # unknown env value: fail closed, do not fall back
    yaml_value = _text(_mapping(config.get("price")).get("provider"), "none")
    return yaml_value.strip().lower()


def build_market_data_source(
    *,
    settings_provider: str,
    twelve_data_api_key: str,
    massive_api_key: str,
    config: Mapping[str, object],
) -> MarketDataSource:
    """Build the configured price adapter, failing closed when unusable."""
    provider = selected_price_provider(settings_provider, config)
    price_cfg = _mapping(config.get("price"))
    timeout = _number(price_cfg.get("timeout_seconds"), 10.0)
    max_retries = int(_number(price_cfg.get("max_retries"), 1.0))
    if provider == "twelve_data":
        if not twelve_data_api_key.strip():
            return UnavailablePriceSource(
                "twelve_data-unconfigured",
                "Twelve Data is selected but TWELVE_DATA_API_KEY is not configured.",
            )
        cfg = _mapping(price_cfg.get("twelve_data"))
        return TwelveDataPriceSource(
            twelve_data_api_key,
            base_url=_text(cfg.get("base_url"), "https://api.twelvedata.com"),
            timeout_seconds=timeout,
            max_retries=max_retries,
            min_interval_seconds=_number(cfg.get("min_interval_seconds"), 8.0),
        )
    if provider == "massive":
        if not massive_api_key.strip():
            return UnavailablePriceSource(
                "massive-unconfigured",
                "Massive is selected but MASSIVE_API_KEY is not configured.",
            )
        cfg = _mapping(price_cfg.get("massive"))
        return MassivePriceSource(
            massive_api_key,
            base_url=_text(cfg.get("base_url"), "https://api.massive.com"),
            timeout_seconds=timeout,
            max_retries=max_retries,
            min_interval_seconds=_number(cfg.get("min_interval_seconds"), 13.0),
        )
    if provider == "none":
        return UnavailablePriceSource()
    return UnavailablePriceSource(
        "none-configured",
        f"Unknown PRICE_PROVIDER value {provider!r}; expected none, twelve_data, or massive.",
    )


def build_macro_service(
    *,
    bls_api_key: str,
    bea_api_key: str,
    config: Mapping[str, object],
) -> MacroService:
    """Build the Treasury+BLS+BEA macro service from config/providers.yaml."""
    macro_cfg = _mapping(config.get("macro"))
    timeout = _number(macro_cfg.get("timeout_seconds"), 10.0)
    treasury_cfg = _mapping(macro_cfg.get("treasury"))
    bls_cfg = _mapping(macro_cfg.get("bls"))
    bea_cfg = _mapping(macro_cfg.get("bea"))
    bls_series_raw = _mapping(bls_cfg.get("series"))
    bls_series = {
        str(key): value
        for key, value in bls_series_raw.items()
        if isinstance(value, str) and value.strip()
    }
    return MacroService(
        [
            TreasuryMacroSource(
                yield_curve_url=_text(
                    treasury_cfg.get("yield_curve_url"),
                    "https://home.treasury.gov/resource-center/data-chart-center/"
                    "interest-rates/dailyTextView?type=daily_treasury_yield_curve"
                    "&field_tdr_date_value_month={month}",
                ),
                timeout_seconds=timeout,
            ),
            BlsMacroSource(
                base_url=_text(bls_cfg.get("base_url"), "https://api.bls.gov/publicAPI"),
                api_key=bls_api_key,
                series=bls_series,
                timeout_seconds=timeout,
            ),
            BeaMacroSource(
                base_url=_text(bea_cfg.get("base_url"), "https://apps.bea.gov/api/data"),
                api_key=bea_api_key,
                timeout_seconds=timeout,
            ),
        ],
        cache_ttl_seconds=_number(macro_cfg.get("cache_ttl_seconds"), 21600.0),
    )
