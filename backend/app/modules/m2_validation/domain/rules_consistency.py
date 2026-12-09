"""Tier 3 rules (VAL-011..VAL-015): cross-field consistency, duplicates (D3), scale (D4)."""

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal

from app.contracts.canonical import (
    Company,
    FinancialStatement,
    Instrument,
    PriceBar,
    QualityFlag,
)

SCALE_FACTOR_THRESHOLD = Decimal("1000")
# TODO(supervisor): provisional VAL-015 materiality floor (Step 4 G1, Step 5 Phase 0).
# With only two comparable observations a tiny baseline (e.g. $1 -> $5,000) makes the
# 1,000x ratio meaningless, so the pair branch below skips flagging when the smaller
# magnitude is below this floor. The >= 3-observation median branch is unchanged: a
# 1,000x deviation from a multi-filing median is still flagged.
VAL_015_BASELINE_FLOOR = Decimal("1000")
# TODO(supervisor): provisional VAL-012 XBRL rounding tolerance in USD (Step 4 G2,
# Step 5 Phase 0). Real filings round line items, so gross_profit may differ from
# revenue - cost_of_goods_sold by up to this amount without flagging.
VAL_012_ROUNDING_TOLERANCE_USD = Decimal("1")
BALANCE_SHEET_STOCK_ITEMS: tuple[str, ...] = (
    "total_assets",
    "current_assets",
    "current_liabilities",
    "cash_and_equivalents",
    "shareholders_equity",
    "long_term_debt",
    "shares_outstanding",
)


def rule_val_011_fiscal_year_end_match(
    company: Company,
    statement: FinancialStatement,
) -> list[QualityFlag]:
    """VAL-011: Flag annual filings whose period_end month differs from company FYE month."""
    if statement.filing_type in ("10-K", "annual"):
        if statement.period_end.month != company.fiscal_year_end_month:
            return [
                QualityFlag(
                    code="FISCAL_YEAR_END_MISMATCH",
                    severity="warning",
                    field=f"statement:{statement.statement_id}.period_end",
                    reason=(
                        f"Annual statement period_end month {statement.period_end.month} differs "
                        f"from company fiscal_year_end_month {company.fiscal_year_end_month}."
                    ),
                )
            ]
    return []


def rule_val_012_statement_arithmetic(statement: FinancialStatement) -> list[QualityFlag]:
    """VAL-012: Check internal accounting subset & arithmetic consistency when inputs exist."""
    flags: list[QualityFlag] = []
    items = statement.items

    current_assets = items.get("current_assets")
    total_assets = items.get("total_assets")
    if current_assets is not None and total_assets is not None and current_assets > total_assets:
        flags.append(
            QualityFlag(
                code="STATEMENT_TOTAL_INCONSISTENCY",
                severity="error",
                field=f"statement:{statement.statement_id}.items.current_assets",
                reason=(
                    f"current_assets ({current_assets}) exceeds total_assets ({total_assets})."
                ),
            )
        )

    cash = items.get("cash_and_equivalents")
    if cash is not None and current_assets is not None and cash > current_assets:
        flags.append(
            QualityFlag(
                code="STATEMENT_TOTAL_INCONSISTENCY",
                severity="error",
                field=f"statement:{statement.statement_id}.items.cash_and_equivalents",
                reason=(
                    f"cash_and_equivalents ({cash}) exceeds current_assets ({current_assets})."
                ),
            )
        )

    inventory = items.get("inventory")
    if inventory is not None and current_assets is not None and inventory > current_assets:
        flags.append(
            QualityFlag(
                code="STATEMENT_TOTAL_INCONSISTENCY",
                severity="error",
                field=f"statement:{statement.statement_id}.items.inventory",
                reason=f"inventory ({inventory}) exceeds current_assets ({current_assets}).",
            )
        )

    revenue = items.get("revenue")
    cogs = items.get("cost_of_goods_sold")
    gross_profit = items.get("gross_profit")
    if revenue is not None and cogs is not None and gross_profit is not None:
        expected = revenue - cogs
        if abs(gross_profit - expected) > VAL_012_ROUNDING_TOLERANCE_USD:
            flags.append(
                QualityFlag(
                    code="STATEMENT_TOTAL_INCONSISTENCY",
                    severity="error",
                    field=f"statement:{statement.statement_id}.items.gross_profit",
                    reason=(
                        f"gross_profit ({gross_profit}) does not equal "
                        f"revenue - cost_of_goods_sold ({expected})."
                    ),
                )
            )

    return flags


def rule_val_013_currency_and_ohlc_envelope(
    statements: Sequence[FinancialStatement],
    price_bars: Sequence[PriceBar],
    *,
    instruments_by_id: Mapping[str, Instrument],
    market_currency: str | None = None,
) -> tuple[list[QualityFlag], set[str]]:
    """VAL-013: Verify OHLC high/low envelope around open/close and currency alignment."""
    flags: list[QualityFlag] = []
    bad_bar_keys: set[str] = set()

    for bar in price_bars:
        bar_key = f"{bar.instrument_id}:{bar.trade_date.isoformat()}:{bar.provider}"
        if bar.low > min(bar.open, bar.close) or bar.high < max(bar.open, bar.close):
            bad_bar_keys.add(bar_key)
            flags.append(
                QualityFlag(
                    code="OHLC_ENVELOPE_VIOLATION",
                    severity="error",
                    field=f"price_bar:{bar_key}",
                    reason=(
                        f"OHLC envelope violated on {bar.trade_date.isoformat()}: "
                        f"low={bar.low}, open={bar.open}, close={bar.close}, high={bar.high}."
                    ),
                )
            )
        inst = instruments_by_id.get(bar.instrument_id)
        if inst is not None and bar.currency != inst.currency:
            bad_bar_keys.add(bar_key)
            flags.append(
                QualityFlag(
                    code="PRICE_CURRENCY_MISMATCH",
                    severity="error",
                    field=f"price_bar:{bar_key}.currency",
                    reason=(
                        f"PriceBar currency '{bar.currency}' differs from instrument currency "
                        f"'{inst.currency}'."
                    ),
                )
            )

    if market_currency is not None:
        for stmt in statements:
            if stmt.currency != market_currency:
                flags.append(
                    QualityFlag(
                        code="STATEMENT_CURRENCY_MISMATCH",
                        severity="warning",
                        field=f"statement:{stmt.statement_id}.currency",
                        reason=(
                            f"Statement currency '{stmt.currency}' differs from market currency "
                            f"'{market_currency}'."
                        ),
                    )
                )

    return flags, bad_bar_keys


def rule_val_014_detect_duplicates(
    statements: Sequence[FinancialStatement],
    price_bars: Sequence[PriceBar],
) -> tuple[list[QualityFlag], set[str], set[str]]:
    """VAL-014 (D3): Flag duplicate statements (company, period_end, filing_type) & price bars."""
    flags: list[QualityFlag] = []
    duplicate_statement_ids: set[str] = set()
    duplicate_bar_keys: set[str] = set()

    seen_statements: dict[tuple[str, date, str], str] = {}
    for stmt in statements:
        stmt_key = (stmt.company_id, stmt.period_end, stmt.filing_type)
        if stmt_key in seen_statements:
            duplicate_statement_ids.add(stmt.statement_id)
            flags.append(
                QualityFlag(
                    code="DUPLICATE_STATEMENT",
                    severity="error",
                    field=f"statement:{stmt.statement_id}",
                    reason=(
                        f"Duplicate {stmt.filing_type} statement for period {stmt.period_end} "
                        f"(first copy: {seen_statements[stmt_key]})."
                    ),
                )
            )
        else:
            seen_statements[stmt_key] = stmt.statement_id

    seen_inst_bars: dict[tuple[str, date], str] = {}
    seen_company_bars: dict[tuple[str, date], str] = {}
    for bar in price_bars:
        bar_key = f"{bar.instrument_id}:{bar.trade_date.isoformat()}:{bar.provider}"
        inst_key = (bar.instrument_id, bar.trade_date)
        comp_key = (bar.company_id, bar.trade_date)
        if inst_key in seen_inst_bars or comp_key in seen_company_bars:
            duplicate_bar_keys.add(bar_key)
            first_ref = seen_inst_bars.get(inst_key) or seen_company_bars[comp_key]
            flags.append(
                QualityFlag(
                    code="DUPLICATE_PRICE_BAR",
                    severity="error",
                    field=f"price_bar:{bar_key}",
                    reason=(
                        f"Duplicate price bar for {bar.company_id} on "
                        f"{bar.trade_date.isoformat()} (first copy: {first_ref})."
                    ),
                )
            )
        else:
            seen_inst_bars[inst_key] = bar_key
            seen_company_bars[comp_key] = bar_key

    return flags, duplicate_statement_ids, duplicate_bar_keys


def _median_decimal(values: Sequence[Decimal]) -> Decimal:
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / Decimal("2")


def _magnitude_ratio(a: Decimal, b: Decimal) -> Decimal:
    hi = max(a, b)
    lo = min(a, b)
    if lo == Decimal("0"):
        return Decimal("0")
    return hi / lo


def rule_val_015_detect_mis_scaling(
    statements: Sequence[FinancialStatement],
) -> tuple[list[QualityFlag], set[str]]:
    """VAL-015 (D4): Flag >= 1,000x unit/scale jumps across comparable filings of same company."""
    flags: list[QualityFlag] = []
    flagged_statement_ids: set[str] = set()
    reported_pairs: set[tuple[str, str]] = set()

    deduped_statements: list[FinancialStatement] = []
    seen_periods: set[tuple[str, date, str]] = set()
    for stmt in statements:
        key = (stmt.company_id, stmt.period_end, stmt.filing_type)
        if key not in seen_periods:
            seen_periods.add(key)
            deduped_statements.append(stmt)

    by_group: dict[str, list[FinancialStatement]] = {"annual": [], "quarterly": []}
    for stmt in deduped_statements:
        if stmt.period_type in by_group:
            by_group[stmt.period_type].append(stmt)

    groups: list[tuple[str, Sequence[FinancialStatement], tuple[str, ...] | None]] = [
        ("annual", sorted(by_group["annual"], key=lambda s: (s.period_end, s.filed_at)), None),
        (
            "quarterly",
            sorted(by_group["quarterly"], key=lambda s: (s.period_end, s.filed_at)),
            None,
        ),
        (
            "balance_sheet_cross_form",
            sorted(deduped_statements, key=lambda s: (s.period_end, s.filed_at)),
            BALANCE_SHEET_STOCK_ITEMS,
        ),
    ]

    for _group_name, group_stmts, allowed_fields in groups:
        if len(group_stmts) < 2:
            continue

        # One pass over the group builds every field's non-zero observations
        # (in group order) and each field's median once, instead of
        # re-scanning all statements and re-sorting magnitudes per field.
        field_obs: dict[str, list[tuple[FinancialStatement, Decimal]]] = {}
        for stmt in group_stmts:
            for field_name, val in stmt.items.items():
                if val is not None and val != Decimal("0"):
                    field_obs.setdefault(field_name, []).append((stmt, abs(val)))
        if allowed_fields is not None:
            field_obs = {
                field_name: obs
                for field_name, obs in field_obs.items()
                if field_name in allowed_fields
            }

        for field_name in sorted(field_obs):
            obs = field_obs[field_name]
            if len(obs) < 2:
                continue

            if len(obs) >= 3:
                baseline = _median_decimal([mag for _, mag in obs])
                for stmt, mag in obs:
                    ratio = _magnitude_ratio(mag, baseline)
                    if ratio >= SCALE_FACTOR_THRESHOLD:
                        pair = (stmt.statement_id, field_name)
                        if pair not in reported_pairs:
                            reported_pairs.add(pair)
                            flagged_statement_ids.add(stmt.statement_id)
                            flags.append(
                                QualityFlag(
                                    code="SUSPECTED_SCALE_ERROR",
                                    severity="error",
                                    field=f"statement:{stmt.statement_id}.items.{field_name}",
                                    reason=(
                                        f"Line item '{field_name}' magnitude ({mag}) deviates by "
                                        f"{ratio:.1f}x from company median ({baseline}), "
                                        f"suggesting a unit/scale error."
                                    ),
                                )
                            )
            else:
                earlier_stmt, earlier_mag = obs[0]
                later_stmt, later_mag = obs[1]
                if min(earlier_mag, later_mag) < VAL_015_BASELINE_FLOOR:
                    continue
                ratio = _magnitude_ratio(earlier_mag, later_mag)
                if ratio >= SCALE_FACTOR_THRESHOLD:
                    pair = (later_stmt.statement_id, field_name)
                    if pair not in reported_pairs:
                        reported_pairs.add(pair)
                        flagged_statement_ids.add(later_stmt.statement_id)
                        flags.append(
                            QualityFlag(
                                code="SUSPECTED_SCALE_ERROR",
                                severity="error",
                                field=f"statement:{later_stmt.statement_id}.items.{field_name}",
                                reason=(
                                    f"Line item '{field_name}' shifted by {ratio:.1f}x between "
                                    f"{earlier_stmt.statement_id} ({earlier_mag}) and "
                                    f"{later_stmt.statement_id} ({later_mag})."
                                ),
                            )
                        )

    return flags, flagged_statement_ids
