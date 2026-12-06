"""M1 acquisition public Python facade. Other modules import only this file."""

from app.contracts.canonical import MarketDataSource
from app.modules.m1_acquisition.adapters.fake_market_data_source import FakeMarketDataSource
from app.modules.m1_acquisition.adapters.sec_edgar_client import SecEdgarClient
from app.modules.m1_acquisition.domain.acquisition_service import (
    IngestionOutcome,
    ingest_company,
    load_proposed_candidates,
    search_companies,
)
from app.modules.m1_acquisition.domain.errors import AcquisitionDomainError
from app.modules.m1_acquisition.repository import list_statements_for_company

_DEFAULT_PRICE_SOURCE = FakeMarketDataSource()


def get_edgar_client() -> SecEdgarClient:
    """Return a configured SEC EDGAR client (overridable in FastAPI tests)."""
    return SecEdgarClient()


def get_market_data_source() -> MarketDataSource:
    """Return the configured price adapter (FakeMarketDataSource while provider is TBD)."""
    return _DEFAULT_PRICE_SOURCE


__all__ = [
    "AcquisitionDomainError",
    "FakeMarketDataSource",
    "IngestionOutcome",
    "SecEdgarClient",
    "get_edgar_client",
    "get_market_data_source",
    "ingest_company",
    "list_statements_for_company",
    "load_proposed_candidates",
    "search_companies",
]
