"""M1 acquisition FastAPI router (/api/v1/acquisition/*)."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.contracts.canonical import MarketDataSource
from app.contracts.filing_events import FilingEventCheck
from app.contracts.macro import MacroSnapshot
from app.core.db import get_db
from app.core.errors import ErrorResponse
from app.core.security import check_compute_rate_limit
from app.modules.m1_acquisition.adapters.sec_edgar_client import SecEdgarClient
from app.modules.m1_acquisition.api import (
    enforce_ingest_rate_limit,
    enforce_macro_rate_limit,
    get_edgar_client,
    get_filing_event_check,
    get_latest_company_price,
    get_macro_snapshot,
    get_market_data_source,
    get_proposed_candidate_list,
    ingest_company,
    list_statements_for_company,
    search_companies_detailed,
)
from app.modules.m1_acquisition.domain.price_policy import load_price_policy
from app.modules.m1_acquisition.schemas import (
    CandidateListResponse,
    CompanySearchResponse,
    CompanyStatementsResponse,
    IngestionRequest,
    IngestionResponse,
    LatestPriceResponse,
)

router = APIRouter(prefix="/acquisition", tags=["acquisition"])


def _client_ip(request: Request) -> str:
    """Direct peer IP for rate limiting (forwarded headers are not trusted)."""
    return request.client.host if request.client is not None else "unknown"


@router.get(
    "/companies/search",
    response_model=CompanySearchResponse,
    responses={
        429: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def search_companies_endpoint(
    q: Annotated[str, Query(min_length=1, max_length=120)],
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    edgar_client: Annotated[SecEdgarClient, Depends(get_edgar_client)],
) -> CompanySearchResponse:
    """Search supported companies by name or ticker (FR-1, per-IP rate limited).

    Degrades honestly when the directory provider fails: local or
    stale-cached results (or a degraded empty list when saved
    companies were searched and none matched) return 200 with
    ``degraded`` True, an explicit ``state`` and a bilingual notice
    with retry guidance; only when nothing at all could be searched
    does it return the standard bilingual 503 error — never a false
    empty list (FR-24).
    """
    check_compute_rate_limit("company_search", _client_ip(request), default_max_requests=60)
    outcome = search_companies_detailed(q, db=db, edgar_client=edgar_client)
    return CompanySearchResponse(
        companies=outcome.companies,
        degraded=outcome.degraded,
        notice=outcome.notice_en,
        notice_ur=outcome.notice_ur,
        state=outcome.state,
    )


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
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    edgar_client: Annotated[SecEdgarClient, Depends(get_edgar_client)],
    price_source: Annotated[MarketDataSource, Depends(get_market_data_source)],
) -> IngestionResponse:
    """Ingest filings + price bars idempotently and return a DataQualityReport (FR-2, FR-3).

    Per-IP rate limited (config/providers.yaml). Unauthenticated today
    because the web UI triggers ingest without a login; adding auth is a
    recorded decision still to make before public deployment.
    """
    enforce_ingest_rate_limit(_client_ip(request))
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
        filing_events=outcome.filing_event_check,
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
    request: Request,
    market: Annotated[str, Query(min_length=2, max_length=8, pattern=r"^[A-Za-z]{2,8}$")] = "US",
) -> MacroSnapshot:
    """Macro indicators for a market (current sources: US), fail-closed.

    Per-IP rate limited. A non-US market returns per-indicator
    ``unsupported_market`` reason codes; US series are never relabelled.
    """
    enforce_macro_rate_limit(_client_ip(request))
    return get_macro_snapshot(market.strip().upper())


@router.get("/companies/{company_id}/price", response_model=LatestPriceResponse)
def get_company_price_endpoint(
    company_id: str,
    db: Annotated[Session, Depends(get_db)],
    ticker: Annotated[str | None, Query(min_length=1, max_length=32)] = None,
    instrument_id: Annotated[str | None, Query(min_length=1, max_length=128)] = None,
) -> LatestPriceResponse:
    """Latest validated bar as-of labelling (no raw close), or standard 404."""
    latest = get_latest_company_price(db, company_id, ticker=ticker, instrument_id=instrument_id)
    policy = load_price_policy()
    staleness_days = max(0, (datetime.now(UTC).date() - latest.bar.trade_date).days)
    is_stale = staleness_days > policy.latest_stale_after_days
    return LatestPriceResponse(
        company_id=latest.bar.company_id,
        ticker=latest.ticker,
        trade_date=latest.bar.trade_date,
        provider=latest.bar.provider,
        currency=latest.bar.currency,
        exchange_mic=latest.exchange_mic,
        market_code=latest.market_code,
        adjustment=latest.bar.adjustment,
        retrieved_at=latest.retrieved_at,
        staleness_days=staleness_days,
        is_stale=is_stale,
        staleness_label="stale" if is_stale else "fresh",
    )


@router.get("/companies/{company_id}/filing-events", response_model=FilingEventCheck)
def get_company_filing_events_endpoint(
    company_id: str,
    db: Annotated[Session, Depends(get_db)],
) -> FilingEventCheck:
    """Latest OBS-001 filing-event evidence for a company (observation only).

    Dated NT 10-K/NT 10-Q and 8-K Item 4.01/4.02 evidence from the SEC
    submissions feed, with filing links. ``none_found`` always carries
    the checked date range; never checked / unreadable feed is
    ``not_available``. No score, no advice. Unknown company: 404.
    """
    return get_filing_event_check(db, company_id)
