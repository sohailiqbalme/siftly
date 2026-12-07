"""Tier 2 validation rules (VAL-005..VAL-010): bounds, completeness, dates, staleness."""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from pydantic import ValidationError

from app.contracts.canonical import FinancialStatement, PriceBar, QualityFlag

CORE_STATEMENT_INPUTS: tuple[str, ...] = (
    "revenue",
    "net_income",
    "total_assets",
    "shareholders_equity",
    "operating_cash_flow",
)

UNSIGNED_LINE_ITEMS: tuple[str, ...] = (
    "revenue",
    "cost_of_goods_sold",
    "total_assets",
    "current_assets",
    "current_liabilities",
    "inventory",
    "trade_receivables",
    "long_term_debt",
    "cash_and_equivalents",
    "shares_outstanding",
    "dividends_per_share",
)

DEFAULT_STALE_ANNUAL_DAYS = 400


def rule_val_005_price_bounds(price_bar: PriceBar) -> list[QualityFlag]:
    """VAL-005: Reuse canonical PriceBar bounds check (OHLC >= 0, high >= low, volume >= 0)."""
    bar_key = f"{price_bar.instrument_id}:{price_bar.trade_date.isoformat()}:{price_bar.provider}"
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

    periodic = [s for s in statements if s.filing_type in ("10-K", "10-Q", "annual", "quarterly")]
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
            bar_key = f"{bar.instrument_id}:{bar.trade_date.isoformat()}:{bar.provider}"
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
    periodic = [s for s in statements if s.filing_type in ("10-K", "10-Q", "annual", "quarterly")]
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
    if statement.filing_type in ("10-K", "annual") and statement.period_type != "annual":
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
    if statement.filing_type in ("10-Q", "quarterly") and statement.period_type != "quarterly":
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
