"""Pure parser converting SEC EDGAR directory, submissions, and XBRL facts to contracts."""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import Literal

from app.contracts.canonical import Company, FinancialStatement, Instrument, QualityFlag
from app.modules.m1_acquisition.domain.data_quality import CORE_STATEMENT_INPUTS

SUPPORTED_FORMS: tuple[Literal["10-K", "10-Q", "8-K"], ...] = ("10-K", "10-Q", "8-K")

# Ordered US-GAAP / IFRS XBRL concept tags mapped to canonical line-item names.
XBRL_CONCEPT_MAP: dict[str, tuple[str, ...]] = {
    "revenue": (
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
        "InterestAndDividendIncomeOperating",
    ),
    "cost_of_goods_sold": ("CostOfGoodsAndServicesSold", "CostOfRevenue"),
    "gross_profit": ("GrossProfit",),
    "operating_income": ("OperatingIncomeLoss",),
    "net_income": ("NetIncomeLoss", "ProfitLoss"),
    "interest_expense": ("InterestExpense", "InterestExpenseDebt"),
    "total_assets": ("Assets",),
    "current_assets": ("AssetsCurrent",),
    "current_liabilities": ("LiabilitiesCurrent",),
    "inventory": ("InventoryNet",),
    "trade_receivables": ("AccountsReceivableNetCurrent",),
    "shareholders_equity": (
        "StockholdersEquity",
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    ),
    "long_term_debt": ("LongTermDebtNoncurrent", "LongTermDebt"),
    "retained_earnings": ("RetainedEarningsAccumulatedDeficit",),
    "operating_cash_flow": ("NetCashProvidedByUsedInOperatingActivities",),
    "capex": ("PaymentsToAcquirePropertyPlantAndEquipment",),
    "depreciation_amortization": ("DepreciationDepletionAndAmortization",),
    "cash_and_equivalents": ("CashAndCashEquivalentsAtCarryingValue",),
    "shares_outstanding": ("CommonStockSharesOutstanding", "EntityCommonStockSharesOutstanding"),
    "dividends_per_share": ("CommonStockDividendsPerShareDeclared",),
}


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


def _parse_filed_at(raw: object) -> datetime:
    parsed = _parse_iso_date(raw)
    if parsed is not None:
        return datetime(parsed.year, parsed.month, parsed.day, tzinfo=UTC)
    return datetime(1970, 1, 1, tzinfo=UTC)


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


def search_directory_entries(
    entries: list[DirectoryEntry],
    query: str,
    *,
    market_code: str = "US",
    limit: int = 20,
) -> list[Company]:
    """Search directory entries by ticker prefix/substring or company name substring."""
    q = query.strip().lower()
    if not q:
        return []
    matched = [entry for entry in entries if q in entry.ticker.lower() or q in entry.name.lower()]
    matched.sort(key=lambda e: (0 if e.ticker.lower() == q else 1, e.ticker))
    results: list[Company] = []
    for entry in matched[:limit]:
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


def _extract_xbrl_facts_by_accession(
    facts_payload: dict[str, object],
    flags: list[QualityFlag],
) -> dict[tuple[str, date], dict[str, Decimal]]:
    """Index XBRL facts by (accession_number, period_end) -> canonical Decimal items."""
    by_filing: dict[tuple[str, date], dict[str, Decimal]] = {}
    facts_root = _as_dict(facts_payload.get("facts"))
    taxonomies = [_as_dict(facts_root.get("us-gaap")), _as_dict(facts_root.get("ifrs-full"))]

    for canonical_name, concept_tags in XBRL_CONCEPT_MAP.items():
        for taxonomy in taxonomies:
            for tag in concept_tags:
                concept = _as_dict(taxonomy.get(tag))
                units = _as_dict(concept.get("units"))
                for unit_key, unit_items in units.items():
                    if unit_key not in ("USD", "shares", "USD/shares", "pure"):
                        continue
                    for raw_fact in _as_list(unit_items):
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
                        bucket = by_filing.setdefault((accn, end_date), {})
                        bucket.setdefault(canonical_name, dec_val)
    return by_filing


def parse_submissions_and_facts(
    *,
    cik10: str,
    ticker: str,
    submissions_payload: dict[str, object],
    facts_payload: dict[str, object],
    market_code: str = "US",
    exchange_mic: str = "XNAS",
    currency: str = "USD",
) -> tuple[Company, Instrument, list[FinancialStatement], list[QualityFlag]]:
    """Parse SEC submissions + XBRL companyfacts into canonical contracts and flags."""
    flags: list[QualityFlag] = []
    normalized_cik = cik10.strip().zfill(10)
    company_id = f"sec:{normalized_cik}"

    name = str(submissions_payload.get("name", "")).strip() or ticker.upper()
    sic_desc = str(submissions_payload.get("sicDescription", "")).strip() or "Unclassified"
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
        sector=sic_desc,
        market_code=market_code,
        fiscal_year_end_month=fye_month,
        external_ids={"sec_cik": normalized_cik, "ticker": ticker.upper()},
    )
    instrument = Instrument(
        instrument_id=f"{market_code.lower()}:{exchange_mic}:{ticker.upper()}",
        company_id=company_id,
        ticker=ticker.upper(),
        exchange_mic=exchange_mic,
        currency=currency,
    )

    facts_by_accn = _extract_xbrl_facts_by_accession(facts_payload, flags)

    recent = _as_dict(_as_dict(submissions_payload.get("filings")).get("recent"))
    forms = _as_list(recent.get("form"))
    filing_dates = _as_list(recent.get("filingDate"))
    report_dates = _as_list(recent.get("reportDate"))
    accessions = _as_list(recent.get("accessionNumber"))

    statements: list[FinancialStatement] = []
    seen_keys: set[tuple[str, date]] = set()
    total = min(len(forms), len(filing_dates), len(accessions))

    for idx in range(total):
        form_str = str(forms[idx]).strip()
        if form_str not in SUPPORTED_FORMS:
            continue
        filing_type: Literal["10-K", "10-Q", "8-K"] = (
            "10-K" if form_str == "10-K" else ("10-Q" if form_str == "10-Q" else "8-K")
        )
        accn = str(accessions[idx]).strip()
        raw_report = report_dates[idx] if idx < len(report_dates) else None
        period_end = _parse_iso_date(raw_report) or _parse_iso_date(filing_dates[idx])
        if period_end is None or not accn:
            continue
        dedup_key = (filing_type, period_end)
        if dedup_key in seen_keys:
            continue
        seen_keys.add(dedup_key)

        period_type: Literal["annual", "quarterly"] = (
            "annual" if filing_type == "10-K" else "quarterly"
        )
        items = facts_by_accn.get((accn, period_end), {})
        if not items and filing_type in ("10-K", "10-Q"):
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
                    )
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
                filed_at=_parse_filed_at(filing_dates[idx]),
                items=items,
            )
        )

    return company, instrument, statements, flags
