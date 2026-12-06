"""M1 acquisition FastAPI router (/api/v1/acquisition/*)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.contracts.canonical import MarketDataSource
from app.core.db import get_db
from app.modules.m1_acquisition.adapters.sec_edgar_client import SecEdgarClient
from app.modules.m1_acquisition.api import (
    get_edgar_client,
    get_market_data_source,
    ingest_company,
    list_statements_for_company,
    load_proposed_candidates,
    search_companies,
)
from app.modules.m1_acquisition.schemas import (
    CandidateListResponse,
    CompanySearchResponse,
    CompanyStatementsResponse,
    IngestionRequest,
    IngestionResponse,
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
    cfg = load_proposed_candidates()
    raw_proto = cfg.get("prototype_test_set", [])
    raw_sectors = cfg.get("sectors", {})
    prototype = [str(item) for item in raw_proto] if isinstance(raw_proto, list) else []
    sectors: dict[str, list[str]] = (
        {
            str(sec): [str(t) for t in tickers]
            for sec, tickers in raw_sectors.items()
            if isinstance(tickers, list)
        }
        if isinstance(raw_sectors, dict)
        else {}
    )
    return CandidateListResponse(
        status=str(cfg.get("status", "proposed")),
        prototype_test_set=prototype,
        sectors=sectors,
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
