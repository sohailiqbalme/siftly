"""M1 acquisition orchestration: company search, SEC EDGAR + price ingestion, quality report."""

import logging
import re
import time
from dataclasses import dataclass
from datetime import date, timedelta
from weakref import WeakKeyDictionary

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
    DirectoryEntry,
    DirectorySearchIndex,
    build_directory_search_index,
    parse_company_directory,
    parse_submissions_and_facts,
    search_directory_index,
)
from app.modules.m1_acquisition.domain.errors import AcquisitionDomainError

logger = logging.getLogger(__name__)

_CIK_PATTERN = re.compile(r"^\d{1,10}$")

# Parsed SEC company directory, cached in-process for 24h per client instance so
# every search does not re-download and re-parse company_tickers.json (M16).
# Keyed weakly by the client itself: when a client is garbage-collected its
# cached directory (and search index) is evicted with it instead of leaking
# forever under a recycled id() key.
_DIRECTORY_TTL_SECONDS = 24 * 60 * 60
_directory_cache: WeakKeyDictionary[
    SecEdgarClient, tuple[float, list[DirectoryEntry], DirectorySearchIndex]
] = WeakKeyDictionary()

# Proposed-candidate config, loaded once per process (P7).
_CANDIDATES_CONFIG: dict[str, object] | None = None


@dataclass(frozen=True)
class ProposedCandidateList:
    """Normalized proposed 30-company / 5-sector candidate configuration."""

    status: str
    prototype_test_set: tuple[str, ...]
    sectors: dict[str, tuple[str, ...]]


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
    """Load proposed 30-company / 5-sector candidate list from config/companies.yaml.

    Loaded once per process; the parsed YAML is reused for every request.
    """
    global _CANDIDATES_CONFIG
    if _CANDIDATES_CONFIG is None:
        _CANDIDATES_CONFIG = load_domain_config("companies.yaml")
    return _CANDIDATES_CONFIG


def get_proposed_candidate_list() -> ProposedCandidateList:
    """Return the normalized proposed-candidate configuration (ADR-0010)."""
    cfg = load_proposed_candidates()
    raw_proto = cfg.get("prototype_test_set", [])
    raw_sectors = cfg.get("sectors", {})
    prototype = tuple(str(item) for item in raw_proto) if isinstance(raw_proto, list) else ()
    sectors: dict[str, tuple[str, ...]] = (
        {
            str(sec): tuple(str(t) for t in tickers)
            for sec, tickers in raw_sectors.items()
            if isinstance(tickers, list)
        }
        if isinstance(raw_sectors, dict)
        else {}
    )
    return ProposedCandidateList(
        status=str(cfg.get("status", "proposed")),
        prototype_test_set=prototype,
        sectors=sectors,
    )


def _load_directory(
    edgar_client: SecEdgarClient,
) -> tuple[list[DirectoryEntry], DirectorySearchIndex]:
    """Return parsed SEC directory entries plus their search index, cached 24h per client."""
    now = time.monotonic()
    cached = _directory_cache.get(edgar_client)
    if cached is not None and cached[0] > now:
        return cached[1], cached[2]
    entries = parse_company_directory(edgar_client.fetch_company_directory())
    index = build_directory_search_index(entries)
    _directory_cache[edgar_client] = (now + _DIRECTORY_TTL_SECONDS, entries, index)
    return entries, index


def _get_directory_index(edgar_client: SecEdgarClient) -> DirectorySearchIndex:
    """Return the SEC directory search index, built once with the cached directory."""
    return _load_directory(edgar_client)[1]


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
        index = _get_directory_index(edgar_client)
        for comp in search_directory_index(index, clean):
            if comp.company_id not in seen_ids:
                seen_ids.add(comp.company_id)
                results.append(comp)

    return results


def _resolve_cik_from_directory(edgar_client: SecEdgarClient, ticker: str) -> str:
    target = ticker.strip().upper()
    index = _get_directory_index(edgar_client)
    for position in index.ticker_substrings.get(target.lower(), ()):
        entry = index.entries[position]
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

    if cik is not None and cik.strip():
        clean_cik = cik.strip()
        if not _CIK_PATTERN.fullmatch(clean_cik):
            raise AcquisitionDomainError("validation_error", 422)
        resolved_cik = clean_cik.zfill(10)
    else:
        resolved_cik = _resolve_cik_from_directory(edgar_client, clean_ticker)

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
    price_bars = _fetch_price_bars_fail_closed(
        price_source,
        ticker=clean_ticker,
        market_code=market_code,
        reference_date=ref_date,
        flags=parser_flags,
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

    # Adapters stamp placeholder ids (they do not know our canonical ids);
    # rewrite instrument/company/currency from the persisted instrument so
    # placeholders never reach price_bars.
    price_bars = [
        bar.model_copy(
            update={
                "instrument_id": persisted_instrument_id,
                "company_id": company.company_id,
                "currency": instrument.currency,
            }
        )
        for bar in price_bars
    ]

    repository.prune_empty_8k_statements(db, company.company_id)
    stmts_added, stmts_skipped = repository.insert_statements_if_absent(db, statements)

    bars_added, bars_skipped = repository.insert_price_bars_if_absent(
        db, price_bars, persisted_instrument_id
    )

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


def _fetch_price_bars_fail_closed(
    price_source: MarketDataSource,
    *,
    ticker: str,
    market_code: str,
    reference_date: date,
    flags: list[QualityFlag],
) -> list[PriceBar]:
    """Fetch price bars; a provider failure flags and yields [], never crashes.

    Statements still ingest when the price provider is down, unconfigured,
    rate-limited, or returns garbage (FR-24: one dead provider never kills
    the whole system). Only the provider name and error class are logged /
    flagged — provider error text can contain request URLs with API keys.
    """
    try:
        healthy = price_source.health_check()
    except Exception as exc:  # a broken adapter must not kill ingestion
        logger.warning(
            "price provider %s health check failed (%s)",
            price_source.provider_name,
            type(exc).__name__,
        )
        healthy = False
    if not healthy:
        flags.append(
            QualityFlag(
                code="PRICE_PROVIDER_UNAVAILABLE",
                severity="warning",
                field="price_bars",
                reason=f"Price adapter {price_source.provider_name} reported unhealthy.",
            )
        )
        return []
    try:
        return price_source.fetch_daily_prices(
            symbol=ticker,
            market_code=market_code,
            start_date=reference_date - timedelta(days=365 * 5),
            end_date=reference_date,
        )
    except Exception as exc:  # provider failure: statements still ingest
        logger.warning(
            "price provider %s fetch failed (%s)",
            price_source.provider_name,
            type(exc).__name__,
        )
        flags.append(
            QualityFlag(
                code="PRICE_PROVIDER_UNAVAILABLE",
                severity="warning",
                field="price_bars",
                reason=(
                    f"Price adapter {price_source.provider_name} could not be "
                    f"fetched ({type(exc).__name__})."
                ),
            )
        )
        return []
