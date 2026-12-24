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
    filing_family,
)
from app.core.validation_config import validation_thresholds

# Provisional thresholds live in config/validation.yaml (AUD-029,
# TODO(supervisor)); these names keep the config values for callers.
# VAL-015 floor: with only two comparable observations a tiny baseline
# makes the scale ratio meaningless, so the pair branch skips flagging
# below the floor. VAL-012 tolerance: filings round line items, so
# gross_profit may differ from revenue - cost_of_goods_sold by up to
# this many statement-currency units without flagging.
_THRESHOLDS = validation_thresholds()
SCALE_FACTOR_THRESHOLD = _THRESHOLDS.scale_factor_threshold
VAL_015_BASELINE_FLOOR = _THRESHOLDS.val_015_baseline_floor
VAL_012_ROUNDING_TOLERANCE_USD = _THRESHOLDS.val_012_rounding_tolerance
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
    if statement.filing_type in ("10-K", "10-K/A", "annual"):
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
        bar_key = bar_identity_key(bar)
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


# Signed lines that legitimately swing through zero (near-breakeven
# profit <-> loss). A magnitude-ratio jump across a sign change, or from
# a near-zero baseline, is ordinary business — not a unit/scale error —
# so VAL-015 only flags these on same-sign, material-baseline jumps.
SIGNED_VOLATILE_ITEMS: frozenset[str] = frozenset(
    {
        "gross_profit",
        "operating_income",
        "net_income",
        "pre_tax_income",
        "income_tax_expense",
        "interest_expense",
        "operating_cash_flow",
        "shareholders_equity",
        "retained_earnings",
    }
)


def _bar_identity_key(bar: PriceBar) -> tuple[str, date, str, str | None]:
    """Full price-bar identity (AUD-014): instrument, date, provider, basis.

    Version is the correction counter on the stored row; two bars that
    differ in provider or adjustment basis are distinct observations
    resolved by configured provider precedence at read time, never
    duplicates of each other. Dual-class instruments of one company are
    distinct instruments and never collide.
    """
    return (bar.instrument_id, bar.trade_date, bar.provider, bar.adjustment)


def bar_identity_key(bar: PriceBar) -> str:
    """Canonical price-bar identity string, basis included (AUD-014)."""
    return (
        f"{bar.instrument_id}:{bar.trade_date.isoformat()}:{bar.provider}"
        f":{bar.adjustment or 'unknown'}"
    )


def rule_val_014_detect_duplicates(
    statements: Sequence[FinancialStatement],
    price_bars: Sequence[PriceBar],
) -> tuple[list[QualityFlag], dict[int, QualityFlag], dict[int, QualityFlag]]:
    """VAL-014 (D3): Flag exact duplicate statements and price bars.

    A restatement/amendment (different filing reference or version of
    one lineage) is a version, not a duplicate. A price bar duplicates
    only on full identity (instrument, date, provider, basis); the same
    date from another provider/basis/instrument is legitimate.

    Returns occurrence-indexed duplicate flags: exact duplicates share
    an identity key with the legitimate first copy, so validity must be
    assigned per occurrence, never per identity.
    """
    flags: list[QualityFlag] = []
    duplicate_statements: dict[int, QualityFlag] = {}
    duplicate_bars: dict[int, QualityFlag] = {}

    seen_statements: dict[tuple[str, str, str, date, str, str, int], str] = {}
    for stmt_index, stmt in enumerate(statements):
        stmt_key = (
            stmt.company_id,
            stmt.filing_type,
            stmt.period_type,
            stmt.period_end,
            stmt.provider,
            stmt.filing_reference,
            stmt.version,
        )
        if stmt_key in seen_statements:
            flag = QualityFlag(
                code="DUPLICATE_STATEMENT",
                severity="error",
                field=f"statement:{stmt.statement_id}",
                reason=(
                    f"Duplicate {stmt.filing_type} statement {stmt.filing_reference} "
                    f"for period {stmt.period_end} "
                    f"(first copy: {seen_statements[stmt_key]})."
                ),
            )
            flags.append(flag)
            duplicate_statements[stmt_index] = flag
        else:
            seen_statements[stmt_key] = stmt.statement_id

    seen_bars: dict[tuple[str, date, str, str | None], str] = {}
    for bar_index, bar in enumerate(price_bars):
        bar_key = bar_identity_key(bar)
        identity = _bar_identity_key(bar)
        if identity in seen_bars:
            flag = QualityFlag(
                code="DUPLICATE_PRICE_BAR",
                severity="error",
                field=f"price_bar:{bar_key}",
                reason=(
                    f"Duplicate price bar for instrument {bar.instrument_id} on "
                    f"{bar.trade_date.isoformat()} from {bar.provider} "
                    f"(basis {bar.adjustment or 'unknown'}; "
                    f"first copy: {seen_bars[identity]})."
                ),
            )
            flags.append(flag)
            duplicate_bars[bar_index] = flag
        else:
            seen_bars[identity] = bar_key

    return flags, duplicate_statements, duplicate_bars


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
    """VAL-015 (D4): Flag >= 1,000x unit/scale jumps across comparable filings.

    Signed volatile lines (net income and friends) are scoped safely
    (AUD-014): a swing through zero or from a near-breakeven baseline
    below the materiality floor is legitimate and never flagged; only
    same-sign jumps from a material baseline count. Unsigned lines keep
    the original median/pair behaviour. Only the latest version of each
    statement lineage is an observation — an amendment beside its
    original is one period, not two.
    """
    flags: list[QualityFlag] = []
    flagged_statement_ids: set[str] = set()
    reported_pairs: set[tuple[str, str]] = set()

    latest_by_lineage: dict[tuple[str, str, str, date, str], FinancialStatement] = {}
    for stmt in statements:
        key = (
            stmt.company_id,
            filing_family(stmt.filing_type),
            stmt.period_type,
            stmt.period_end,
            stmt.provider,
        )
        existing = latest_by_lineage.get(key)
        if existing is None or (stmt.filed_at, stmt.version) >= (
            existing.filed_at,
            existing.version,
        ):
            latest_by_lineage[key] = stmt
    deduped_statements = list(latest_by_lineage.values())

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

        # Signed observations keep their sign: magnitude alone cannot
        # distinguish a scale error from a profit<->loss swing.
        field_obs: dict[str, list[tuple[FinancialStatement, Decimal]]] = {}
        for stmt in group_stmts:
            for field_name, val in stmt.items.items():
                if val is not None and val != Decimal("0"):
                    field_obs.setdefault(field_name, []).append((stmt, val))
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
            signed_volatile = field_name in SIGNED_VOLATILE_ITEMS

            if len(obs) >= 3:
                baseline = _median_decimal([abs(val) for _, val in obs])
                median_signed = _median_decimal([val for _, val in obs])
                if signed_volatile and baseline < VAL_015_BASELINE_FLOOR:
                    continue
                for stmt, val in obs:
                    if signed_volatile and (val > 0) != (median_signed > 0):
                        continue  # sign swing vs the median: legitimate
                    ratio = _magnitude_ratio(abs(val), baseline)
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
                                        f"Line item '{field_name}' magnitude ({abs(val)}) "
                                        f"deviates by {ratio:.1f}x from company median "
                                        f"({baseline}), suggesting a unit/scale error."
                                    ),
                                )
                            )
            else:
                earlier_stmt, earlier_val = obs[0]
                later_stmt, later_val = obs[1]
                if signed_volatile and (earlier_val > 0) != (later_val > 0):
                    continue  # profit <-> loss swing: legitimate
                earlier_mag, later_mag = abs(earlier_val), abs(later_val)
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
