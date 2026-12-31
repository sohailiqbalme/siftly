"""Tier 2 validation rules (VAL-005..VAL-010): bounds, completeness, dates, staleness."""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from pydantic import ValidationError

from app.contracts.canonical import FinancialStatement, PriceBar, QualityFlag
from app.modules.m1_acquisition.api import (
    CORE_STATEMENT_INPUTS,
    DEFAULT_STALE_ANNUAL_DAYS,
)

# Sign semantics per canonical line item (AUD-040). An item is unsigned
# only when the reported line itself cannot be negative; values are
# never abs()-ed into compliance — a negative unsigned value is flagged
# as corrupt/mis-mapped data. Every canonical item is documented in
# exactly one of the two maps below (a regression test partitions them
# against the parser's canonical item set), so a new item cannot arrive
# with undocumented sign semantics.
UNSIGNED_LINE_ITEM_SEMANTICS: dict[str, str] = {
    "revenue": "reported sales/income line; negative revenue is not a presentation",
    "cost_of_goods_sold": "cost magnitude subtracted from revenue",
    "operating_expenses": "reported operating-expenses total, a cost magnitude",
    "total_assets": "balance-sheet stock of assets",
    "current_assets": "balance-sheet stock of current assets",
    "current_liabilities": "balance-sheet stock of current liabilities",
    "inventory": "balance-sheet stock of inventory",
    "trade_receivables": "balance-sheet stock of receivables (gross reported line)",
    "long_term_debt": "debt principal outstanding (non-current)",
    "short_term_debt": "debt principal outstanding (current)",
    "cash_and_equivalents": "balance-sheet stock of cash",
    "capital_expenditure": "positive cash outflow amount (payments to acquire PP&E)",
    "depreciation_and_amortisation": "non-cash charge magnitude added back in cash flow",
    "dividends_paid": "positive cash outflow amount (payments of dividends)",
    "shares_outstanding": "share count",
    "dividends_per_share": "declared dividend per share",
}
UNSIGNED_LINE_ITEMS: tuple[str, ...] = tuple(UNSIGNED_LINE_ITEM_SEMANTICS)

# Signed items: a negative reported value is legitimate and must never
# be flagged by VAL-007 or abs()-ed away.
SIGNED_LINE_ITEM_SEMANTICS: dict[str, str] = {
    "gross_profit": "can be a gross loss when cost of goods sold exceeds revenue",
    "operating_income": "can be an operating loss",
    "net_income": "can be a net loss",
    "pre_tax_income": "can be a pre-tax loss",
    "income_tax_expense": "can be a tax benefit (negative expense)",
    "interest_expense": "can be net interest income",
    "shareholders_equity": "can be negative in distress (liabilities exceed assets)",
    "retained_earnings": "can be an accumulated deficit",
    "operating_cash_flow": "can be a net cash outflow from operations",
}


def rule_val_005_price_bounds(price_bar: PriceBar) -> list[QualityFlag]:
    """VAL-005: Reuse canonical PriceBar bounds check (OHLC >= 0, high >= low, volume >= 0)."""
    bar_key = (
        f"{price_bar.instrument_id}:{price_bar.trade_date.isoformat()}"
        f":{price_bar.provider}:{price_bar.adjustment or 'unknown'}"
    )
    try:
        PriceBar.model_validate(price_bar.model_dump())
    except ValidationError as exc:
        return [
            QualityFlag(
                code="INVALID_PRICE_BOUNDS",
                severity="error",
                field=f"price_bar:{bar_key}",
                reason=str(exc.errors()[0]["msg"]),
            )
        ]
    return []


def rule_val_006_dataset_completeness(
    statements: Sequence[FinancialStatement],
    price_bars: Sequence[PriceBar],
) -> tuple[list[QualityFlag], list[str]]:
    """VAL-006: Flag missing statements, missing price bars, or absent core statement inputs."""
    flags: list[QualityFlag] = []
    missing_inputs: list[str] = []

    if not statements:
        flags.append(
            QualityFlag(
                code="MISSING_STATEMENTS",
                severity="error",
                field="financial_statements",
                reason="No financial statements are stored for this company.",
            )
        )
        missing_inputs.append("financial_statements")

    if not price_bars:
        flags.append(
            QualityFlag(
                code="MISSING_PRICE_DATA",
                severity="warning",
                field="price_bars",
                reason="No price bars are stored for this company.",
            )
        )
        missing_inputs.append("price_bars")

    periodic = [
        s
        for s in statements
        if s.filing_type in ("10-K", "10-K/A", "10-Q", "10-Q/A", "annual", "quarterly")
    ]
    if periodic:
        latest = max(periodic, key=lambda s: (s.period_end, s.filed_at))
        for field_name in CORE_STATEMENT_INPUTS:
            if field_name not in latest.items:
                missing_inputs.append(field_name)
                flags.append(
                    QualityFlag(
                        code="MISSING_STATEMENT_INPUT",
                        severity="warning",
                        field=field_name,
                        reason=(
                            f"Missing '{field_name}' on latest {latest.filing_type} "
                            f"({latest.period_end.isoformat()})."
                        ),
                    )
                )

    return flags, missing_inputs


def rule_val_007_non_negative_unsigned_items(statement: FinancialStatement) -> list[QualityFlag]:
    """VAL-007: Flag negative values on unsigned statement fields."""
    flags: list[QualityFlag] = []
    for field_name in UNSIGNED_LINE_ITEMS:
        val = statement.items.get(field_name)
        if val is not None and val < Decimal("0"):
            flags.append(
                QualityFlag(
                    code="NEGATIVE_UNSIGNED_LINE_ITEM",
                    severity="error",
                    field=f"statement:{statement.statement_id}.items.{field_name}",
                    reason=(
                        f"Unsigned line item '{field_name}' has negative value {val} "
                        f"in statement {statement.statement_id}."
                    ),
                )
            )
    return flags


def rule_val_008_date_logic(
    statements: Sequence[FinancialStatement],
    price_bars: Sequence[PriceBar],
    *,
    reference_date: date,
) -> tuple[list[QualityFlag], set[str], set[str]]:
    """VAL-008: Flag future dates and filings dated before period_end."""
    flags: list[QualityFlag] = []
    bad_statement_ids: set[str] = set()
    bad_bar_keys: set[str] = set()

    for stmt in statements:
        if stmt.period_end > reference_date:
            bad_statement_ids.add(stmt.statement_id)
            flags.append(
                QualityFlag(
                    code="FUTURE_PERIOD_DATE",
                    severity="error",
                    field=f"statement:{stmt.statement_id}.period_end",
                    reason=(
                        f"Statement period_end {stmt.period_end.isoformat()} is after "
                        f"reference date {reference_date.isoformat()}."
                    ),
                )
            )
        if stmt.filed_at.date() > reference_date:
            bad_statement_ids.add(stmt.statement_id)
            flags.append(
                QualityFlag(
                    code="FUTURE_FILING_DATE",
                    severity="error",
                    field=f"statement:{stmt.statement_id}.filed_at",
                    reason=(
                        f"Statement filed_at {stmt.filed_at.date().isoformat()} is after "
                        f"reference date {reference_date.isoformat()}."
                    ),
                )
            )
        if stmt.filed_at.date() < stmt.period_end:
            bad_statement_ids.add(stmt.statement_id)
            flags.append(
                QualityFlag(
                    code="FILING_BEFORE_PERIOD_END",
                    severity="error",
                    field=f"statement:{stmt.statement_id}.filed_at",
                    reason=(
                        f"Statement filed_at {stmt.filed_at.date().isoformat()} precedes "
                        f"period_end {stmt.period_end.isoformat()}."
                    ),
                )
            )

    for bar in price_bars:
        if bar.trade_date > reference_date:
            bar_key = (
                f"{bar.instrument_id}:{bar.trade_date.isoformat()}:{bar.provider}"
                f":{bar.adjustment or 'unknown'}"
            )
            bad_bar_keys.add(bar_key)
            flags.append(
                QualityFlag(
                    code="FUTURE_PRICE_DATE",
                    severity="error",
                    field=f"price_bar:{bar_key}",
                    reason=(
                        f"PriceBar trade_date {bar.trade_date.isoformat()} is after "
                        f"reference date {reference_date.isoformat()}."
                    ),
                )
            )

    return flags, bad_statement_ids, bad_bar_keys


def rule_val_009_stale_filings(
    statements: Sequence[FinancialStatement],
    *,
    reference_date: date,
    stale_annual_days: int = DEFAULT_STALE_ANNUAL_DAYS,
) -> tuple[list[QualityFlag], list[str]]:
    """VAL-009: Flag when latest periodic filing is older than stale_annual_days."""
    periodic = [
        s
        for s in statements
        if s.filing_type in ("10-K", "10-K/A", "10-Q", "10-Q/A", "annual", "quarterly")
    ]
    if not periodic:
        return [], []
    latest = max(periodic, key=lambda s: (s.period_end, s.filed_at))
    if (reference_date - latest.period_end).days > stale_annual_days:
        stale_label = f"{latest.filing_type}:{latest.period_end.isoformat()}"
        return [
            QualityFlag(
                code="STALE_FILING",
                severity="warning",
                field="period_end",
                reason=(
                    f"Latest periodic statement ({latest.period_end.isoformat()}) is older "
                    f"than {stale_annual_days} days relative to {reference_date.isoformat()}."
                ),
            )
        ], [stale_label]
    return [], []


def rule_val_010_filing_period_type_consistency(
    statement: FinancialStatement,
) -> list[QualityFlag]:
    """VAL-010: Verify filing_type aligns with period_type."""
    if statement.filing_type in ("10-K", "10-K/A", "annual") and statement.period_type != "annual":
        return [
            QualityFlag(
                code="FILING_PERIOD_TYPE_MISMATCH",
                severity="error",
                field=f"statement:{statement.statement_id}.period_type",
                reason=(
                    f"Filing type '{statement.filing_type}' requires period_type='annual', "
                    f"found '{statement.period_type}'."
                ),
            )
        ]
    if (
        statement.filing_type in ("10-Q", "10-Q/A", "quarterly")
        and statement.period_type != "quarterly"
    ):
        return [
            QualityFlag(
                code="FILING_PERIOD_TYPE_MISMATCH",
                severity="error",
                field=f"statement:{statement.statement_id}.period_type",
                reason=(
                    f"Filing type '{statement.filing_type}' requires period_type='quarterly', "
                    f"found '{statement.period_type}'."
                ),
            )
        ]
    return []
