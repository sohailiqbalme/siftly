"""M1 acquisition orchestration: company search, SEC EDGAR + price ingestion, quality report."""

import logging
import re
import time
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Literal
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
from app.contracts.filing_events import FilingEventCheck
from app.core.config import load_domain_config
from app.modules.m1_acquisition import filing_event_repository, repository
from app.modules.m1_acquisition.domain.data_quality import evaluate_ingestion_quality
from app.modules.m1_acquisition.domain.edgar_parser import (
    DirectoryEntry,
    DirectorySearchIndex,
    build_directory_search_index,
    parse_company_directory,
    parse_submissions_and_facts,
    search_directory_index,
    submissions_exchange_mic,
)
from app.modules.m1_acquisition.domain.edgar_port import EdgarClient
from app.modules.m1_acquisition.domain.errors import AcquisitionDomainError
from app.modules.m1_acquisition.domain.exchange_identity import (
    exchange_name_for_mic,
    normalize_exchange_to_mic,
)
from app.modules.m1_acquisition.domain.filing_events import (
    detect_filing_events,
    load_filing_event_config,
)
from app.modules.m1_acquisition.domain.price_policy import PricePolicy, load_price_policy

logger = logging.getLogger(__name__)

_CIK_PATTERN = re.compile(r"^\d{1,10}$")

# Parsed SEC company directory, cached in-process for 24h per client instance so
# every search does not re-download and re-parse company_tickers.json (M16).
# Keyed weakly by the client itself: when a client is garbage-collected its
# cached directory (and search index) is evicted with it instead of leaking
# forever under a recycled id() key.
_DIRECTORY_TTL_SECONDS = 24 * 60 * 60
_directory_cache: WeakKeyDictionary[
    object, tuple[float, list[DirectoryEntry], DirectorySearchIndex]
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
    """Structured result of one idempotent company ingestion run.

    ``instrument`` is None when the listing exchange MIC could not be
    resolved (statements still ingest; no price bars are stored).
    """

    company: Company
    instrument: Instrument | None
    statements_ingested: int
    statements_skipped_duplicate: int
    price_bars_ingested: int
    price_bars_skipped_duplicate: int
    data_quality: DataQualityReport
    filing_event_check: FilingEventCheck | None = None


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
    edgar_client: EdgarClient,
) -> tuple[list[DirectoryEntry], DirectorySearchIndex]:
    """Return parsed SEC directory entries plus their search index, cached 24h per client.

    A directory payload that parses to zero entries is a provider
    failure, never an empty directory: the real directory lists
    thousands of companies, so zero usable entries means the payload
    was malformed or truncated. Raising here stops a malformed 200
    from reading as "no such company" in search and as ``not_found``
    in CIK resolution (FR-24: fail closed, never a false empty).
    """
    now = time.monotonic()
    cached = _directory_cache.get(edgar_client)
    if cached is not None and cached[0] > now:
        return cached[1], cached[2]
    entries = parse_company_directory(edgar_client.fetch_company_directory())
    if not entries:
        raise AcquisitionDomainError("acquisition_failed", 502)
    index = build_directory_search_index(entries)
    _directory_cache[edgar_client] = (now + _DIRECTORY_TTL_SECONDS, entries, index)
    return entries, index


def _get_directory_index(edgar_client: EdgarClient) -> DirectorySearchIndex:
    """Return the SEC directory search index, built once with the cached directory."""
    return _load_directory(edgar_client)[1]


# Bilingual degraded-search notices (EN + UR parity, FR-24). Each one
# says what is missing and gives retry guidance; none of them lets a
# partial result read as the full list.
_SEARCH_NOTICE_PROVIDER_DOWN = (
    "The company directory is temporarily unavailable, so only companies "
    "already saved here are shown. Please try again in a few minutes for "
    "the full list.",
    "کمپنی ڈائریکٹری عارضی طور پر دستیاب نہیں ہے، اس لیے صرف پہلے سے محفوظ "
    "کمپنیاں دکھائی جا رہی ہیں۔ مکمل فہرست کے لیے براہ کرم چند منٹ بعد "
    "دوبارہ کوشش کریں۔",
)
_SEARCH_NOTICE_STALE_DIRECTORY = (
    "The company directory could not be refreshed, so results may be out "
    "of date. Please try again in a few minutes.",
    "کمپنی ڈائریکٹری تازہ نہیں ہو سکی، اس لیے نتائج پرانے ہو سکتے ہیں۔ "
    "براہ کرم چند منٹ بعد دوبارہ کوشش کریں۔",
)
_SEARCH_NOTICE_PROVIDER_DOWN_NO_LOCAL_MATCH = (
    "No company already saved here matches, and the company directory is "
    "temporarily unavailable, so this does not mean the company does not "
    "exist. Please try again in a few minutes for the full list.",
    "یہاں پہلے سے محفوظ کوئی کمپنی اس تلاش سے نہیں ملتی، اور کمپنی ڈائریکٹری "
    "عارضی طور پر دستیاب نہیں ہے، اس لیے اس کا مطلب یہ نہیں کہ کمپنی موجود "
    "نہیں ہے۔ مکمل فہرست کے لیے براہ کرم چند منٹ بعد دوبارہ کوشش کریں۔",
)
_SEARCH_NOTICE_LOCAL_UNAVAILABLE = (
    "Saved companies could not be checked, so results may be incomplete. "
    "Please try again in a few minutes.",
    "محفوظ کمپنیاں جانچی نہیں جا سکیں، اس لیے نتائج نامکمل ہو سکتے ہیں۔ "
    "براہ کرم چند منٹ بعد دوبارہ کوشش کریں۔",
)


@dataclass(frozen=True)
class CompanySearchOutcome:
    """One company search: results plus an honest completeness signal.

    ``degraded`` is True when a source (the EDGAR directory or the
    local store) could not be checked, or only a stale cached
    directory could be searched; ``notice_en``/``notice_ur`` then say
    what is missing and when to retry. ``state`` distinguishes a true
    no-match from a degraded no-match. Only when nothing at all could
    be searched does search raise ``provider_unavailable`` (503)
    instead of returning a false empty list.
    """

    companies: list[Company]
    degraded: bool = False
    notice_en: str | None = None
    notice_ur: str | None = None
    # Explicit honest state (QA-S3-06): "complete" (searched, matches),
    # "no_match" (searched everywhere, no match), "degraded" (partial
    # search, matches shown), "degraded_no_match" (partial search, no
    # match in the part searched — never read as "no such company").
    # When nothing at all could be searched, search raises 503 instead.
    state: Literal["complete", "no_match", "degraded", "degraded_no_match"] = "complete"


def _search_directory_index(
    edgar_client: EdgarClient,
) -> tuple[DirectorySearchIndex, bool]:
    """Directory index for search, plus whether it is a stale fallback.

    A failed refresh (timeout, provider 5xx, malformed payload) falls
    back to the expired cached directory when one exists, marked
    stale so the caller can say results may be out of date. With no
    cache at all the failure propagates for the caller to degrade or
    fail closed on.
    """
    cached = _directory_cache.get(edgar_client)
    try:
        return _get_directory_index(edgar_client), False
    except Exception:
        if cached is not None:
            logger.warning("company directory refresh failed; serving stale cached directory")
            return cached[2], True
        raise


def search_companies_detailed(
    query: str,
    *,
    db: Session | None = None,
    edgar_client: EdgarClient | None = None,
) -> CompanySearchOutcome:
    """Search companies by ticker or name, degrading honestly (FR-1, FR-24).

    Local stored companies and the EDGAR directory are searched
    independently: one source failing never discards the other's
    results (fault isolation). When the directory provider fails
    (timeout, 5xx, malformed payload) the search falls back to a
    stale cached directory, then to local results alone, each marked
    degraded with a bilingual notice and retry guidance. The
    ``state`` field distinguishes complete / no_match / degraded /
    degraded_no_match; only when no source could be searched at all
    does it raise ``provider_unavailable`` (503, standard bilingual
    error shape) — a degraded empty list never reads as "no such
    company".
    """
    clean = query.strip()
    if not clean:
        return CompanySearchOutcome(companies=[], state="no_match")

    seen_ids: set[str] = set()
    results: list[Company] = []
    notice: tuple[str, str] | None = None
    source_failed = False
    directory_searched = False
    local_searched = False

    if db is not None:
        try:
            stored = repository.search_stored_companies(db, clean)
            local_searched = True
        except Exception as exc:  # local store down: directory may still answer
            logger.warning("stored-company search failed (%s)", type(exc).__name__)
            stored = []
            source_failed = True
            notice = _SEARCH_NOTICE_LOCAL_UNAVAILABLE
        for comp in stored:
            if comp.company_id not in seen_ids:
                seen_ids.add(comp.company_id)
                results.append(comp)

    if edgar_client is not None:
        try:
            index, stale = _search_directory_index(edgar_client)
        except Exception as exc:
            # Timeout / 5xx / malformed directory, no cache to fall
            # back on. Log only the error class/code: provider error
            # text can carry request URLs. Local results (if any) are
            # still returned below, marked degraded.
            code = exc.code if isinstance(exc, AcquisitionDomainError) else type(exc).__name__
            logger.warning("company directory search failed (%s)", code)
            source_failed = True
            notice = _SEARCH_NOTICE_PROVIDER_DOWN
        else:
            directory_searched = True
            if stale:
                source_failed = True
                notice = _SEARCH_NOTICE_STALE_DIRECTORY
            for comp in search_directory_index(index, clean):
                if comp.company_id not in seen_ids:
                    seen_ids.add(comp.company_id)
                    results.append(comp)

    if source_failed and not results and not directory_searched and not local_searched:
        # Nothing could be searched at all: an empty list here would
        # falsely read as "no such company", so fail closed (503).
        raise AcquisitionDomainError("provider_unavailable", 503)
    if notice is not None:
        if not results and local_searched and not directory_searched:
            # QA-S3-06: saved companies were searched and none matched,
            # but the directory is down. That is a degraded no-match,
            # distinct from a true no-match and from provider-down 503.
            notice = _SEARCH_NOTICE_PROVIDER_DOWN_NO_LOCAL_MATCH
        return CompanySearchOutcome(
            companies=results,
            degraded=True,
            notice_en=notice[0],
            notice_ur=notice[1],
            state="degraded" if results else "degraded_no_match",
        )
    return CompanySearchOutcome(companies=results, state="complete" if results else "no_match")


def search_companies(
    query: str,
    *,
    db: Session | None = None,
    edgar_client: EdgarClient | None = None,
) -> list[Company]:
    """Search companies by ticker or name across local DB and/or EDGAR directory (FR-1).

    List-only view of `search_companies_detailed`: provider failure
    still degrades to local/cached results (or a degraded empty list
    when saved companies were searched and none matched), and raises
    ``provider_unavailable`` (503) only when nothing could be
    searched at all — never a false empty list.
    """
    return search_companies_detailed(query, db=db, edgar_client=edgar_client).companies


def _resolve_cik_from_directory(edgar_client: EdgarClient, ticker: str) -> str:
    target = ticker.strip().upper()
    index = _get_directory_index(edgar_client)
    for position in index.ticker_substrings.get(target.lower(), ()):
        entry = index.entries[position]
        if entry.ticker == target:
            return entry.cik10
    raise AcquisitionDomainError("not_found", 404)


# First-version US market defaults, applied only when market_code is US.
# A non-US ingest must state its market name/currency/exchange explicitly;
# USD is never silently assumed for another market. The exchange MIC is
# NOT defaulted for any market (not even US -> XNAS/NASDAQ): it must be
# stated explicitly, resolved from filing-directory data, or resolved
# from a previously stored instrument — otherwise price ingest fails
# closed and no bars are stored (statements still ingest).
_US_MARKET_DEFAULTS = {
    "market_name": "United States",
    "currency": "USD",
}


def _resolve_listing_identity(
    *,
    market_code: str,
    market_name: str | None,
    currency: str | None,
    exchange_mic: str | None,
    exchange_name: str | None,
) -> tuple[str, str, str, str | None, str | None]:
    """Resolve (market, market_name, currency, exchange_mic, exchange_name).

    Market name/currency defaults fill blanks for the US market only;
    any other market with a missing identity field is a validation
    error, never a USD default. The exchange MIC is never defaulted:
    an explicit MIC wins, an explicit exchange name is normalized to
    its MIC, and otherwise both stay None for directory/stored
    resolution in `ingest_company` (all markets alike).
    """
    market = market_code.strip().upper()
    if not market:
        raise AcquisitionDomainError("validation_error", 422)
    values: dict[str, str | None] = {
        "market_name": market_name,
        "currency": currency.strip().upper() if currency else None,
    }
    for key, default in _US_MARKET_DEFAULTS.items():
        if not values[key]:
            if market != "US":
                raise AcquisitionDomainError("validation_error", 422)
            values[key] = default
    clean_currency = str(values["currency"])
    if len(clean_currency) != 3 or not clean_currency.isalpha():
        raise AcquisitionDomainError("validation_error", 422)
    clean_mic = exchange_mic.strip().upper() if exchange_mic and exchange_mic.strip() else None
    clean_name = exchange_name.strip() if exchange_name and exchange_name.strip() else None
    if clean_mic is None and clean_name is not None:
        clean_mic = normalize_exchange_to_mic(clean_name)
    if market != "US" and clean_mic is None:
        # A non-US ingest must state its exchange explicitly; there is
        # no directory to resolve it from yet.
        raise AcquisitionDomainError("validation_error", 422)
    if clean_mic is not None and clean_name is None:
        clean_name = exchange_name_for_mic(clean_mic)
    return (
        market,
        str(values["market_name"]),
        clean_currency,
        clean_mic,
        clean_name,
    )


def ingest_company(
    db: Session,
    *,
    ticker: str,
    edgar_client: EdgarClient,
    price_source: MarketDataSource,
    cik: str | None = None,
    market_code: str = "US",
    market_name: str | None = None,
    currency: str | None = None,
    exchange_mic: str | None = None,
    exchange_name: str | None = None,
    reference_date: date | None = None,
    now: datetime | None = None,
    price_policy: PricePolicy | None = None,
) -> IngestionOutcome:
    """Ingest filings + price bars idempotently and return a DataQualityReport (FR-2, FR-3).

    Price bars are completed-session only (market calendar + provider
    delay from config), fetched incrementally (latest stored bar minus a
    correction overlap; full history only on first ingest), and identity-
    verified against the persisted instrument before storage.

    The listing exchange MIC is never assumed (no US -> XNAS default):
    an explicit request MIC/name wins, then the SEC submissions
    directory entry for the ticker, then a previously stored
    instrument. When none resolves, statements still ingest, no
    instrument or price bars are stored, and an
    EXCHANGE_MIC_UNRESOLVED quality flag (English + Urdu) says why.
    """
    clean_ticker = ticker.strip().upper()
    if not clean_ticker:
        raise AcquisitionDomainError("validation_error", 422)
    market_code, market_name, currency, exchange_mic, exchange_name = _resolve_listing_identity(
        market_code=market_code,
        market_name=market_name,
        currency=currency,
        exchange_mic=exchange_mic,
        exchange_name=exchange_name,
    )
    policy = price_policy if price_policy is not None else load_price_policy()
    ingest_now = now if now is not None else datetime.now(UTC)

    if cik is not None and cik.strip():
        clean_cik = cik.strip()
        if not _CIK_PATTERN.fullmatch(clean_cik):
            raise AcquisitionDomainError("validation_error", 422)
        resolved_cik = clean_cik.zfill(10)
    else:
        resolved_cik = _resolve_cik_from_directory(edgar_client, clean_ticker)

    submissions = edgar_client.fetch_submissions(resolved_cik)
    facts = edgar_client.fetch_company_facts(resolved_cik)

    # OBS-001 filing-event evidence from the same submissions feed (no
    # extra SEC request; the shared client keeps the 10 req/s cap and
    # declared User-Agent). Fault-isolated: a config/feed problem flags
    # and yields no check — statements still ingest, and nothing reads
    # as "none found" without a stored checked range.
    filing_event_check: FilingEventCheck | None = None
    filing_event_flags: list[QualityFlag] = []
    try:
        filing_event_check = detect_filing_events(
            submissions,
            company_id=f"sec:{resolved_cik}",
            cik=resolved_cik,
            config=load_filing_event_config(),
            checked_at=ingest_now,
        )
    except Exception as exc:  # observation must never kill ingestion
        logger.warning("filing-event check failed (%s)", type(exc).__name__)
        filing_event_flags.append(
            QualityFlag(
                code="FILING_EVENT_CHECK_UNAVAILABLE",
                severity="warning",
                field="filing_events",
                reason=(
                    "Filing-event evidence could not be checked from the "
                    f"submissions feed ({type(exc).__name__}); statements "
                    "were still ingested."
                ),
            )
        )

    if exchange_mic is None:
        exchange_mic = submissions_exchange_mic(submissions, clean_ticker)
    if exchange_mic is None:
        stored = repository.get_stored_instrument(
            db, company_id=f"sec:{resolved_cik}", ticker=clean_ticker
        )
        if stored is not None:
            exchange_mic = stored.exchange_mic
    if exchange_mic is not None and exchange_name is None:
        exchange_name = exchange_name_for_mic(exchange_mic)

    company, instrument, statements, parser_flags = parse_submissions_and_facts(
        cik10=resolved_cik,
        ticker=clean_ticker,
        submissions_payload=submissions,
        facts_payload=facts,
        market_code=market_code,
        exchange_mic=exchange_mic,
        currency=currency,
    )

    ref_date = reference_date if reference_date is not None else ingest_now.date()
    latest_completed = policy.latest_completed_session(market_code, ingest_now)
    if reference_date is not None:
        # A pinned reference date (tests/backfill) also caps the session.
        latest_completed = min(latest_completed, reference_date)
    if exchange_mic is None:
        # Fail closed for prices only: statements still ingest below,
        # but no instrument is invented and no bars are fetched/stored.
        parser_flags.append(
            QualityFlag(
                code="EXCHANGE_MIC_UNRESOLVED",
                severity="warning",
                field="exchange_mic",
                reason=(
                    "Price bars were not fetched or stored because the listing "
                    "exchange (MIC) was not stated and could not be resolved "
                    "from filing-directory data or a stored instrument; "
                    "statements were still ingested. / "
                    "قیمت کا ڈیٹا محفوظ نہیں کیا گیا کیونکہ ایکسچینج کی شناخت "
                    "(MIC) دستیاب نہیں تھی؛ مالیاتی بیانات پھر بھی محفوظ کر لیے گئے۔"
                ),
            )
        )
        price_bars: list[PriceBar] = []
    else:
        price_bars = _fetch_price_bars_fail_closed(
            db,
            price_source,
            ticker=clean_ticker,
            market_code=market_code,
            currency=currency,
            exchange_mic=exchange_mic,
            latest_completed=latest_completed,
            policy=policy,
            flags=parser_flags,
        )

    if exchange_mic is not None and exchange_name is not None:
        repository.ensure_market_and_exchange(
            db,
            market_code=market_code,
            market_name=market_name,
            currency=currency,
            exchange_mic=exchange_mic,
            exchange_name=exchange_name,
        )
    else:
        repository.ensure_market(
            db,
            market_code=market_code,
            market_name=market_name,
            currency=currency,
        )
    repository.upsert_company(db, company)
    persisted_instrument_id = (
        repository.upsert_instrument(db, instrument) if instrument is not None else None
    )

    # Adapters stamp placeholder ids (they do not know our canonical ids);
    # rewrite only instrument/company ids so placeholders never reach
    # price_bars. Currency/exchange/market are the adapter-verified values
    # and are never relabelled to the instrument's identity.
    if persisted_instrument_id is not None:
        price_bars = [
            bar.model_copy(
                update={
                    "instrument_id": persisted_instrument_id,
                    "company_id": company.company_id,
                }
            )
            for bar in price_bars
        ]

    parser_flags.extend(filing_event_flags)
    if filing_event_check is not None:
        try:
            with db.begin_nested():
                stored_check = filing_event_repository.store_filing_event_check(
                    db, filing_event_check
                )
            if stored_check is None:
                parser_flags.append(
                    QualityFlag(
                        code="FILING_EVENT_CHECK_UNAVAILABLE",
                        severity="warning",
                        field="filing_events",
                        reason=(
                            "Filing-event evidence was checked but not stored: "
                            "migration 0008_filing_event_evidence has not been "
                            "applied to this database yet."
                        ),
                    )
                )
            else:
                filing_event_check = stored_check
        except Exception as exc:  # savepoint rolled back; ingestion continues
            logger.warning("filing-event store failed (%s)", type(exc).__name__)
            parser_flags.append(
                QualityFlag(
                    code="FILING_EVENT_CHECK_UNAVAILABLE",
                    severity="warning",
                    field="filing_events",
                    reason=(
                        "Filing-event evidence could not be stored "
                        f"({type(exc).__name__}); statements were still ingested."
                    ),
                )
            )

    repository.prune_empty_8k_statements(db, company.company_id)
    stmts_added, stmts_skipped = repository.insert_statements_if_absent(db, statements)

    bars_added, bars_skipped = (
        repository.upsert_price_bars(db, price_bars, persisted_instrument_id)
        if persisted_instrument_id is not None
        else (0, 0)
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
        filing_event_check=filing_event_check,
    )


def _fetch_price_bars_fail_closed(
    db: Session,
    price_source: MarketDataSource,
    *,
    ticker: str,
    market_code: str,
    currency: str,
    exchange_mic: str,
    latest_completed: date,
    policy: PricePolicy,
    flags: list[QualityFlag],
) -> list[PriceBar]:
    """Fetch completed-session price bars; failure flags and yields [].

    Statements still ingest when the price provider is down, unconfigured,
    rate-limited, returns garbage, or returns bars for a different listing
    identity (FR-24). The fetch is incremental: from the latest stored bar
    for this instrument+provider minus the correction-overlap window, or
    the full configured history on first ingest — never a 5-year refetch
    on every ingest. Only the provider name and error class are logged /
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
    history_start = latest_completed - timedelta(days=365 * policy.history_years)
    try:
        latest_stored = repository.get_latest_stored_trade_date(
            db, ticker=ticker, exchange_mic=exchange_mic, provider=price_source.provider_name
        )
    except Exception as exc:  # a lookup failure must not kill ingestion
        logger.warning("latest stored price lookup failed (%s)", type(exc).__name__)
        latest_stored = None
    if latest_stored is not None:
        start_date = max(
            history_start,
            latest_stored - timedelta(days=policy.correction_overlap_days),
        )
    else:
        start_date = history_start
    try:
        bars = price_source.fetch_daily_prices(
            symbol=ticker,
            market_code=market_code,
            start_date=start_date,
            end_date=latest_completed,
            expected_currency=currency,
            expected_exchange_mic=exchange_mic,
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
    # Defence in depth: never store an incomplete/future session bar, a
    # zero-priced bar, or a bar whose identity does not match the listing.
    completed = [bar for bar in bars if bar.trade_date <= latest_completed]
    if len(completed) != len(bars):
        flags.append(
            QualityFlag(
                code="PRICE_INCOMPLETE_SESSION_EXCLUDED",
                severity="warning",
                field="price_bars",
                reason="Incomplete current-session price bars were excluded.",
            )
        )
    for bar in completed:
        identity_ok = (
            bar.currency == currency
            and bar.provider == price_source.provider_name
            and (bar.symbol is None or bar.symbol == ticker)
            and (bar.exchange_mic is None or bar.exchange_mic == exchange_mic)
            and (bar.market_code is None or bar.market_code == market_code)
            and min(bar.open, bar.high, bar.low, bar.close) > 0
        )
        if not identity_ok:
            flags.append(
                QualityFlag(
                    code="PRICE_IDENTITY_MISMATCH",
                    severity="warning",
                    field="price_bars",
                    reason=(
                        "Price adapter returned bars that do not match the "
                        "requested listing identity; bars were not stored."
                    ),
                )
            )
            return []
    return completed
