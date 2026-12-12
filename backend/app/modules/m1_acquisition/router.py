"""M1 acquisition FastAPI router (/api/v1/acquisition/*)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.contracts.canonical import MarketDataSource
from app.contracts.macro import MacroSnapshot
from app.core.db import get_db
from app.modules.m1_acquisition.adapters.sec_edgar_client import SecEdgarClient
from app.modules.m1_acquisition.api import (
    get_edgar_client,
    get_latest_company_price,
    get_macro_snapshot,
    get_market_data_source,
    get_proposed_candidate_list,
    ingest_company,
    list_statements_for_company,
    search_companies,
)
from app.modules.m1_acquisition.schemas import (
    CandidateListResponse,
    CompanySearchResponse,
    CompanyStatementsResponse,
    IngestionRequest,
    IngestionResponse,
    LatestPriceResponse,
)

router = APIRouter(prefix="/acquisition", tags=["acquisition"])


@router.get("/companies/search", response_model=CompanySearchResponse)
def search_companies_endpoint(
    q: Annotated[str, Query(min_length=1, max_length=120)],
    db: Annotated[Session, Depends(get_db)],
    edgar_client: Annotated[SecEdgarClient, Depends(get_edgar_client)],
) -> CompanySearchResponse:
    """Search supported companies by name or ticker (FR-1)."""
    return CompanySearchResponse(companies=search_companies(q, db=db, edgar_client=edgar_client))


@router.get("/companies/candidates", response_model=CandidateListResponse)
def list_candidate_companies_endpoint() -> CandidateListResponse:
    """Return proposed 30-company / 5-sector candidate configuration (ADR-0010)."""
    candidates = get_proposed_candidate_list()
    return CandidateListResponse(
        status=candidates.status,
        prototype_test_set=list(candidates.prototype_test_set),
        sectors={sec: list(tickers) for sec, tickers in candidates.sectors.items()},
    )


@router.post("/ingest", response_model=IngestionResponse)
def ingest_company_endpoint(
    payload: IngestionRequest,
    db: Annotated[Session, Depends(get_db)],
    edgar_client: Annotated[SecEdgarClient, Depends(get_edgar_client)],
    price_source: Annotated[MarketDataSource, Depends(get_market_data_source)],
) -> IngestionResponse:
    """Ingest filings + price bars idempotently and return a DataQualityReport (FR-2, FR-3)."""
    outcome = ingest_company(
        db,
        ticker=payload.ticker,
        cik=payload.cik,
        edgar_client=edgar_client,
        price_source=price_source,
        market_code=payload.market_code,
        market_name=payload.market_name,
        currency=payload.currency,
        exchange_mic=payload.exchange_mic,
        exchange_name=payload.exchange_name,
    )
    return IngestionResponse(
        company=outcome.company,
        instrument=outcome.instrument,
        statements_ingested=outcome.statements_ingested,
        statements_skipped_duplicate=outcome.statements_skipped_duplicate,
        price_bars_ingested=outcome.price_bars_ingested,
        price_bars_skipped_duplicate=outcome.price_bars_skipped_duplicate,
        data_quality=outcome.data_quality,
    )


@router.get("/companies/{company_id}/statements", response_model=CompanyStatementsResponse)
def list_company_statements_endpoint(
    company_id: str,
    db: Annotated[Session, Depends(get_db)],
) -> CompanyStatementsResponse:
    """List normalized FinancialStatements stored for a canonical company."""
    return CompanyStatementsResponse(
        company_id=company_id,
        statements=list_statements_for_company(db, company_id),
    )


@router.get("/macro", response_model=MacroSnapshot)
def get_macro_endpoint(
    snapshot: Annotated[MacroSnapshot, Depends(get_macro_snapshot)],
) -> MacroSnapshot:
    """Macro indicators from Treasury/BLS/BEA, per-indicator fail-closed."""
    return snapshot


@router.get("/companies/{company_id}/price", response_model=LatestPriceResponse)
def get_company_price_endpoint(
    company_id: str,
    db: Annotated[Session, Depends(get_db)],
) -> LatestPriceResponse:
    """Latest stored close with source + as-of date, or standard 404."""
    latest = get_latest_company_price(db, company_id)
    return LatestPriceResponse(
        company_id=latest.bar.company_id,
        ticker=latest.ticker,
        close=str(latest.bar.close),
        trade_date=latest.bar.trade_date,
        provider=latest.bar.provider,
        currency=latest.bar.currency,
    )
