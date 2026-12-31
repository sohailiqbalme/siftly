"""M2 validation database repository: read canonical rows and persist D1 outcomes."""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Literal, cast
from uuid import uuid4

import sqlalchemy as sa
from pydantic import ValidationError
from sqlalchemy import Table, func, select
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session, defer

from app.contracts.canonical import (
    Company,
    DataQualityReport,
    FinancialStatement,
    Instrument,
    ItemDuration,
    PriceAdjustment,
    PriceBar,
)
from app.core.db import dialect_insert, session_dialect_name
from app.modules.m2_validation.domain.validation_engine import CompanyValidationOutcome
from app.modules.m2_validation.models import (
    CompanyRow,
    ExchangeRow,
    FinancialStatementRow,
    InstrumentRow,
    MarketRow,
    PriceBarRow,
    RecordValidationStatusRow,
    ValidationRunRow,
)


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _to_decimal(value: object) -> Decimal:
    """Return a Decimal for a stored numeric value without a float round-trip."""
    return value if isinstance(value, Decimal) else Decimal(str(value))


# Provenance columns added by migration 0006. A pre-migration
# `price_bars` table does not have them yet; like the M1 repository
# (which reflects the table), the bundle load must tolerate that and
# report the provenance as unknown (None) instead of crashing.
_PROVENANCE_COLUMNS = ("adjustment", "retrieved_at", "version")


def _table_columns(db: Session, table_name: str) -> frozenset[str]:
    """Column names actually present on a table, inspected fresh (AUD-040).

    No permanent cache: a live migration that adds a column must be seen
    by the next call, not after a process restart.
    """
    bind = db.get_bind()
    engine = bind.engine if isinstance(bind, Connection) else bind
    return frozenset(str(column["name"]) for column in sa.inspect(engine).get_columns(table_name))


def _price_bar_columns(db: Session) -> frozenset[str]:
    """Column names actually present on `price_bars` (cached per engine)."""
    return _table_columns(db, "price_bars")


@dataclass(frozen=True)
class LoadedCompanyBundle:
    """Canonical payloads loaded from DB for 3-tier M2 validation.

    Statements and price bars are built as contracts directly from ORM rows, so
    Tier 1 shape rules receive them as-is instead of re-validating a dict that
    was itself converted from the row. A row too corrupt to build is kept as a
    raw dict payload so Tier 1 can still flag it instead of failing the load.
    """

    company_payload: dict[str, object]
    market_codes: set[str]
    market_currency: str | None
    exchange_to_market: dict[str, str]
    instruments: tuple[Instrument, ...]
    statement_payloads: tuple[FinancialStatement | dict[str, object], ...]
    statement_record_ids: dict[int, str]
    price_bar_payloads: tuple[PriceBar | dict[str, object], ...]
    price_bar_record_ids: dict[int, str]


def list_all_company_ids(db: Session) -> list[str]:
    """Return all canonical company IDs ordered deterministically."""
    rows = db.scalars(select(CompanyRow.id).order_by(CompanyRow.id.asc())).all()
    return [str(cid) for cid in rows]


def load_company_bundle(db: Session, company_id: str) -> LoadedCompanyBundle | None:
    """Load canonical Company, Markets, Exchanges, Instruments, Statements, and PriceBars."""
    company_row = db.get(CompanyRow, company_id)
    if company_row is None:
        return None

    # Only this company's market row is ever read (VAL-004 checks membership
    # of the company's own market_code), so fetch that row alone instead of
    # every market on every bundle load.
    markets = list(
        db.scalars(select(MarketRow).where(MarketRow.code == company_row.market_code)).all()
    )
    market_codes = {m.code for m in markets}
    market_currency = next(
        (m.currency for m in markets if m.code == company_row.market_code),
        None,
    )

    inst_rows = list(
        db.scalars(
            select(InstrumentRow)
            .where(InstrumentRow.company_id == company_id)
            .order_by(InstrumentRow.id.asc())
        ).all()
    )
    instruments = tuple(
        Instrument(
            instrument_id=inst.id,
            company_id=inst.company_id,
            ticker=inst.ticker,
            exchange_mic=inst.exchange_mic,
            currency=inst.currency,
        )
        for inst in inst_rows
    )

    # Only exchanges backing this company's instruments are ever read
    # (VAL-004 looks up each instrument's exchange_mic), so fetch those
    # rows alone. Filtering by mic keeps the exact lookup results VAL-004
    # saw from the unfiltered map, including the cross-market mismatch flag.
    instrument_mics = {inst.exchange_mic for inst in inst_rows}
    exchanges = (
        list(db.scalars(select(ExchangeRow).where(ExchangeRow.mic.in_(instrument_mics))).all())
        if instrument_mics
        else []
    )
    exchange_to_market = {ex.mic: ex.market_code for ex in exchanges}

    # Tolerate a pre-migration (pre-0007) financial_statements table: defer
    # item_sources when the column does not exist yet and report provenance
    # as unknown ({}) instead of crashing the bundle load.
    statement_columns = _table_columns(db, "financial_statements")
    has_item_sources = "item_sources" in statement_columns
    stmt_query = (
        select(FinancialStatementRow)
        .where(FinancialStatementRow.company_id == company_id)
        .order_by(
            FinancialStatementRow.period_end.asc(),
            FinancialStatementRow.filed_at.asc(),
            FinancialStatementRow.created_at.asc(),
            FinancialStatementRow.id.asc(),
        )
    )
    # Pre-0013 tables lack the lineage/date columns; defer whatever is
    # absent and report those fields as explicit unknowns below.
    _statement_optional = (
        "item_sources",
        "item_durations",
        "filing_family",
        "period_start",
        "acceptance_at",
        "retrieved_at",
        "version",
        "supersedes_id",
    )
    missing_statement_columns = [
        name for name in _statement_optional if name not in statement_columns
    ]
    if missing_statement_columns:
        stmt_query = stmt_query.options(
            *(defer(getattr(FinancialStatementRow, name)) for name in missing_statement_columns)
        )
    stmt_rows = list(db.scalars(stmt_query).all())
    stmt_payloads: list[FinancialStatement | dict[str, object]] = []
    stmt_record_ids: dict[int, str] = {}
    for idx, stmt in enumerate(stmt_rows):
        stmt_record_ids[idx] = stmt.id
        try:
            stmt_payloads.append(
                FinancialStatement(
                    statement_id=stmt.id,
                    company_id=stmt.company_id,
                    filing_type=cast(
                        Literal["10-K", "10-K/A", "10-Q", "10-Q/A", "8-K", "annual", "quarterly"],
                        stmt.filing_type,
                    ),
                    period_end=stmt.period_end,
                    period_type=cast(Literal["annual", "quarterly"], stmt.period_type),
                    currency=stmt.currency,
                    provider=stmt.provider,
                    filing_reference=stmt.filing_reference,
                    filed_at=_ensure_utc(stmt.filed_at),
                    items={str(k): _to_decimal(v) for k, v in dict(stmt.items).items()},
                    item_sources=(
                        {str(k): str(v) for k, v in dict(stmt.item_sources).items()}
                        if has_item_sources and stmt.item_sources
                        else {}
                    ),
                    item_durations=(
                        {
                            str(k): ItemDuration.model_validate_json(json.dumps(v))
                            for k, v in dict(stmt.item_durations).items()
                            if isinstance(v, dict)
                        }
                        if "item_durations" in statement_columns and stmt.item_durations
                        else {}
                    ),
                    period_start=(
                        stmt.period_start if "period_start" in statement_columns else None
                    ),
                    acceptance_at=(
                        _ensure_utc(stmt.acceptance_at)
                        if "acceptance_at" in statement_columns and stmt.acceptance_at is not None
                        else None
                    ),
                    retrieved_at=(
                        _ensure_utc(stmt.retrieved_at)
                        if "retrieved_at" in statement_columns and stmt.retrieved_at is not None
                        else None
                    ),
                    version=(
                        int(stmt.version)
                        if "version" in statement_columns and stmt.version is not None
                        else 1
                    ),
                    supersedes_statement_id=(
                        stmt.supersedes_id if "supersedes_id" in statement_columns else None
                    ),
                )
            )
        except (ValidationError, ValueError, TypeError, InvalidOperation):
            stmt_payloads.append(
                {
                    "statement_id": stmt.id,
                    "company_id": stmt.company_id,
                    "filing_type": stmt.filing_type,
                    "period_end": stmt.period_end,
                    "period_type": stmt.period_type,
                    "currency": stmt.currency,
                    "provider": stmt.provider,
                    "filing_reference": stmt.filing_reference,
                    "filed_at": _ensure_utc(stmt.filed_at),
                    "items": dict(stmt.items),
                    "item_sources": (
                        dict(stmt.item_sources) if has_item_sources and stmt.item_sources else {}
                    ),
                }
            )

    # Tolerate a pre-migration (pre-0006) price_bars table: defer the
    # provenance columns the table does not have yet so the SELECT does
    # not name them, and report that provenance as None below.
    present_columns = _price_bar_columns(db)
    bar_query = (
        select(PriceBarRow)
        .where(PriceBarRow.company_id == company_id)
        .order_by(
            PriceBarRow.trade_date.asc(),
            PriceBarRow.created_at.asc(),
            PriceBarRow.id.asc(),
        )
    )
    missing_provenance = [name for name in _PROVENANCE_COLUMNS if name not in present_columns]
    if missing_provenance:
        bar_query = bar_query.options(
            *(defer(getattr(PriceBarRow, name)) for name in missing_provenance)
        )
    bar_rows = list(db.scalars(bar_query).all())
    instruments_by_id = {inst.id: inst for inst in inst_rows}
    bar_payloads: list[PriceBar | dict[str, object]] = []
    bar_record_ids: dict[int, str] = {}
    for idx, bar in enumerate(bar_rows):
        bar_record_ids[idx] = bar.id
        # Provenance travels with the bar to M3: adjustment/retrieved_at
        # from the row (None when the column or value is absent), and the
        # listing identity from the persisted instrument/exchange rows
        # the adapter verified at ingest — never relabelled here.
        adjustment = (
            cast(PriceAdjustment | None, bar.adjustment)
            if "adjustment" in present_columns
            else None
        )
        retrieved_at = (
            _ensure_utc(bar.retrieved_at)
            if "retrieved_at" in present_columns and bar.retrieved_at is not None
            else None
        )
        instrument_row = instruments_by_id.get(bar.instrument_id)
        symbol = instrument_row.ticker if instrument_row is not None else None
        exchange_mic = instrument_row.exchange_mic if instrument_row is not None else None
        market_code = (
            exchange_to_market.get(exchange_mic, company_row.market_code)
            if exchange_mic is not None
            else company_row.market_code
        )
        try:
            bar_payloads.append(
                PriceBar(
                    instrument_id=bar.instrument_id,
                    company_id=bar.company_id,
                    trade_date=bar.trade_date,
                    currency=bar.currency,
                    open=_to_decimal(bar.open),
                    high=_to_decimal(bar.high),
                    low=_to_decimal(bar.low),
                    close=_to_decimal(bar.close),
                    volume=int(bar.volume),
                    provider=bar.provider,
                    adjustment=adjustment,
                    retrieved_at=retrieved_at,
                    symbol=symbol,
                    exchange_mic=exchange_mic,
                    market_code=market_code,
                    version=(
                        int(bar.version)
                        if "version" in present_columns and bar.version is not None
                        else None
                    ),
                )
            )
        except (ValidationError, ValueError, TypeError, InvalidOperation):
            bar_payloads.append(
                {
                    "instrument_id": bar.instrument_id,
                    "company_id": bar.company_id,
                    "trade_date": bar.trade_date,
                    "currency": bar.currency,
                    "open": _to_decimal(bar.open),
                    "high": _to_decimal(bar.high),
                    "low": _to_decimal(bar.low),
                    "close": _to_decimal(bar.close),
                    "volume": int(bar.volume),
                    "provider": bar.provider,
                    "adjustment": adjustment,
                    "retrieved_at": retrieved_at,
                    "symbol": symbol,
                    "exchange_mic": exchange_mic,
                    "market_code": market_code,
                }
            )

    company_payload: dict[str, object] = {
        "company_id": company_row.id,
        "name": company_row.name,
        "sector": company_row.sector,
        "market_code": company_row.market_code,
        "fiscal_year_end_month": company_row.fiscal_year_end_month,
        "external_ids": dict(company_row.external_ids),
    }

    return LoadedCompanyBundle(
        company_payload=company_payload,
        market_codes=market_codes,
        market_currency=market_currency,
        exchange_to_market=exchange_to_market,
        instruments=instruments,
        statement_payloads=tuple(stmt_payloads),
        statement_record_ids=stmt_record_ids,
        price_bar_payloads=tuple(bar_payloads),
        price_bar_record_ids=bar_record_ids,
    )


def save_validation_outcome(db: Session, outcome: CompanyValidationOutcome) -> ValidationRunRow:
    """Persist a ValidationRunRow and upsert fail-closed per-record validation statuses."""
    report_dict = dict(outcome.report.model_dump(mode="json"))
    run_id = str(uuid4())
    validated_at = _ensure_utc(outcome.validated_at)
    # Keep validated_at strictly increasing per company so "latest run" ordering
    # by validated_at alone is deterministic (no random-UUID tie-break, P16).
    latest_validated_at = db.scalar(
        select(func.max(ValidationRunRow.validated_at)).where(
            ValidationRunRow.company_id == outcome.report.company_id
        )
    )
    if latest_validated_at is not None:
        latest_utc = _ensure_utc(latest_validated_at)
        if validated_at <= latest_utc:
            validated_at = latest_utc + timedelta(microseconds=1)
    run_row = ValidationRunRow(
        id=run_id,
        company_id=outcome.report.company_id,
        passed=outcome.report.passed,
        flags_count=len(outcome.report.flags),
        report_json=report_dict,
        validated_at=validated_at,
    )
    db.add(run_row)
    db.flush()

    if outcome.record_statuses:
        # One bulk upsert keyed by the (record_type, record_id) unique
        # constraint, instead of one SELECT + insert/update per status (M18).
        status_values = [
            {
                "id": str(uuid4()),
                "run_id": run_id,
                "company_id": outcome.report.company_id,
                "record_type": entry.record_type,
                "record_id": entry.record_id,
                "is_valid": entry.is_valid,
                "flags_json": [dict(flag.model_dump(mode="json")) for flag in entry.flags],
                "validated_at": validated_at,
            }
            for entry in outcome.record_statuses
        ]
        upsert = dialect_insert(
            cast(Table, RecordValidationStatusRow.__table__),
            session_dialect_name(db),
        ).values(status_values)
        db.execute(
            upsert.on_conflict_do_update(
                index_elements=["record_type", "record_id"],
                set_={
                    "run_id": upsert.excluded.run_id,
                    "company_id": upsert.excluded.company_id,
                    "is_valid": upsert.excluded.is_valid,
                    "flags_json": upsert.excluded.flags_json,
                    "validated_at": upsert.excluded.validated_at,
                },
            )
        )

    db.commit()
    return run_row


def get_latest_validation_report(db: Session, company_id: str) -> DataQualityReport | None:
    """Return the latest persisted DataQualityReport for `company_id`, or None."""
    row = db.scalar(
        select(ValidationRunRow)
        .where(ValidationRunRow.company_id == company_id)
        .order_by(ValidationRunRow.validated_at.desc())
        .limit(1)
    )
    if row is None:
        return None
    return DataQualityReport.model_validate(row.report_json)


def get_record_validation_status(db: Session, record_type: str, record_id: str) -> bool:
    """Fail closed: return True only if an explicit passing validation status exists."""
    status = db.scalar(
        select(RecordValidationStatusRow.is_valid).where(
            RecordValidationStatusRow.record_type == record_type,
            RecordValidationStatusRow.record_id == record_id,
        )
    )
    return bool(status) if status is not None else False


def get_company_valid_statement_ids(db: Session, company_id: str) -> list[str]:
    """Return statement IDs explicitly marked valid for downstream consumers (M3+)."""
    rows: Sequence[str] = db.scalars(
        select(RecordValidationStatusRow.record_id).where(
            RecordValidationStatusRow.company_id == company_id,
            RecordValidationStatusRow.record_type == "statement",
            RecordValidationStatusRow.is_valid.is_(True),
        )
    ).all()
    return [str(rid) for rid in rows]


def get_company_valid_price_bar_ids(db: Session, company_id: str) -> list[str]:
    """Return price bar IDs explicitly marked valid for downstream consumers (M3+)."""
    rows: Sequence[str] = db.scalars(
        select(RecordValidationStatusRow.record_id).where(
            RecordValidationStatusRow.company_id == company_id,
            RecordValidationStatusRow.record_type == "price_bar",
            RecordValidationStatusRow.is_valid.is_(True),
        )
    ).all()
    return [str(rid) for rid in rows]


def find_company_by_ticker(db: Session, ticker: str) -> Company | None:
    """The stored company whose external ticker matches, or None.

    Exact match on `external_ids["ticker"]` (case-insensitive on the
    stored value via upper-casing both sides in Python over the JSON
    extraction, which SQLite and Postgres both support through
    SQLAlchemy). Ambiguity fails closed: two stored companies with the
    same ticker return None rather than a guessed company.
    """
    wanted = ticker.strip().upper()
    if not wanted:
        return None
    stmt = select(CompanyRow).where(
        func.upper(CompanyRow.external_ids["ticker"].as_string()) == wanted
    )
    rows = db.scalars(stmt).all()
    if len(rows) != 1:
        return None
    row = rows[0]
    return Company(
        company_id=row.id,
        name=row.name,
        sector=row.sector,
        market_code=row.market_code,
        fiscal_year_end_month=row.fiscal_year_end_month,
        external_ids=dict(row.external_ids),
    )


def company_exists(db: Session, company_id: str) -> Company | None:
    """Verify company presence cleanly."""
    row = db.get(CompanyRow, company_id)
    if row is None:
        return None
    return Company(
        company_id=row.id,
        name=row.name,
        sector=row.sector,
        market_code=row.market_code,
        fiscal_year_end_month=row.fiscal_year_end_month,
        external_ids=dict(row.external_ids),
    )
