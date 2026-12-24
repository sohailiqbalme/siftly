"""3-tier validation engine orchestrator (FR-3, O2)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime

from app.contracts.canonical import (
    Company,
    DataQualityReport,
    FinancialStatement,
    Instrument,
    PriceBar,
    QualityFlag,
)
from app.modules.m1_acquisition.api import DEFAULT_STALE_ANNUAL_DAYS
from app.modules.m2_validation.domain.rules_business import (
    rule_val_005_price_bounds,
    rule_val_006_dataset_completeness,
    rule_val_007_non_negative_unsigned_items,
    rule_val_008_date_logic,
    rule_val_009_stale_filings,
    rule_val_010_filing_period_type_consistency,
)
from app.modules.m2_validation.domain.rules_consistency import (
    rule_val_011_fiscal_year_end_match,
    rule_val_012_statement_arithmetic,
    rule_val_013_currency_and_ohlc_envelope,
    rule_val_014_detect_duplicates,
    rule_val_015_detect_mis_scaling,
)
from app.modules.m2_validation.domain.rules_shape import (
    rule_val_001_company_shape,
    rule_val_002_statement_shape,
    rule_val_003_price_bar_shape,
    rule_val_004_canonical_linkage,
)


@dataclass(frozen=True)
class RecordStatusEntry:
    """Validation outcome for a single canonical row."""

    record_type: str
    record_id: str
    is_valid: bool
    flags: tuple[QualityFlag, ...]


@dataclass(frozen=True)
class CompanyValidationOutcome:
    """Complete DataQualityReport plus per-record fail-closed validation status."""

    report: DataQualityReport
    record_statuses: tuple[RecordStatusEntry, ...]
    validated_at: datetime


def _bar_identity(bar: PriceBar) -> str:
    # Basis is part of identity (AUD-014): adjusted and unadjusted bars
    # for one date/provider are distinct records with distinct statuses.
    return (
        f"{bar.instrument_id}:{bar.trade_date.isoformat()}:{bar.provider}"
        f":{bar.adjustment or 'unknown'}"
    )


def _group_error_flags_by_record(
    flags: Sequence[QualityFlag],
) -> dict[str, list[QualityFlag]]:
    """Group error flags once by their record prefix (statement:<id> / price_bar:<key>)."""
    grouped: dict[str, list[QualityFlag]] = {}
    for flag in flags:
        if flag.severity != "error":
            continue
        if flag.field.startswith("statement:") or flag.field.startswith("price_bar:"):
            grouped.setdefault(flag.field.split(".", 1)[0], []).append(flag)
    return grouped


def validate_company_bundle(
    *,
    company: Company | Mapping[str, object],
    instruments: Sequence[Instrument],
    statements: Sequence[FinancialStatement | Mapping[str, object]],
    price_bars: Sequence[PriceBar | Mapping[str, object]],
    market_codes: set[str],
    exchange_to_market: Mapping[str, str],
    market_currency: str | None = None,
    statement_record_ids: Mapping[int, str] | None = None,
    price_bar_record_ids: Mapping[int, str] | None = None,
    reference_date: date | None = None,
    stale_annual_days: int = DEFAULT_STALE_ANNUAL_DAYS,
) -> CompanyValidationOutcome:
    """Run Tier 1 -> Tier 2 -> Tier 3 validation rules across a company without mutating data."""
    ref_date = reference_date if reference_date is not None else datetime.now(UTC).date()
    validated_at = datetime.now(UTC)
    flags: list[QualityFlag] = []
    missing_inputs: list[str] = []
    stale_inputs: list[str] = []

    raw_company_id = (
        company.company_id
        if isinstance(company, Company)
        else str(company.get("company_id") or "unknown")
    )

    # --- Tier 1: Shape & schema ---
    valid_company, comp_flags = rule_val_001_company_shape(company)
    flags.extend(comp_flags)

    valid_statements: list[FinancialStatement] = []
    valid_stmt_db_ids: list[str] = []
    failed_raw_stmt_entries: list[RecordStatusEntry] = []

    for idx, raw_stmt in enumerate(statements):
        row_id = (
            statement_record_ids[idx]
            if statement_record_ids is not None and idx in statement_record_ids
            else (
                raw_stmt.statement_id
                if isinstance(raw_stmt, FinancialStatement)
                else f"raw_stmt_{idx}"
            )
        )
        parsed_stmt, stmt_flags = rule_val_002_statement_shape(raw_stmt, label=row_id)
        if parsed_stmt is not None:
            valid_statements.append(parsed_stmt)
            valid_stmt_db_ids.append(row_id)
        else:
            flags.extend(stmt_flags)
            failed_raw_stmt_entries.append(
                RecordStatusEntry(
                    record_type="statement",
                    record_id=row_id,
                    is_valid=False,
                    flags=tuple(stmt_flags),
                )
            )

    valid_bars: list[PriceBar] = []
    valid_bar_db_ids: list[str] = []
    failed_raw_bar_entries: list[RecordStatusEntry] = []

    for idx, raw_bar in enumerate(price_bars):
        row_id = (
            price_bar_record_ids[idx]
            if price_bar_record_ids is not None and idx in price_bar_record_ids
            else f"raw_bar_{idx}"
        )
        parsed_bar, bar_flags = rule_val_003_price_bar_shape(raw_bar, label=row_id)
        if parsed_bar is not None:
            valid_bars.append(parsed_bar)
            valid_bar_db_ids.append(
                row_id
                if price_bar_record_ids is not None and idx in price_bar_record_ids
                else _bar_identity(parsed_bar)
            )
        else:
            flags.extend(bar_flags)
            failed_raw_bar_entries.append(
                RecordStatusEntry(
                    record_type="price_bar",
                    record_id=row_id,
                    is_valid=False,
                    flags=tuple(bar_flags),
                )
            )

    invalid_stmt_keys: set[str] = set()
    invalid_bar_keys: set[str] = set()

    if valid_company is not None:
        link_flags, link_bad_stmts, link_bad_bars = rule_val_004_canonical_linkage(
            valid_company,
            market_codes=market_codes,
            instruments=instruments,
            exchange_to_market=exchange_to_market,
            statements=valid_statements,
            price_bars=valid_bars,
        )
        flags.extend(link_flags)
        invalid_stmt_keys.update(link_bad_stmts)
        invalid_bar_keys.update(link_bad_bars)

    # --- Tier 2: Business rules ---
    for bar in valid_bars:
        bar_flags = rule_val_005_price_bounds(bar)
        if bar_flags:
            flags.extend(bar_flags)
            invalid_bar_keys.add(_bar_identity(bar))

    completeness_flags, comp_missing = rule_val_006_dataset_completeness(
        valid_statements, valid_bars
    )
    flags.extend(completeness_flags)
    missing_inputs.extend(comp_missing)

    for stmt in valid_statements:
        neg_flags = rule_val_007_non_negative_unsigned_items(stmt)
        if neg_flags:
            flags.extend(neg_flags)
            invalid_stmt_keys.add(stmt.statement_id)

        period_flags = rule_val_010_filing_period_type_consistency(stmt)
        if period_flags:
            flags.extend(period_flags)
            invalid_stmt_keys.add(stmt.statement_id)

    date_flags, date_bad_stmts, date_bad_bars = rule_val_008_date_logic(
        valid_statements, valid_bars, reference_date=ref_date
    )
    flags.extend(date_flags)
    invalid_stmt_keys.update(date_bad_stmts)
    invalid_bar_keys.update(date_bad_bars)

    stale_flags, stale_list = rule_val_009_stale_filings(
        valid_statements, reference_date=ref_date, stale_annual_days=stale_annual_days
    )
    flags.extend(stale_flags)
    stale_inputs.extend(stale_list)

    # --- Tier 3: Cross-field consistency, duplicates (D3), mis-scaling (D4) ---
    if valid_company is not None:
        for stmt in valid_statements:
            flags.extend(rule_val_011_fiscal_year_end_match(valid_company, stmt))

    for stmt in valid_statements:
        arith_flags = rule_val_012_statement_arithmetic(stmt)
        if arith_flags:
            flags.extend(arith_flags)
            invalid_stmt_keys.add(stmt.statement_id)

    instruments_by_id = {inst.instrument_id: inst for inst in instruments}
    curr_flags, curr_bad_bars = rule_val_013_currency_and_ohlc_envelope(
        valid_statements,
        valid_bars,
        instruments_by_id=instruments_by_id,
        market_currency=market_currency,
    )
    flags.extend(curr_flags)
    invalid_bar_keys.update(curr_bad_bars)

    dup_flags, dup_stmt_flags, dup_bar_flags = rule_val_014_detect_duplicates(
        valid_statements, valid_bars
    )
    flags.extend(dup_flags)
    # Duplicate validity is per occurrence: the first copy stays valid
    # even though it shares the identity key with the duplicate.
    duplicate_flag_ids = {id(flag) for flag in dup_flags}

    scale_flags, scale_stmts = rule_val_015_detect_mis_scaling(valid_statements)
    flags.extend(scale_flags)
    invalid_stmt_keys.update(scale_stmts)

    # --- Build per-record statuses ---
    passed = not any(flag.severity == "error" for flag in flags)
    errors_by_record = _group_error_flags_by_record(flags)
    company_errors = [
        f
        for f in flags
        if f.severity == "error"
        and not f.field.startswith("statement:")
        and not f.field.startswith("price_bar:")
    ]
    record_statuses: list[RecordStatusEntry] = [
        RecordStatusEntry(
            record_type="company",
            record_id=raw_company_id,
            is_valid=passed and not company_errors,
            flags=tuple(company_errors),
        ),
        *failed_raw_stmt_entries,
        *failed_raw_bar_entries,
    ]

    for stmt_index, (stmt, db_id) in enumerate(
        zip(valid_statements, valid_stmt_db_ids, strict=True)
    ):
        stmt_is_valid = stmt.statement_id not in invalid_stmt_keys
        stmt_errs = [
            flag
            for flag in errors_by_record.get(f"statement:{stmt.statement_id}", [])
            if id(flag) not in duplicate_flag_ids
        ]
        if stmt_index in dup_stmt_flags:
            stmt_errs.append(dup_stmt_flags[stmt_index])
        record_statuses.append(
            RecordStatusEntry(
                record_type="statement",
                record_id=db_id,
                is_valid=stmt_is_valid and not stmt_errs,
                flags=tuple(stmt_errs),
            )
        )

    for bar_index, (bar, db_id) in enumerate(zip(valid_bars, valid_bar_db_ids, strict=True)):
        bar_key = _bar_identity(bar)
        prefix = f"price_bar:{bar_key}"
        bar_errs = [
            flag for flag in errors_by_record.get(prefix, []) if id(flag) not in duplicate_flag_ids
        ]
        if bar_index in dup_bar_flags:
            bar_errs.append(dup_bar_flags[bar_index])
        bar_is_valid = bar_key not in invalid_bar_keys
        record_statuses.append(
            RecordStatusEntry(
                record_type="price_bar",
                record_id=db_id,
                is_valid=bar_is_valid and not bar_errs,
                flags=tuple(bar_errs),
            )
        )

    report = DataQualityReport(
        company_id=raw_company_id,
        passed=passed,
        flags=flags,
        missing_inputs=missing_inputs,
        stale_inputs=stale_inputs,
    )
    return CompanyValidationOutcome(
        report=report,
        record_statuses=tuple(record_statuses),
        validated_at=validated_at,
    )


def validate_single_statement(
    statement: FinancialStatement | Mapping[str, object],
    *,
    company: Company | None = None,
    market_currency: str | None = None,
    reference_date: date | None = None,
) -> DataQualityReport:
    """Validate one standalone FinancialStatement (Tiers 1-3 single-statement rules)."""
    ref_date = reference_date if reference_date is not None else datetime.now(UTC).date()
    parsed, shape_flags = rule_val_002_statement_shape(statement)
    if parsed is None:
        company_id = (
            company.company_id
            if company is not None
            else str(statement.get("company_id") if isinstance(statement, Mapping) else "unknown")
        )
        return DataQualityReport(company_id=company_id, passed=False, flags=shape_flags)

    flags: list[QualityFlag] = []
    if company is not None and parsed.company_id != company.company_id:
        flags.append(
            QualityFlag(
                code="ORPHAN_CANONICAL_LINK",
                severity="error",
                field=f"statement:{parsed.statement_id}",
                reason=(
                    f"Statement company_id '{parsed.company_id}' does not match "
                    f"'{company.company_id}'."
                ),
            )
        )
    flags.extend(rule_val_007_non_negative_unsigned_items(parsed))
    flags.extend(rule_val_010_filing_period_type_consistency(parsed))
    date_flags, _, _ = rule_val_008_date_logic([parsed], [], reference_date=ref_date)
    flags.extend(date_flags)
    if company is not None:
        flags.extend(rule_val_011_fiscal_year_end_match(company, parsed))
    flags.extend(rule_val_012_statement_arithmetic(parsed))
    if market_currency is not None and parsed.currency != market_currency:
        flags.append(
            QualityFlag(
                code="STATEMENT_CURRENCY_MISMATCH",
                severity="warning",
                field=f"statement:{parsed.statement_id}.currency",
                reason=(
                    f"Statement currency '{parsed.currency}' differs from market currency "
                    f"'{market_currency}'."
                ),
            )
        )
    return DataQualityReport(
        company_id=parsed.company_id,
        passed=not any(flag.severity == "error" for flag in flags),
        flags=flags,
    )


def validate_single_price_bar(
    price_bar: PriceBar | Mapping[str, object],
    *,
    instrument: Instrument | None = None,
    reference_date: date | None = None,
) -> DataQualityReport:
    """Validate one standalone PriceBar (Tiers 1-3 single-bar rules)."""
    ref_date = reference_date if reference_date is not None else datetime.now(UTC).date()
    parsed, shape_flags = rule_val_003_price_bar_shape(price_bar)
    if parsed is None:
        company_id = str(
            price_bar.get("company_id") if isinstance(price_bar, Mapping) else "unknown"
        )
        return DataQualityReport(company_id=company_id, passed=False, flags=shape_flags)

    flags: list[QualityFlag] = []
    if instrument is not None and parsed.instrument_id != instrument.instrument_id:
        bar_key = _bar_identity(parsed)
        flags.append(
            QualityFlag(
                code="ORPHAN_CANONICAL_LINK",
                severity="error",
                field=f"price_bar:{bar_key}",
                reason=(
                    f"PriceBar instrument_id '{parsed.instrument_id}' does not match "
                    f"'{instrument.instrument_id}'."
                ),
            )
        )
    flags.extend(rule_val_005_price_bounds(parsed))
    date_flags, _, _ = rule_val_008_date_logic([], [parsed], reference_date=ref_date)
    flags.extend(date_flags)
    instruments_by_id = {instrument.instrument_id: instrument} if instrument is not None else {}
    curr_flags, _ = rule_val_013_currency_and_ohlc_envelope(
        [], [parsed], instruments_by_id=instruments_by_id
    )
    flags.extend(curr_flags)
    return DataQualityReport(
        company_id=parsed.company_id,
        passed=not any(flag.severity == "error" for flag in flags),
        flags=flags,
    )
