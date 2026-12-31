"""M2 validation public Python facade. Other modules import only this file."""

from collections.abc import Mapping
from datetime import date, datetime

from sqlalchemy.orm import Session

from app.contracts.canonical import (
    Company,
    DataQualityReport,
    FinancialStatement,
    Instrument,
    MarketDataSource,
    PriceBar,
)
from app.core.statement_lineage import select_latest_statement_versions
from app.modules.m2_validation import repository
from app.modules.m2_validation.domain.errors import ValidationDomainError
from app.modules.m2_validation.domain.immutability import ImmutabilityError
from app.modules.m2_validation.domain.rules_shape import (
    rule_val_002_statement_shape,
    rule_val_003_price_bar_shape,
)
from app.modules.m2_validation.domain.validation_engine import (
    validate_company_bundle,
    validate_single_price_bar,
    validate_single_statement,
)
from app.modules.m2_validation.repository import LoadedCompanyBundle


def load_company_bundle(db: Session, company_id: str) -> LoadedCompanyBundle:
    """Load the canonical bundle for `company_id` or raise 404.

    Downstream modules load the bundle once and pass it to
    `list_valid_statements` / `list_valid_price_bars` so one company costs
    one bundle load, not one per list call (M02).
    """
    loaded = repository.load_company_bundle(db, company_id)
    if loaded is None:
        raise ValidationDomainError("not_found", 404)
    return loaded


def validate_company(
    db: Session,
    company_id: str,
    *,
    reference_date: date | None = None,
    persist: bool = True,
) -> DataQualityReport:
    """Validate all canonical records stored for `company_id` and persist D1 outcome."""
    loaded = load_company_bundle(db, company_id)

    outcome = validate_company_bundle(
        company=loaded.company_payload,
        instruments=loaded.instruments,
        statements=loaded.statement_payloads,
        price_bars=loaded.price_bar_payloads,
        market_codes=loaded.market_codes,
        exchange_to_market=loaded.exchange_to_market,
        market_currency=loaded.market_currency,
        statement_record_ids=loaded.statement_record_ids,
        price_bar_record_ids=loaded.price_bar_record_ids,
        reference_date=reference_date,
    )
    if persist:
        repository.save_validation_outcome(db, outcome)
    return outcome.report


def validate_statement(
    statement: FinancialStatement | Mapping[str, object],
    *,
    company: Company | None = None,
    market_currency: str | None = None,
    reference_date: date | None = None,
) -> DataQualityReport:
    """Validate one FinancialStatement contract or raw mapping."""
    return validate_single_statement(
        statement,
        company=company,
        market_currency=market_currency,
        reference_date=reference_date,
    )


def validate_price_bar(
    price_bar: PriceBar | Mapping[str, object],
    *,
    instrument: Instrument | None = None,
    reference_date: date | None = None,
) -> DataQualityReport:
    """Validate one PriceBar contract or raw mapping."""
    return validate_single_price_bar(
        price_bar,
        instrument=instrument,
        reference_date=reference_date,
    )


def validate_all(
    db: Session,
    *,
    reference_date: date | None = None,
    persist: bool = True,
) -> list[DataQualityReport]:
    """Validate every canonical company in storage and return each DataQualityReport."""
    company_ids = repository.list_all_company_ids(db)
    return [
        validate_company(db, company_id, reference_date=reference_date, persist=persist)
        for company_id in company_ids
    ]


def get_latest_report(db: Session, company_id: str) -> DataQualityReport:
    """Return the latest stored DataQualityReport for `company_id` or raise 404."""
    report = repository.get_latest_validation_report(db, company_id)
    if report is None:
        raise ValidationDomainError("not_found", 404)
    return report


def get_company(db: Session, company_id: str) -> Company:
    """Return the canonical Company for `company_id` or raise 404 (M3 read path)."""
    company = repository.company_exists(db, company_id)
    if company is None:
        raise ValidationDomainError("not_found", 404)
    return company


def find_company_by_ticker(db: Session, ticker: str) -> Company | None:
    """Stored company for an exact ticker, or None (never a guess).

    Used by the assistant when a question names a company: the named
    company resolves to its stored record before selected context is
    used, and an unstored or ambiguous ticker stays not available.
    """
    return repository.find_company_by_ticker(db, ticker)


def list_valid_statements(
    db: Session,
    company_id: str,
    *,
    bundle: LoadedCompanyBundle | None = None,
    cutoff: datetime | None = None,
) -> list[FinancialStatement]:
    """Return only statements explicitly marked valid for `company_id`, oldest first.

    Downstream modules (M3 first) must use this, never raw stored rows: a statement
    with no passing validation status is refused here and never reaches a formula.
    Pass a bundle loaded once via `load_company_bundle` to share it with the
    matching `list_valid_price_bars` call; when omitted the bundle is loaded here.

    Restatements/amendments are versioned rows: only the latest valid
    version per lineage is returned. ``cutoff`` bounds selection to
    versions filed at or before that moment (no future leakage into a
    historical view); superseded versions remain stored for audit.
    """
    loaded = bundle if bundle is not None else load_company_bundle(db, company_id)
    valid_ids = set(repository.get_company_valid_statement_ids(db, company_id))
    valid: list[FinancialStatement] = []
    for idx, payload in enumerate(loaded.statement_payloads):
        record_id = loaded.statement_record_ids[idx]
        if record_id not in valid_ids:
            continue
        parsed, _flags = rule_val_002_statement_shape(payload, label=record_id)
        if parsed is not None:
            valid.append(parsed)
    selected = select_latest_statement_versions(valid, cutoff=cutoff)
    selected.sort(key=lambda stmt: (stmt.period_end, stmt.filed_at, stmt.statement_id))
    return selected


def list_valid_price_bars(
    db: Session,
    company_id: str,
    *,
    bundle: LoadedCompanyBundle | None = None,
) -> list[PriceBar]:
    """Return only price bars explicitly marked valid for `company_id`, oldest first.

    Pass a bundle loaded once via `load_company_bundle` to share it with the
    matching `list_valid_statements` call; when omitted the bundle is loaded here.
    """
    loaded = bundle if bundle is not None else load_company_bundle(db, company_id)
    valid_ids = set(repository.get_company_valid_price_bar_ids(db, company_id))
    valid: list[PriceBar] = []
    for idx, payload in enumerate(loaded.price_bar_payloads):
        record_id = loaded.price_bar_record_ids[idx]
        if record_id not in valid_ids:
            continue
        parsed, _flags = rule_val_003_price_bar_shape(payload, label=record_id)
        if parsed is not None:
            valid.append(parsed)
    valid.sort(key=lambda bar: (bar.trade_date, bar.instrument_id))
    return valid


def is_record_valid(db: Session, record_type: str, record_id: str) -> bool:
    """Fail-closed check returning True only when a record has an explicit passing status."""
    return repository.get_record_validation_status(db, record_type, record_id)


def list_valid_statement_ids(db: Session, company_id: str) -> list[str]:
    """Return statement IDs explicitly marked valid for `company_id`."""
    return repository.get_company_valid_statement_ids(db, company_id)


__all__ = [
    "ImmutabilityError",
    "LoadedCompanyBundle",
    "MarketDataSource",
    "ValidationDomainError",
    "find_company_by_ticker",
    "get_company",
    "get_latest_report",
    "is_record_valid",
    "list_valid_price_bars",
    "list_valid_statement_ids",
    "list_valid_statements",
    "load_company_bundle",
    "validate_all",
    "validate_company",
    "validate_price_bar",
    "validate_statement",
]
