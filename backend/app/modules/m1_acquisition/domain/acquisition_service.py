"""M1 acquisition orchestration: company search, SEC EDGAR + price ingestion, quality report."""

from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.contracts.canonical import (
    Company,
    DataQualityReport,
    Instrument,
    MarketDataSource,
    PriceBar,
    QualityFlag,
)
from app.core.config import load_domain_config
from app.modules.m1_acquisition import repository
from app.modules.m1_acquisition.adapters.sec_edgar_client import SecEdgarClient
from app.modules.m1_acquisition.domain.data_quality import evaluate_ingestion_quality
from app.modules.m1_acquisition.domain.edgar_parser import (
    parse_company_directory,
    parse_submissions_and_facts,
    search_directory_entries,
)
from app.modules.m1_acquisition.domain.errors import AcquisitionDomainError


@dataclass(frozen=True)
class IngestionOutcome:
    """Structured result of one idempotent company ingestion run."""

    company: Company
    instrument: Instrument
    statements_ingested: int
    statements_skipped_duplicate: int
    price_bars_ingested: int
    price_bars_skipped_duplicate: int
    data_quality: DataQualityReport


def load_proposed_candidates() -> dict[str, object]:
    """Load proposed 30-company / 5-sector candidate list from config/companies.yaml."""
    return load_domain_config("companies.yaml")


def search_companies(
    query: str,
    *,
    db: Session | None = None,
    edgar_client: SecEdgarClient | None = None,
) -> list[Company]:
    """Search companies by ticker or name across local DB and/or EDGAR directory (FR-1)."""
    clean = query.strip()
    if not clean:
        return []

    seen_ids: set[str] = set()
    results: list[Company] = []

    if db is not None:
        for comp in repository.search_stored_companies(db, clean):
            if comp.company_id not in seen_ids:
                seen_ids.add(comp.company_id)
                results.append(comp)

    if edgar_client is not None:
        entries = parse_company_directory(edgar_client.fetch_company_directory())
        for comp in search_directory_entries(entries, clean):
            if comp.company_id not in seen_ids:
                seen_ids.add(comp.company_id)
                results.append(comp)

    return results


def _resolve_cik_from_directory(edgar_client: SecEdgarClient, ticker: str) -> str:
    entries = parse_company_directory(edgar_client.fetch_company_directory())
    target = ticker.strip().upper()
    for entry in entries:
        if entry.ticker == target:
            return entry.cik10
    raise AcquisitionDomainError("not_found", 404)


def ingest_company(
    db: Session,
    *,
    ticker: str,
    edgar_client: SecEdgarClient,
    price_source: MarketDataSource,
    cik: str | None = None,
    market_code: str = "US",
    market_name: str = "United States",
    currency: str = "USD",
    exchange_mic: str = "XNAS",
    exchange_name: str = "NASDAQ",
    reference_date: date | None = None,
) -> IngestionOutcome:
    """Ingest filings + price bars idempotently and return a DataQualityReport (FR-2, FR-3)."""
    clean_ticker = ticker.strip().upper()
    if not clean_ticker:
        raise AcquisitionDomainError("validation_error", 422)

    resolved_cik = (
        cik.strip().zfill(10)
        if cik is not None and cik.strip()
        else _resolve_cik_from_directory(edgar_client, clean_ticker)
    )

    submissions = edgar_client.fetch_submissions(resolved_cik)
    facts = edgar_client.fetch_company_facts(resolved_cik)

    company, instrument, statements, parser_flags = parse_submissions_and_facts(
        cik10=resolved_cik,
        ticker=clean_ticker,
        submissions_payload=submissions,
        facts_payload=facts,
        market_code=market_code,
        exchange_mic=exchange_mic,
        currency=currency,
    )

    ref_date = reference_date if reference_date is not None else date.today()
    price_bars: list[PriceBar] = []
    if price_source.health_check():
        price_bars = price_source.fetch_daily_prices(
            symbol=clean_ticker,
            market_code=market_code,
            start_date=ref_date - timedelta(days=365 * 5),
            end_date=ref_date,
        )
    else:
        parser_flags.append(
            QualityFlag(
                code="PRICE_PROVIDER_UNAVAILABLE",
                severity="warning",
                field="price_bars",
                reason=f"Price adapter {price_source.provider_name} reported unhealthy.",
            )
        )

    repository.ensure_market_and_exchange(
        db,
        market_code=market_code,
        market_name=market_name,
        currency=currency,
        exchange_mic=exchange_mic,
        exchange_name=exchange_name,
    )
    repository.upsert_company(db, company)
    persisted_instrument_id = repository.upsert_instrument(db, instrument)

    stmts_added = 0
    stmts_skipped = 0
    for stmt in statements:
        if repository.insert_statement_if_absent(db, stmt):
            stmts_added += 1
        else:
            stmts_skipped += 1

    bars_added = 0
    bars_skipped = 0
    for bar in price_bars:
        if repository.insert_price_bar_if_absent(db, bar, persisted_instrument_id):
            bars_added += 1
        else:
            bars_skipped += 1

    db.commit()

    dq_report = evaluate_ingestion_quality(
        company=company,
        statements=statements,
        price_bars=price_bars,
        parser_flags=parser_flags,
        reference_date=ref_date,
    )
    return IngestionOutcome(
        company=company,
        instrument=instrument,
        statements_ingested=stmts_added,
        statements_skipped_duplicate=stmts_skipped,
        price_bars_ingested=bars_added,
        price_bars_skipped_duplicate=bars_skipped,
        data_quality=dq_report,
    )
