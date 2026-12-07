"""M2 validation database repository: read canonical rows and persist D1 outcomes."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.contracts.canonical import Company, DataQualityReport, Instrument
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


@dataclass(frozen=True)
class LoadedCompanyBundle:
    """Raw canonical payloads loaded from DB for 3-tier M2 validation."""

    company_payload: dict[str, object]
    market_codes: set[str]
    market_currency: str | None
    exchange_to_market: dict[str, str]
    instruments: tuple[Instrument, ...]
    statement_payloads: tuple[dict[str, object], ...]
    statement_record_ids: dict[int, str]
    price_bar_payloads: tuple[dict[str, object], ...]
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

    markets = list(db.scalars(select(MarketRow)).all())
    market_codes = {m.code for m in markets}
    market_currency = next(
        (m.currency for m in markets if m.code == company_row.market_code),
        None,
    )

    exchanges = list(db.scalars(select(ExchangeRow)).all())
    exchange_to_market = {ex.mic: ex.market_code for ex in exchanges}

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

    stmt_rows = list(
        db.scalars(
            select(FinancialStatementRow)
            .where(FinancialStatementRow.company_id == company_id)
            .order_by(
                FinancialStatementRow.period_end.asc(),
                FinancialStatementRow.filed_at.asc(),
                FinancialStatementRow.created_at.asc(),
                FinancialStatementRow.id.asc(),
            )
        ).all()
    )
    stmt_payloads: list[dict[str, object]] = []
    stmt_record_ids: dict[int, str] = {}
    for idx, stmt in enumerate(stmt_rows):
        stmt_record_ids[idx] = stmt.id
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
            }
        )

    bar_rows = list(
        db.scalars(
            select(PriceBarRow)
            .where(PriceBarRow.company_id == company_id)
            .order_by(
                PriceBarRow.trade_date.asc(),
                PriceBarRow.created_at.asc(),
                PriceBarRow.id.asc(),
            )
        ).all()
    )
    bar_payloads: list[dict[str, object]] = []
    bar_record_ids: dict[int, str] = {}
    for idx, bar in enumerate(bar_rows):
        bar_record_ids[idx] = bar.id
        bar_payloads.append(
            {
                "instrument_id": bar.instrument_id,
                "company_id": bar.company_id,
                "trade_date": bar.trade_date,
                "currency": bar.currency,
                "open": Decimal(str(bar.open)),
                "high": Decimal(str(bar.high)),
                "low": Decimal(str(bar.low)),
                "close": Decimal(str(bar.close)),
                "volume": int(bar.volume),
                "provider": bar.provider,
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
    run_row = ValidationRunRow(
        id=run_id,
        company_id=outcome.report.company_id,
        passed=outcome.report.passed,
        flags_count=len(outcome.report.flags),
        report_json=report_dict,
        validated_at=_ensure_utc(outcome.validated_at),
    )
    db.add(run_row)
    db.flush()

    for entry in outcome.record_statuses:
        serialized_flags: list[dict[str, object]] = [
            dict(flag.model_dump(mode="json")) for flag in entry.flags
        ]
        existing = db.scalar(
            select(RecordValidationStatusRow).where(
                RecordValidationStatusRow.record_type == entry.record_type,
                RecordValidationStatusRow.record_id == entry.record_id,
            )
        )
        if existing is not None:
            existing.run_id = run_id
            existing.company_id = outcome.report.company_id
            existing.is_valid = entry.is_valid
            existing.flags_json = serialized_flags
            existing.validated_at = _ensure_utc(outcome.validated_at)
        else:
            db.add(
                RecordValidationStatusRow(
                    id=str(uuid4()),
                    run_id=run_id,
                    company_id=outcome.report.company_id,
                    record_type=entry.record_type,
                    record_id=entry.record_id,
                    is_valid=entry.is_valid,
                    flags_json=serialized_flags,
                    validated_at=_ensure_utc(outcome.validated_at),
                )
            )

    db.commit()
    return run_row


def get_latest_validation_report(db: Session, company_id: str) -> DataQualityReport | None:
    """Return the latest persisted DataQualityReport for `company_id`, or None."""
    row = db.scalar(
        select(ValidationRunRow)
        .where(ValidationRunRow.company_id == company_id)
        .order_by(ValidationRunRow.validated_at.desc(), ValidationRunRow.id.desc())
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
