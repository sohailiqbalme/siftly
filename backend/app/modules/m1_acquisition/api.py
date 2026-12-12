"""M1 acquisition public Python facade. Other modules import only this file."""

import atexit
import hashlib
import threading

from sqlalchemy.orm import Session

from app.contracts.canonical import MarketDataSource
from app.contracts.macro import MacroSnapshot
from app.core.config import load_domain_config, settings
from app.modules.m1_acquisition.adapters.fake_market_data_source import FakeMarketDataSource
from app.modules.m1_acquisition.adapters.sec_edgar_client import SecEdgarClient
from app.modules.m1_acquisition.domain.acquisition_service import (
    IngestionOutcome,
    ProposedCandidateList,
    get_proposed_candidate_list,
    ingest_company,
    load_proposed_candidates,
    search_companies,
)
from app.modules.m1_acquisition.domain.data_quality import (
    CORE_STATEMENT_INPUTS,
    DEFAULT_STALE_ANNUAL_DAYS,
)
from app.modules.m1_acquisition.domain.errors import (
    AcquisitionDomainError,
    ProviderFetchError,
)
from app.modules.m1_acquisition.domain.macro_port import MacroDataSource
from app.modules.m1_acquisition.domain.macro_service import MacroService
from app.modules.m1_acquisition.domain.provider_selection import (
    build_macro_service,
    build_market_data_source,
)
from app.modules.m1_acquisition.repository import (
    LatestPriceBar,
    get_latest_price_bar,
    list_statements_for_company,
)

# Shared SEC EDGAR client (M14/M15): one instance per process, so the 10 req/s
# pacing clock and lock in SecEdgarClient are shared across requests instead of
# being rebuilt (and never closed) per request.
_EDGAR_CLIENT_LOCK = threading.Lock()
_EDGAR_CLIENT: SecEdgarClient | None = None
_EDGAR_CLIENT_OVERRIDE: SecEdgarClient | None = None


def get_edgar_client() -> SecEdgarClient:
    """Return the shared SEC EDGAR client, or the test override when one is set."""
    if _EDGAR_CLIENT_OVERRIDE is not None:
        return _EDGAR_CLIENT_OVERRIDE
    global _EDGAR_CLIENT
    if _EDGAR_CLIENT is None:
        with _EDGAR_CLIENT_LOCK:
            if _EDGAR_CLIENT is None:
                _EDGAR_CLIENT = SecEdgarClient()
    return _EDGAR_CLIENT


def override_edgar_client(client: SecEdgarClient | None) -> None:
    """Set (or clear, with None) a test override returned by get_edgar_client."""
    global _EDGAR_CLIENT_OVERRIDE
    _EDGAR_CLIENT_OVERRIDE = client


def close_edgar_client() -> None:
    """Close the shared SEC EDGAR client, if one was created."""
    global _EDGAR_CLIENT
    with _EDGAR_CLIENT_LOCK:
        if _EDGAR_CLIENT is not None:
            _EDGAR_CLIENT.close()
            _EDGAR_CLIENT = None


atexit.register(close_edgar_client)


# Configured price adapter, cached per (provider, key fingerprint) so the
# pacing clock is shared across requests and a settings change (tests,
# key rotation) rebuilds it. The fingerprint is a hash — keys are never
# stored in cache keys, logs, or errors in plain form.
_PRICE_SOURCE_LOCK = threading.Lock()
_PRICE_SOURCE: MarketDataSource | None = None
_PRICE_SOURCE_CACHE_KEY: tuple[str, str, str] | None = None
_PRICE_SOURCE_OVERRIDE: MarketDataSource | None = None


def _providers_config() -> dict[str, object]:
    """Load config/providers.yaml, or {} when it is absent/unreadable."""
    try:
        return load_domain_config("providers.yaml")
    except (FileNotFoundError, ValueError):
        return {}


def _key_fingerprint(*keys: str) -> str:
    return hashlib.sha256("\0".join(keys).encode("utf-8")).hexdigest()


def get_market_data_source() -> MarketDataSource:
    """Return the configured price adapter (free provider or fail-closed).

    PRICE_PROVIDER / config/providers.yaml select twelve_data or massive;
    none, an unknown value, or a missing key returns UnavailablePriceSource
    (health False, no bars) — never the fake adapter in production wiring.
    """
    if _PRICE_SOURCE_OVERRIDE is not None:
        return _PRICE_SOURCE_OVERRIDE
    global _PRICE_SOURCE, _PRICE_SOURCE_CACHE_KEY
    cache_key = (
        settings.price_provider,
        _key_fingerprint(settings.twelve_data_api_key, settings.massive_api_key),
        str(settings.config_dir),
    )
    with _PRICE_SOURCE_LOCK:
        if _PRICE_SOURCE is None or _PRICE_SOURCE_CACHE_KEY != cache_key:
            _PRICE_SOURCE = build_market_data_source(
                settings_provider=settings.price_provider,
                twelve_data_api_key=settings.twelve_data_api_key,
                massive_api_key=settings.massive_api_key,
                config=_providers_config(),
            )
            _PRICE_SOURCE_CACHE_KEY = cache_key
        return _PRICE_SOURCE


def override_market_data_source(source: MarketDataSource | None) -> None:
    """Set (or clear, with None) a test override for get_market_data_source."""
    global _PRICE_SOURCE_OVERRIDE
    _PRICE_SOURCE_OVERRIDE = source


# Macro service (Treasury+BLS+BEA), cached the same way so its in-process
# snapshot cache and provider pacing survive across requests.
_MACRO_SERVICE_LOCK = threading.Lock()
_MACRO_SERVICE: MacroService | None = None
_MACRO_SERVICE_CACHE_KEY: tuple[str, str] | None = None
_MACRO_SOURCE_OVERRIDE: MacroDataSource | None = None


def get_macro_service() -> MacroService:
    """Return the shared macro service, or a single-source override service."""
    if _MACRO_SOURCE_OVERRIDE is not None:
        return MacroService([_MACRO_SOURCE_OVERRIDE], cache_ttl_seconds=0)
    global _MACRO_SERVICE, _MACRO_SERVICE_CACHE_KEY
    cache_key = (
        _key_fingerprint(settings.bls_api_key, settings.bea_api_key),
        str(settings.config_dir),
    )
    with _MACRO_SERVICE_LOCK:
        if _MACRO_SERVICE is None or _MACRO_SERVICE_CACHE_KEY != cache_key:
            _MACRO_SERVICE = build_macro_service(
                bls_api_key=settings.bls_api_key,
                bea_api_key=settings.bea_api_key,
                config=_providers_config(),
            )
            _MACRO_SERVICE_CACHE_KEY = cache_key
        return _MACRO_SERVICE


def get_macro_snapshot() -> MacroSnapshot:
    """Return the current macro snapshot (cached, per-indicator fail-closed)."""
    return get_macro_service().get_snapshot()


def override_macro_source(source: MacroDataSource | None) -> None:
    """Set (or clear, with None) a test override macro source."""
    global _MACRO_SOURCE_OVERRIDE
    _MACRO_SOURCE_OVERRIDE = source


def get_latest_company_price(db: Session, company_id: str) -> LatestPriceBar:
    """Latest stored close for a company, or standard 404 when no bar exists."""
    latest = get_latest_price_bar(db, company_id)
    if latest is None:
        raise AcquisitionDomainError("not_found", 404)
    return latest


__all__ = [
    "AcquisitionDomainError",
    "CORE_STATEMENT_INPUTS",
    "DEFAULT_STALE_ANNUAL_DAYS",
    "FakeMarketDataSource",
    "IngestionOutcome",
    "LatestPriceBar",
    "MacroDataSource",
    "MacroService",
    "MacroSnapshot",
    "ProposedCandidateList",
    "ProviderFetchError",
    "SecEdgarClient",
    "close_edgar_client",
    "get_edgar_client",
    "get_latest_company_price",
    "get_macro_service",
    "get_macro_snapshot",
    "get_market_data_source",
    "get_proposed_candidate_list",
    "ingest_company",
    "list_statements_for_company",
    "load_proposed_candidates",
    "override_edgar_client",
    "override_macro_source",
    "override_market_data_source",
    "search_companies",
]
