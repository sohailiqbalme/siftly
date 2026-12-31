"""M1 acquisition public Python facade. Other modules import only this file."""

import atexit
import hashlib
import threading
from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from app.contracts.canonical import MarketDataSource, PriceBar
from app.contracts.filing_events import FilingEventCheck
from app.contracts.macro import MacroSnapshot
from app.core.config import load_domain_config, settings
from app.core.security import SlidingWindowRateLimiter
from app.modules.m1_acquisition.adapters.fake_market_data_source import FakeMarketDataSource
from app.modules.m1_acquisition.adapters.sec_edgar_client import SecEdgarClient
from app.modules.m1_acquisition.composition import (
    build_macro_service,
    build_market_data_source,
    selected_price_provider,
)
from app.modules.m1_acquisition.domain.acquisition_service import (
    CompanySearchOutcome,
    IngestionOutcome,
    ProposedCandidateList,
    get_proposed_candidate_list,
    ingest_company,
    load_proposed_candidates,
    search_companies,
    search_companies_detailed,
)
from app.modules.m1_acquisition.domain.data_quality import (
    CORE_STATEMENT_INPUTS,
    DEFAULT_STALE_ANNUAL_DAYS,
)
from app.modules.m1_acquisition.domain.errors import (
    AcquisitionDomainError,
    ProviderFetchError,
)
from app.modules.m1_acquisition.domain.filing_events import load_filing_event_config
from app.modules.m1_acquisition.domain.macro_port import MacroDataSource
from app.modules.m1_acquisition.domain.macro_service import MacroService
from app.modules.m1_acquisition.domain.price_policy import RateLimitPolicy, load_price_policy
from app.modules.m1_acquisition.filing_event_repository import (
    company_exists,
    latest_filing_event_check,
)
from app.modules.m1_acquisition.repository import (
    LatestPriceBar,
    get_latest_price_bar,
    list_statements_for_company,
)
from app.modules.m1_acquisition.repository import (
    get_price_bar_as_of as _get_price_bar_as_of,
)
from app.modules.m1_acquisition.repository import (
    list_price_bar_revisions as _list_price_bar_revisions,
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


def _providers_config() -> dict[str, object] | None:
    """Load config/providers.yaml, or None when absent/malformed.

    None (not {}) is the fail-closed signal: composition turns it into
    unavailable adapters instead of resurrecting hard-coded endpoints.
    """
    try:
        return load_domain_config("providers.yaml")
    except (FileNotFoundError, ValueError):
        return None


def _key_fingerprint(*keys: str) -> str:
    return hashlib.sha256("\0".join(keys).encode("utf-8")).hexdigest()


def configured_price_provider() -> str:
    """Resolved price-provider selection name (env over YAML; no key values).

    For the health/source-status payload: which provider is selected,
    so its configured flag can be reported honestly.
    """
    return selected_price_provider(settings.price_provider, _providers_config())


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
        _key_fingerprint(
            settings.twelve_data_api_key.get_secret_value(),
            settings.massive_api_key.get_secret_value(),
        ),
        str(settings.config_dir),
    )
    with _PRICE_SOURCE_LOCK:
        if _PRICE_SOURCE is None or _PRICE_SOURCE_CACHE_KEY != cache_key:
            previous = _PRICE_SOURCE
            _PRICE_SOURCE = build_market_data_source(
                settings_provider=settings.price_provider,
                twelve_data_api_key=settings.twelve_data_api_key.get_secret_value(),
                massive_api_key=settings.massive_api_key.get_secret_value(),
                config=_providers_config(),
            )
            _PRICE_SOURCE_CACHE_KEY = cache_key
            _close_quietly(previous)
        return _PRICE_SOURCE


def _close_quietly(candidate: object) -> None:
    """Close an adapter/service being replaced; never raise into a request."""
    close = getattr(candidate, "close", None)
    if callable(close):
        try:
            close()
        except Exception:
            pass


def close_market_data_source() -> None:
    """Close the cached price adapter, if one was created."""
    global _PRICE_SOURCE, _PRICE_SOURCE_CACHE_KEY
    with _PRICE_SOURCE_LOCK:
        _close_quietly(_PRICE_SOURCE)
        _PRICE_SOURCE = None
        _PRICE_SOURCE_CACHE_KEY = None


atexit.register(close_market_data_source)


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
        _key_fingerprint(
            settings.bls_api_key.get_secret_value(),
            settings.bea_api_key.get_secret_value(),
        ),
        str(settings.config_dir),
    )
    with _MACRO_SERVICE_LOCK:
        if _MACRO_SERVICE is None or _MACRO_SERVICE_CACHE_KEY != cache_key:
            previous = _MACRO_SERVICE
            _MACRO_SERVICE = build_macro_service(
                bls_api_key=settings.bls_api_key.get_secret_value(),
                bea_api_key=settings.bea_api_key.get_secret_value(),
                config=_providers_config(),
            )
            _MACRO_SERVICE_CACHE_KEY = cache_key
            _close_quietly(previous)
        return _MACRO_SERVICE


def close_macro_service() -> None:
    """Close the cached macro service and its source clients."""
    global _MACRO_SERVICE, _MACRO_SERVICE_CACHE_KEY
    with _MACRO_SERVICE_LOCK:
        _close_quietly(_MACRO_SERVICE)
        _MACRO_SERVICE = None
        _MACRO_SERVICE_CACHE_KEY = None


atexit.register(close_macro_service)


def get_macro_snapshot(market_code: str = "US") -> MacroSnapshot:
    """Return the macro snapshot for a market (cached, fail-closed).

    Current sources are US sources; another market returns per-indicator
    ``unsupported_market`` entries instead of relabelled US data.
    """
    return get_macro_service().get_snapshot(market_code)


def override_macro_source(source: MacroDataSource | None) -> None:
    """Set (or clear, with None) a test override macro source."""
    global _MACRO_SOURCE_OVERRIDE
    _MACRO_SOURCE_OVERRIDE = source


def get_filing_event_check(db: Session, company_id: str) -> FilingEventCheck:
    """Latest OBS-001 filing-event check for a company (observation only).

    Unknown company -> standard 404. A known company that was never
    checked (or whose database predates migration 0008) returns
    ``not_available`` with no checked range — never "none found".
    """
    if not company_exists(db, company_id):
        raise AcquisitionDomainError("not_found", 404)
    return latest_filing_event_check(
        db, company_id, observation_version=load_filing_event_config().version
    )


def get_latest_company_price(
    db: Session,
    company_id: str,
    *,
    ticker: str | None = None,
    instrument_id: str | None = None,
    now: datetime | None = None,
) -> LatestPriceBar:
    """Latest validated bar for a company, or standard 404 when none exists.

    Completed-session cap and provider precedence come from
    config/providers.yaml (price policy).
    """
    policy = load_price_policy()
    moment = now if now is not None else datetime.now(UTC)
    # Market is unknown until the bar is read; cap by the most conservative
    # completed session across configured markets, else yesterday (UTC).
    caps = [policy.latest_completed_session(code, moment) for code in policy.markets]
    reference = min(caps) if caps else policy.latest_completed_session("", moment)
    latest = get_latest_price_bar(
        db,
        company_id,
        reference_date=reference,
        provider_precedence=policy.provider_precedence,
        ticker=ticker,
        instrument_id=instrument_id,
    )
    if latest is None:
        raise AcquisitionDomainError("not_found", 404)
    return latest


def list_price_bar_revisions(
    db: Session,
    *,
    instrument_id: str,
    trade_date: date,
    provider: str,
    adjustment: str | None = None,
) -> list[PriceBar]:
    """Retained versions of one bar identity (AUD-024), oldest first."""
    return _list_price_bar_revisions(
        db,
        instrument_id=instrument_id,
        trade_date=trade_date,
        provider=provider,
        adjustment=adjustment,
    )


def get_price_bar_as_of(
    db: Session,
    *,
    instrument_id: str,
    trade_date: date,
    provider: str,
    as_of: datetime,
    adjustment: str | None = None,
) -> PriceBar | None:
    """Bar version known at ``as_of`` by retrieval time, or None."""
    return _get_price_bar_as_of(
        db,
        instrument_id=instrument_id,
        trade_date=trade_date,
        provider=provider,
        as_of=as_of,
        adjustment=adjustment,
    )


# Per-IP rate limits for the ingest + macro endpoints (config/providers.yaml).
# Ingest is intentionally unauthenticated today because the web UI triggers
# it without a login; rate limiting is the guard until an auth decision is
# recorded (see specs/free-providers/spec.md). Reuses the M11 limiter
# primitive from core.security.
_RATE_LIMITERS: dict[tuple[str, int, float], SlidingWindowRateLimiter] = {}
_RATE_LIMITERS_LOCK = threading.Lock()


def _enforce_rate_limit(kind: str, client_ip: str, policy: RateLimitPolicy) -> None:
    key = (kind, policy.max_requests, policy.window_seconds)
    with _RATE_LIMITERS_LOCK:
        limiter = _RATE_LIMITERS.get(key)
        if limiter is None:
            limiter = SlidingWindowRateLimiter(
                max_requests=policy.max_requests, window_seconds=policy.window_seconds
            )
            _RATE_LIMITERS[key] = limiter
    if not limiter.allow(f"{kind}:{client_ip}"):
        raise AcquisitionDomainError("rate_limited", 429)


def enforce_ingest_rate_limit(client_ip: str) -> None:
    """429 (standard error shape) when this IP ingests too often."""
    _enforce_rate_limit("ingest", client_ip, load_price_policy().ingest_rate_limit)


def enforce_macro_rate_limit(client_ip: str) -> None:
    """429 (standard error shape) when this IP polls macro too often."""
    _enforce_rate_limit("macro", client_ip, load_price_policy().macro_rate_limit)


def reset_rate_limiters() -> None:
    """Drop cached rate limiters (tests / config reload)."""
    with _RATE_LIMITERS_LOCK:
        _RATE_LIMITERS.clear()


__all__ = [
    "AcquisitionDomainError",
    "CORE_STATEMENT_INPUTS",
    "CompanySearchOutcome",
    "DEFAULT_STALE_ANNUAL_DAYS",
    "FakeMarketDataSource",
    "FilingEventCheck",
    "IngestionOutcome",
    "LatestPriceBar",
    "MacroDataSource",
    "MacroService",
    "MacroSnapshot",
    "ProposedCandidateList",
    "ProviderFetchError",
    "SecEdgarClient",
    "close_edgar_client",
    "close_macro_service",
    "close_market_data_source",
    "configured_price_provider",
    "enforce_ingest_rate_limit",
    "enforce_macro_rate_limit",
    "reset_rate_limiters",
    "get_edgar_client",
    "get_filing_event_check",
    "get_latest_company_price",
    "get_price_bar_as_of",
    "list_price_bar_revisions",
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
    "search_companies_detailed",
]
