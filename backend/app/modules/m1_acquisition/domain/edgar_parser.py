"""Pure parser converting SEC EDGAR directory, submissions, and XBRL facts to contracts."""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import Literal

from app.contracts.canonical import (
    Company,
    FinancialStatement,
    Instrument,
    ItemDuration,
    QualityFlag,
)
from app.modules.m1_acquisition.domain.data_quality import CORE_STATEMENT_INPUTS
from app.modules.m1_acquisition.domain.exchange_identity import normalize_exchange_to_mic
from app.modules.m1_acquisition.domain.sector_classification import classify_sector

SUPPORTED_FORMS: tuple[Literal["10-K", "10-K/A", "10-Q", "10-Q/A", "8-K"], ...] = (
    "10-K",
    "10-K/A",
    "10-Q",
    "10-Q/A",
    "8-K",
)

# Ordered XBRL concept tags mapped to canonical line-item names.
#
# D9(b) rule: a value is stored only as reported. Every tag below names the
# SAME reported line as its canonical item (an alternate US-GAAP name, or the
# ifrs-full name for the same line); no line is ever derived from other lines
# (gross profit is never revenue minus cost, a component sum is never stored
# as the total). Tags are in priority order: an aggregate line wins over a
# narrower name for the same line. The exact tag a value came from is kept in
# FinancialStatement.item_sources and disclosed in metric Evidence.
# Deliberately NOT mapped (narrower/broader than the canonical line, so using
# them would mislabel the figure): Depreciation (depreciation only, not
# depreciation + amortisation), DepreciationAndAmortization (nonproduction
# only), LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities
# (includes the current portion), CommonStockDividendsPerShareCashPaid
# (paid, not declared), TradeAndOtherCurrentReceivables (includes other
# receivables), NetCashProvidedByUsedInOperatingActivitiesContinuingOperations
# (continuing operations only). Those stay needs-team-decision items.
XBRL_CONCEPT_MAP: dict[str, tuple[str, ...]] = {
    "revenue": (
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "RevenuesNetOfInterestExpense",
        "SalesRevenueNet",
        "InterestAndDividendIncomeOperating",
        # ifrs-full names for the same reported revenue line.
        "Revenue",
        "RevenueFromContractsWithCustomers",
    ),
    "cost_of_goods_sold": (
        "CostOfGoodsAndServicesSold",
        "CostOfRevenue",
        # Goods-only name for the same cost-of-sales line; the aggregate
        # names above win when a filer reports both a total and this part.
        "CostOfGoodsSold",
        "CostOfSales",
    ),
    "gross_profit": ("GrossProfit",),
    "operating_income": ("OperatingIncomeLoss", "ProfitLossFromOperatingActivities"),
    # The reported operating-expenses total, as reported (D9(b)): never
    # derived as gross profit minus operating income. Narrower lines
    # (SellingGeneralAndAdministrativeExpense, ResearchAndDevelopment-
    # Expense) are components, not this total, and stay unmapped.
    "operating_expenses": ("OperatingExpenses",),
    "net_income": ("NetIncomeLoss", "ProfitLoss"),
    "income_tax_expense": ("IncomeTaxExpenseBenefit",),
    "pre_tax_income": (
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxes"
        "ExtraordinaryItemsNoncontrollingInterest",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxes"
        "MinorityInterestAndIncomeLossFromEquityMethodInvestments",
        "ProfitLossBeforeTax",
    ),
    "interest_expense": (
        "InterestExpense",
        "InterestExpenseDebt",
        "InterestExpenseNonoperating",
        "InterestExpenseOperating",
        "InterestExpenseLongTermDebt",
    ),
    "total_assets": ("Assets",),
    "current_assets": ("AssetsCurrent", "CurrentAssets"),
    "current_liabilities": ("LiabilitiesCurrent", "CurrentLiabilities"),
    "inventory": ("InventoryNet", "Inventories"),
    "trade_receivables": ("AccountsReceivableNetCurrent", "CurrentTradeReceivables"),
    "shareholders_equity": (
        "StockholdersEquity",
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
        "Equity",
    ),
    "long_term_debt": (
        "LongTermDebtNoncurrent",
        "LongTermDebt",
        "LongTermDebtAndCapitalLeaseObligations",
        "LongtermBorrowings",
    ),
    "short_term_debt": (
        "DebtCurrent",
        "ShortTermBorrowings",
        "LongTermDebtCurrent",
        "CommercialPaper",
        "ShorttermBorrowings",
    ),
    "retained_earnings": ("RetainedEarningsAccumulatedDeficit", "RetainedEarnings"),
    "operating_cash_flow": (
        "NetCashProvidedByUsedInOperatingActivities",
        "CashFlowsFromUsedInOperatingActivities",
    ),
    "capital_expenditure": (
        "PaymentsToAcquirePropertyPlantAndEquipment",
        "PaymentsToAcquireProductiveAssets",
        "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities",
    ),
    "depreciation_and_amortisation": (
        "DepreciationDepletionAndAmortization",
        "DepreciationAmortizationAndAccretionNet",
        "DepreciationAndAmortisationExpense",
    ),
    "cash_and_equivalents": ("CashAndCashEquivalentsAtCarryingValue", "CashAndCashEquivalents"),
    "shares_outstanding": (
        "CommonStockSharesOutstanding",
        "EntityCommonStockSharesOutstanding",
        "NumberOfSharesOutstanding",
    ),
    # Cash dividends paid in the period (the MET-023 fallback numerator).
    # The common-stock line wins over the all-shareholders total when both
    # are reported; which one was used is disclosed via item_sources.
    "dividends_paid": (
        "PaymentsOfDividendsCommonStock",
        "PaymentsOfDividends",
        "DividendsPaidToEquityHoldersOfParentClassifiedAsFinancingActivities",
    ),
    "dividends_per_share": ("CommonStockDividendsPerShareDeclared",),
}

# Balance-sheet lines are instant facts (an end date, no duration). Income
# lines are duration facts for the statement period. Cash-flow lines are
# duration facts too, but a 10-Q cash-flow statement is year-to-date, so for
# those the longest reported duration is the statement's own period.
_INSTANT_ITEMS = frozenset(
    {
        "total_assets",
        "current_assets",
        "current_liabilities",
        "inventory",
        "trade_receivables",
        "shareholders_equity",
        "long_term_debt",
        "short_term_debt",
        "retained_earnings",
        "cash_and_equivalents",
        "shares_outstanding",
    }
)
_CASH_FLOW_ITEMS = frozenset(
    {
        "operating_cash_flow",
        "capital_expenditure",
        "depreciation_and_amortisation",
        "dividends_paid",
    }
)
# Cash outflows the formulas subtract/divide as positive amounts. A negative
# fact is a presentation the canonical item does not carry; storing it would
# inflate free cash flow / invert dividend yield, so it fails closed.
_POSITIVE_OUTFLOW_ITEMS = frozenset({"capital_expenditure", "dividends_paid"})


@dataclass(frozen=True)
class DirectoryEntry:
    """One company entry parsed from SEC company_tickers.json."""

    cik10: str
    ticker: str
    name: str


def _as_dict(value: object) -> dict[str, object]:
    return value if isinstance(value, dict) else {}


def _as_list(value: object) -> list[object]:
    return value if isinstance(value, list) else []


def _parse_fiscal_month(raw_fye: object) -> tuple[int, bool]:
    """Parse SEC 'MMDD' fiscalYearEnd into month 1..12. Returns (month, had_valid_fye)."""
    if isinstance(raw_fye, str) and len(raw_fye) == 4 and raw_fye.isdigit():
        month = int(raw_fye[:2])
        if 1 <= month <= 12:
            return month, True
    return 12, False


def _parse_iso_date(raw: object) -> date | None:
    if isinstance(raw, str) and len(raw) >= 10:
        try:
            return date.fromisoformat(raw[:10])
        except ValueError:
            return None
    return None


def _parse_filed_at(raw: object) -> datetime | None:
    """Filing date as UTC midnight, or None when missing/invalid.

    No epoch or other fabricated substitute (AUD-027): a filing whose
    date the feed does not state is skipped and flagged by the caller.
    """
    parsed = _parse_iso_date(raw)
    if parsed is not None:
        return datetime(parsed.year, parsed.month, parsed.day, tzinfo=UTC)
    return None


def _parse_acceptance_at(raw: object) -> datetime | None:
    """SEC acceptanceDateTime (publication time) as UTC, or None if unstated."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    text = raw.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        # SEC acceptance timestamps are UTC; a naive value is read as UTC,
        # never local time.
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def parse_company_directory(payload: dict[str, object]) -> list[DirectoryEntry]:
    """Parse SEC company_tickers.json into normalized DirectoryEntry records."""
    entries: list[DirectoryEntry] = []
    for raw_item in payload.values():
        item = _as_dict(raw_item)
        ticker = str(item.get("ticker", "")).strip().upper()
        title = str(item.get("title", "")).strip()
        cik_raw = str(item.get("cik_str", "")).strip()
        if not ticker or not title or not cik_raw.isdigit():
            continue
        entries.append(DirectoryEntry(cik10=cik_raw.zfill(10), ticker=ticker, name=title))
    return entries


def _substrings(text: str) -> set[str]:
    """All non-empty substrings of `text` (tickers/names are short, so this is cheap)."""
    return {
        text[start:end] for start in range(len(text)) for end in range(start + 1, len(text) + 1)
    }


@dataclass(frozen=True)
class DirectorySearchIndex:
    """A parsed SEC directory indexed once for repeated searches.

    `entries` is sorted by ticker. `ticker_substrings` maps every substring
    of a lowercased ticker to the positions of the entries carrying it, and
    `name_word_substrings` maps every substring of a lowercased word of a
    company name to the positions carrying it, so a search is two dict
    lookups instead of a full scan + sort. Lowercased tickers/names are
    precomputed for the rare multi-word query, which still needs a substring
    scan (a multi-word query can span a space, so no single word contains
    it) but never re-sorts.
    """

    entries: tuple[DirectoryEntry, ...]
    tickers_lower: tuple[str, ...]
    names_lower: tuple[str, ...]
    ticker_substrings: dict[str, tuple[int, ...]]
    name_word_substrings: dict[str, tuple[int, ...]]


def build_directory_search_index(entries: list[DirectoryEntry]) -> DirectorySearchIndex:
    """Build the once-per-directory search index from parsed directory entries."""
    ordered = tuple(sorted(entries, key=lambda e: e.ticker))
    tickers_lower = tuple(entry.ticker.lower() for entry in ordered)
    names_lower = tuple(entry.name.lower() for entry in ordered)
    ticker_hits: dict[str, list[int]] = {}
    name_hits: dict[str, list[int]] = {}
    for position in range(len(ordered)):
        for substring in _substrings(tickers_lower[position]):
            ticker_hits.setdefault(substring, []).append(position)
        for word in set(names_lower[position].split()):
            for substring in _substrings(word):
                name_hits.setdefault(substring, []).append(position)
    return DirectorySearchIndex(
        entries=ordered,
        tickers_lower=tickers_lower,
        names_lower=names_lower,
        ticker_substrings={key: tuple(value) for key, value in ticker_hits.items()},
        name_word_substrings={key: tuple(value) for key, value in name_hits.items()},
    )


def search_directory_index(
    index: DirectorySearchIndex,
    query: str,
    *,
    market_code: str = "US",
    limit: int = 20,
) -> list[Company]:
    """Search an indexed directory by ticker substring or company name substring.

    Results match `search_directory_entries` exactly (same matches, same
    order: exact ticker match first, then ticker order) without re-scanning
    or re-sorting on every search.
    """
    q = query.strip().lower()
    if not q:
        return []
    if " " in q:
        matched = [
            position
            for position in range(len(index.entries))
            if q in index.tickers_lower[position] or q in index.names_lower[position]
        ]
    else:
        positions = set(index.ticker_substrings.get(q, ())) | set(
            index.name_word_substrings.get(q, ())
        )
        matched = sorted(positions)
    exact = [position for position in matched if index.tickers_lower[position] == q]
    rest = [position for position in matched if index.tickers_lower[position] != q]
    results: list[Company] = []
    for position in (exact + rest)[:limit]:
        entry = index.entries[position]
        results.append(
            Company(
                company_id=f"sec:{entry.cik10}",
                name=entry.name,
                sector="Unknown",
                market_code=market_code,
                fiscal_year_end_month=12,
                external_ids={"sec_cik": entry.cik10, "ticker": entry.ticker},
            )
        )
    return results


def search_directory_entries(
    entries: list[DirectoryEntry],
    query: str,
    *,
    market_code: str = "US",
    limit: int = 20,
) -> list[Company]:
    """Search directory entries by ticker prefix/substring or company name substring.

    Builds a one-off index for the call; callers that search repeatedly
    should build the index once with `build_directory_search_index` and use
    `search_directory_index` instead.
    """
    return search_directory_index(
        build_directory_search_index(entries),
        query,
        market_code=market_code,
        limit=limit,
    )


@dataclass(frozen=True)
class _FactCandidate:
    """One eligible XBRL fact for a canonical item, with its selection rank."""

    tag_priority: int
    taxonomy_priority: int
    duration_score: int
    duration_days: int | None
    fact_order: int
    value: Decimal
    source: str
    start_date: date | None = None

    @property
    def rank(self) -> tuple[int, int, int, int | None]:
        return (
            self.tag_priority,
            self.taxonomy_priority,
            self.duration_score,
            self.duration_days,
        )


def _expected_unit(canonical_name: str, currency: str) -> str:
    """The only unit a canonical item may carry (same unit, never converted)."""
    if canonical_name == "shares_outstanding":
        return "shares"
    if canonical_name == "dividends_per_share":
        return f"{currency}/shares"
    return currency


def _duration_score(
    canonical_name: str,
    form: str | None,
    start_date: date | None,
    end_date: date,
) -> tuple[int, int | None] | None:
    """Score a fact's period fit for the filing, or None when it cannot fit.

    Same period only: an annual statement takes an annual-duration flow, a
    quarterly income line takes a quarter-duration flow, and a balance-sheet
    line takes an instant fact. A fact with no start date cannot be checked
    (legacy/synthetic payloads), so it stays eligible but ranks behind a
    fact whose period is proven. Cash-flow lines in a 10-Q are year-to-date,
    so the longest duration is that statement's own period.
    """
    if canonical_name in _INSTANT_ITEMS:
        if start_date is None:
            return (0, None)
        if start_date == end_date:
            return (1, 0)
        return None
    if start_date is None:
        return (10_000, None)
    days = (end_date - start_date).days
    if days <= 0:
        return None
    if form in ("10-K", "10-K/A"):
        return (abs(days - 364), days) if 270 <= days <= 400 else None
    if form in ("10-Q", "10-Q/A"):
        if canonical_name in _CASH_FLOW_ITEMS:
            # Prefer a standalone quarter fact when the filer reports
            # one; otherwise keep the year-to-date cumulative fact and
            # record it as cumulative (AUD-007) so the engine can derive
            # the standalone quarter or fail closed — never relabel a
            # 6m/9m cumulative value as a 3m quarter.
            if 60 <= days <= 120:
                return (abs(days - 91), days)
            return (1000 + days, days) if 121 <= days <= 300 else None
        return (abs(days - 91), days) if 60 <= days <= 120 else None
    # 8-K or a form the submissions list does not name: the period cannot be
    # proven from the form, so accept the duration and prefer the shorter
    # income period / longer cash-flow period, as above.
    if canonical_name in _CASH_FLOW_ITEMS:
        return (abs(days - 91), days) if days <= 120 else (1000 + days, days)
    return (abs(days - 91), days)


def _item_duration(canonical_name: str, start_date: date | None, end_date: date) -> ItemDuration:
    """Classify the span one winning fact covers (AUD-007), explicitly.

    Balance-sheet lines are point-in-time. A flow with no stated start
    is unknown — never assumed to match the statement period. Flow
    spans: 270-400 days annual, 60-120 one quarter, 121-269
    year-to-date cumulative; anything else is unknown.
    """
    if canonical_name in _INSTANT_ITEMS:
        return ItemDuration(
            kind="point_in_time", period_start=end_date, period_end=end_date, duration_days=0
        )
    if start_date is None:
        return ItemDuration(kind="unknown", period_start=None, period_end=end_date)
    days = (end_date - start_date).days
    kind: Literal["annual", "quarterly", "cumulative", "unknown"]
    if 270 <= days <= 400:
        kind = "annual"
    elif 60 <= days <= 120:
        kind = "quarterly"
    elif 121 <= days <= 269:
        kind = "cumulative"
    else:
        kind = "unknown"
    return ItemDuration(kind=kind, period_start=start_date, period_end=end_date, duration_days=days)


def _extract_xbrl_facts_by_accession(
    facts_payload: dict[str, object],
    flags: list[QualityFlag],
    *,
    currency: str = "USD",
    form_by_accession: dict[str, str] | None = None,
) -> dict[
    tuple[str, date],
    tuple[dict[str, Decimal], dict[str, str], date | None, dict[str, ItemDuration]],
]:
    """Index XBRL facts by (accession, period_end) -> (items, sources, period_start).

    ``period_start`` is the earliest start date among the winning
    duration facts for the filing, or None when no winning fact stated
    one — explicit unknown, never derived from the filing date.

    A fact is used only when its unit is exactly the canonical item's unit
    (statement currency, shares, or currency-per-share) and its period fits
    the filing form (see ``_duration_score``). Among eligible facts the
    highest-priority tag wins; two different values tied at the top rank are
    a conflict and fail closed (the item is omitted and flagged), never a
    silent first-wins guess.
    """
    forms = form_by_accession or {}
    facts_root = _as_dict(facts_payload.get("facts"))
    taxonomies = (
        ("us-gaap", _as_dict(facts_root.get("us-gaap"))),
        ("ifrs-full", _as_dict(facts_root.get("ifrs-full"))),
    )
    candidates: dict[tuple[str, date, str], list[_FactCandidate]] = {}
    fact_order = 0
    for canonical_name, concept_tags in XBRL_CONCEPT_MAP.items():
        expected_unit = _expected_unit(canonical_name, currency)
        for taxonomy_priority, (taxonomy_name, taxonomy) in enumerate(taxonomies):
            for tag_priority, tag in enumerate(concept_tags):
                concept = _as_dict(taxonomy.get(tag))
                units = _as_dict(concept.get("units"))
                for raw_fact in _as_list(units.get(expected_unit)):
                    fact_order += 1
                    fact = _as_dict(raw_fact)
                    accn = str(fact.get("accn", "")).strip()
                    end_date = _parse_iso_date(fact.get("end"))
                    raw_val = fact.get("val")
                    if not accn or end_date is None or raw_val is None:
                        continue
                    try:
                        dec_val = Decimal(str(raw_val))
                    except InvalidOperation:
                        flags.append(
                            QualityFlag(
                                code="INVALID_NUMERIC_VALUE",
                                severity="warning",
                                field=canonical_name,
                                reason=f"Non-decimal value ignored for {tag} ({accn}).",
                            )
                        )
                        continue
                    fact_start = _parse_iso_date(fact.get("start"))
                    scored = _duration_score(
                        canonical_name,
                        forms.get(accn),
                        fact_start,
                        end_date,
                    )
                    if scored is None:
                        continue
                    if canonical_name in _POSITIVE_OUTFLOW_ITEMS and dec_val < 0:
                        flags.append(
                            QualityFlag(
                                code="NEGATIVE_CASH_OUTFLOW_FACT",
                                severity="warning",
                                field=canonical_name,
                                reason=(
                                    f"Negative {tag} value ignored for "
                                    f"{canonical_name} ({accn}): the canonical "
                                    "item is a positive cash outflow."
                                ),
                            )
                        )
                        continue
                    duration_score, duration_days = scored
                    candidates.setdefault((accn, end_date, canonical_name), []).append(
                        _FactCandidate(
                            tag_priority=tag_priority,
                            taxonomy_priority=taxonomy_priority,
                            duration_score=duration_score,
                            duration_days=duration_days,
                            fact_order=fact_order,
                            value=dec_val,
                            source=f"{taxonomy_name}:{tag}",
                            start_date=fact_start,
                        )
                    )

    by_filing: dict[
        tuple[str, date],
        tuple[dict[str, Decimal], dict[str, str], date | None, dict[str, ItemDuration]],
    ] = {}
    period_starts: dict[tuple[str, date], date] = {}
    for (accn, end_date, canonical_name), options in candidates.items():
        best_rank = min(option.rank for option in options)
        winners = [option for option in options if option.rank == best_rank]
        if len({winner.value for winner in winners}) > 1:
            flags.append(
                QualityFlag(
                    code="CONFLICTING_XBRL_FACT",
                    severity="warning",
                    field=canonical_name,
                    reason=(
                        f"Conflicting {winners[0].source} values for "
                        f"{canonical_name} ({accn}, {end_date.isoformat()}); "
                        "the item is omitted rather than guessed."
                    ),
                )
            )
            continue
        winner = min(winners, key=lambda option: option.fact_order)
        items, sources, _start, durations = by_filing.setdefault(
            (accn, end_date), ({}, {}, None, {})
        )
        items[canonical_name] = winner.value
        sources[canonical_name] = winner.source
        durations[canonical_name] = _item_duration(canonical_name, winner.start_date, end_date)
        if winner.start_date is not None and canonical_name not in _INSTANT_ITEMS:
            key = (accn, end_date)
            current = period_starts.get(key)
            if current is None or winner.start_date < current:
                period_starts[key] = winner.start_date
    return {
        key: (items, sources, period_starts.get(key), durations)
        for key, (items, sources, _start, durations) in by_filing.items()
    }


def submissions_exchange_mic(submissions_payload: dict[str, object], ticker: str) -> str | None:
    """Exchange MIC for `ticker` from SEC submissions directory data, or None.

    The submissions payload carries parallel ``tickers`` / ``exchanges``
    arrays (e.g. ``["AAPL"]`` / ``["Nasdaq"]``). The entry matching the
    requested ticker is normalized to a MIC; a missing ticker, a
    missing/short exchanges array, or an unrecognized venue name yields
    None — the caller fails closed for prices rather than assuming an
    exchange.
    """
    tickers = _as_list(submissions_payload.get("tickers"))
    exchanges = _as_list(submissions_payload.get("exchanges"))
    target = ticker.strip().upper()
    for index, raw_ticker in enumerate(tickers):
        if isinstance(raw_ticker, str) and raw_ticker.strip().upper() == target:
            if index < len(exchanges):
                return normalize_exchange_to_mic(exchanges[index])
            return None
    return None


def parse_submissions_and_facts(
    *,
    cik10: str,
    ticker: str,
    submissions_payload: dict[str, object],
    facts_payload: dict[str, object],
    market_code: str = "US",
    exchange_mic: str | None = None,
    currency: str = "USD",
) -> tuple[Company, Instrument | None, list[FinancialStatement], list[QualityFlag]]:
    """Parse SEC submissions + XBRL companyfacts into canonical contracts and flags.

    ``exchange_mic`` has no default: when the listing exchange is
    unknown the instrument is None (statements still parse) instead of
    stamping an assumed venue such as NASDAQ/XNAS.
    """
    flags: list[QualityFlag] = []
    normalized_cik = cik10.strip().zfill(10)
    company_id = f"sec:{normalized_cik}"

    name = str(submissions_payload.get("name", "")).strip() or ticker.upper()
    sic_desc = str(submissions_payload.get("sicDescription", "")).strip()
    sic_code = str(submissions_payload.get("sic", "")).strip()
    # AUD-006: store a canonical sector (code first, description as
    # fallback) so MET-025's Financials exclusion and exact-match peer
    # suggestion can trust it. Unmapped classifications are the
    # explicit Unknown sector; the raw SIC code/description stay in
    # external_ids for provenance.
    classification = classify_sector("sec_sic", code=sic_code, description=sic_desc)
    sector = classification.sector
    fye_month, valid_fye = _parse_fiscal_month(submissions_payload.get("fiscalYearEnd"))
    if not valid_fye:
        flags.append(
            QualityFlag(
                code="MISSING_FISCAL_YEAR_END",
                severity="warning",
                field="fiscal_year_end_month",
                reason="Filing metadata lacked valid fiscalYearEnd; defaulted to 12.",
            )
        )

    company = Company(
        company_id=company_id,
        name=name,
        sector=sector,
        market_code=market_code,
        fiscal_year_end_month=fye_month,
        external_ids={
            "sec_cik": normalized_cik,
            "ticker": ticker.upper(),
            "sic_code": sic_code,
            "sic_description": sic_desc or "Unclassified",
            "classification_system": "sec_sic",
            "sector_source": classification.source,
        },
    )
    instrument = (
        Instrument(
            instrument_id=f"{market_code.lower()}:{exchange_mic}:{ticker.upper()}",
            company_id=company_id,
            ticker=ticker.upper(),
            exchange_mic=exchange_mic,
            currency=currency,
        )
        if exchange_mic
        else None
    )

    recent = _as_dict(_as_dict(submissions_payload.get("filings")).get("recent"))
    forms = _as_list(recent.get("form"))
    filing_dates = _as_list(recent.get("filingDate"))
    report_dates = _as_list(recent.get("reportDate"))
    accessions = _as_list(recent.get("accessionNumber"))
    acceptance_dates = _as_list(recent.get("acceptanceDateTime"))
    # The form decides which fact duration is the statement's own period
    # (annual flow on a 10-K, quarter flow on a 10-Q income line).
    form_by_accession = {
        str(accessions[idx]).strip(): str(forms[idx]).strip()
        for idx in range(min(len(forms), len(accessions)))
        if str(accessions[idx]).strip()
    }
    facts_by_accn = _extract_xbrl_facts_by_accession(
        facts_payload,
        flags,
        currency=currency,
        form_by_accession=form_by_accession,
    )

    statements: list[FinancialStatement] = []
    # Dedupe by accession only: an original and its amendment for the
    # same period are both kept as versions of one lineage (AUD-027).
    seen_accessions: set[str] = set()
    total = min(len(forms), len(filing_dates), len(accessions))

    for idx in range(total):
        form_str = str(forms[idx]).strip()
        if form_str not in SUPPORTED_FORMS:
            continue
        filing_type: Literal["10-K", "10-K/A", "10-Q", "10-Q/A", "8-K"] = form_str
        accn = str(accessions[idx]).strip()
        if not accn or accn in seen_accessions:
            continue
        seen_accessions.add(accn)
        # Explicit dates only (AUD-027): period_end comes from reportDate
        # and filed_at from filingDate. A missing/invalid value skips the
        # filing with a flag — never a filingDate-as-period-end or
        # 1970-01-01 substitute.
        raw_report = report_dates[idx] if idx < len(report_dates) else None
        period_end = _parse_iso_date(raw_report)
        if period_end is None:
            flags.append(
                QualityFlag(
                    code="MISSING_PERIOD_END",
                    severity="warning",
                    field=f"filing:{accn}.reportDate",
                    reason=(
                        f"{filing_type} filing {accn} has no valid reportDate; "
                        "the statement is skipped rather than dated by guess."
                    ),
                )
            )
            continue
        filed_at = _parse_filed_at(filing_dates[idx])
        if filed_at is None:
            flags.append(
                QualityFlag(
                    code="MISSING_FILING_DATE",
                    severity="warning",
                    field=f"filing:{accn}.filingDate",
                    reason=(
                        f"{filing_type} filing {accn} has no valid filingDate; "
                        "the statement is skipped rather than dated by guess."
                    ),
                )
            )
            continue

        period_type: Literal["annual", "quarterly"] = (
            "annual" if filing_type in ("10-K", "10-K/A") else "quarterly"
        )
        items, item_sources, period_start, item_durations = facts_by_accn.get(
            (accn, period_end), ({}, {}, None, {})
        )
        if not items and filing_type == "8-K":
            # An 8-K with no XBRL facts carries no line item the metrics
            # engine can consume, so it is not stored as a statement at all.
            # Periodic filings with no facts are kept (and flagged below):
            # a missing periodic filing is itself a data-quality signal.
            continue
        if not items and filing_type in ("10-K", "10-K/A", "10-Q", "10-Q/A"):
            # No fallback across periods: facts filed under this accession for a
            # different period_end must never fill this statement. Flag it
            # missing instead (MISSING_STATEMENT_INPUT).
            for field_name in CORE_STATEMENT_INPUTS:
                flags.append(
                    QualityFlag(
                        code="MISSING_STATEMENT_INPUT",
                        severity="warning",
                        field=field_name,
                        reason=(
                            f"Missing '{field_name}' on {filing_type} "
                            f"({period_end.isoformat()}): no XBRL facts for this period."
                        ),
                    ),
                )

        statements.append(
            FinancialStatement(
                statement_id=f"{company_id}:{filing_type}:{period_end.isoformat()}",
                company_id=company_id,
                filing_type=filing_type,
                period_end=period_end,
                period_type=period_type,
                currency=currency,
                provider="SEC_EDGAR",
                filing_reference=accn,
                filed_at=filed_at,
                items=items,
                item_sources=item_sources,
                item_durations=item_durations,
                period_start=period_start,
                acceptance_at=(
                    _parse_acceptance_at(acceptance_dates[idx])
                    if idx < len(acceptance_dates)
                    else None
                ),
            )
        )

    return company, instrument, statements, flags
