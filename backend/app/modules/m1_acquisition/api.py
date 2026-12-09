"""M1 acquisition public Python facade. Other modules import only this file."""

import atexit
import threading

from app.contracts.canonical import MarketDataSource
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
from app.modules.m1_acquisition.domain.errors import AcquisitionDomainError
from app.modules.m1_acquisition.repository import list_statements_for_company

_DEFAULT_PRICE_SOURCE = FakeMarketDataSource()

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


def get_market_data_source() -> MarketDataSource:
    """Return the configured price adapter (FakeMarketDataSource while provider is TBD)."""
    return _DEFAULT_PRICE_SOURCE


__all__ = [
    "AcquisitionDomainError",
    "CORE_STATEMENT_INPUTS",
    "DEFAULT_STALE_ANNUAL_DAYS",
    "FakeMarketDataSource",
    "IngestionOutcome",
    "ProposedCandidateList",
    "SecEdgarClient",
    "close_edgar_client",
    "get_edgar_client",
    "get_market_data_source",
    "get_proposed_candidate_list",
    "ingest_company",
    "list_statements_for_company",
    "load_proposed_candidates",
    "override_edgar_client",
    "search_companies",
]
