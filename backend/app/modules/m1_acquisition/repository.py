"""M1 idempotent persistence into Step 1 canonical tables via SQLAlchemy Core reflection.

Reflecting the canonical tables avoids duplicating Step 1 ORM models and respects
import-linter direction (m1 never imports m2_validation).
"""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Literal
from weakref import WeakKeyDictionary

import sqlalchemy as sa
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session

from app.contracts.canonical import Company, FinancialStatement, Instrument, PriceBar

_TABLE_CACHE: WeakKeyDictionary[Engine, dict[str, sa.Table]] = WeakKeyDictionary()
_CANONICAL_TABLE_NAMES = (
    "markets",
    "exchanges",
    "companies",
    "instruments",
    "financial_statements",
    "price_bars",
)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _get_tables(db: Session) -> dict[str, sa.Table]:
    bind = db.get_bind()
    engine = bind.engine if isinstance(bind, Connection) else bind
    cached = _TABLE_CACHE.get(engine)
    if cached is not None:
        return cached
    metadata = sa.MetaData()
    tables = {
        name: sa.Table(name, metadata, autoload_with=engine) for name in _CANONICAL_TABLE_NAMES
    }
    _TABLE_CACHE[engine] = tables
    return tables


def ensure_market_and_exchange(
    db: Session,
    *,
    market_code: str,
    market_name: str,
    currency: str,
    exchange_mic: str,
    exchange_name: str,
) -> None:
    """Idempotently ensure Market and Exchange rows exist."""
    tables = _get_tables(db)
    markets = tables["markets"]
    exchanges = tables["exchanges"]
    now = _utc_now()

    existing_market = db.execute(
        sa.select(markets.c.code).where(markets.c.code == market_code)
    ).first()
    if existing_market is None:
        db.execute(
            markets.insert().values(
                code=market_code,
                name=market_name,
                currency=currency,
                created_at=now,
            )
        )

    existing_exchange = db.execute(
        sa.select(exchanges.c.mic).where(exchanges.c.mic == exchange_mic)
    ).first()
    if existing_exchange is None:
        db.execute(
            exchanges.insert().values(
                mic=exchange_mic,
                name=exchange_name,
                market_code=market_code,
                created_at=now,
            )
        )


def upsert_company(db: Session, company: Company) -> None:
    """Idempotently store or update canonical Company metadata."""
    companies = _get_tables(db)["companies"]
    existing = db.execute(
        sa.select(companies.c.id).where(companies.c.id == company.company_id)
    ).first()
    if existing is None:
        db.execute(
            companies.insert().values(
                id=company.company_id,
                name=company.name,
                sector=company.sector,
                market_code=company.market_code,
                fiscal_year_end_month=company.fiscal_year_end_month,
                external_ids=dict(company.external_ids),
                created_at=_utc_now(),
            )
        )
    else:
        db.execute(
            companies.update()
            .where(companies.c.id == company.company_id)
            .values(
                name=company.name,
                sector=company.sector,
                fiscal_year_end_month=company.fiscal_year_end_month,
                external_ids=dict(company.external_ids),
            )
        )


def upsert_instrument(db: Session, instrument: Instrument) -> str:
    """Idempotently store Instrument by unique (ticker, exchange_mic). Returns instrument_id."""
    instruments = _get_tables(db)["instruments"]
    existing = db.execute(
        sa.select(instruments.c.id).where(
            instruments.c.ticker == instrument.ticker,
            instruments.c.exchange_mic == instrument.exchange_mic,
        )
    ).first()
    if existing is not None:
        return str(existing.id)
    db.execute(
        instruments.insert().values(
            id=instrument.instrument_id,
            company_id=instrument.company_id,
            ticker=instrument.ticker,
            exchange_mic=instrument.exchange_mic,
            currency=instrument.currency,
            created_at=_utc_now(),
        )
    )
    return instrument.instrument_id


def insert_statement_if_absent(db: Session, stmt: FinancialStatement) -> bool:
    """Insert FinancialStatement only if (company_id, filing_type, period_end, provider) absent."""
    statements = _get_tables(db)["financial_statements"]
    existing = db.execute(
        sa.select(statements.c.id).where(
            statements.c.company_id == stmt.company_id,
            statements.c.filing_type == stmt.filing_type,
            statements.c.period_end == stmt.period_end,
            statements.c.provider == stmt.provider,
        )
    ).first()
    if existing is not None:
        return False

    serialized_items = {k: str(v) for k, v in stmt.items.items()}
    db.execute(
        statements.insert().values(
            id=stmt.statement_id,
            company_id=stmt.company_id,
            filing_type=stmt.filing_type,
            period_end=stmt.period_end,
            period_type=stmt.period_type,
            currency=stmt.currency,
            provider=stmt.provider,
            filing_reference=stmt.filing_reference,
            filed_at=_ensure_utc(stmt.filed_at),
            items=serialized_items,
            created_at=_utc_now(),
        )
    )
    return True


def insert_price_bar_if_absent(db: Session, bar: PriceBar, instrument_id: str) -> bool:
    """Insert PriceBar only if (instrument_id, trade_date, provider) absent."""
    price_bars = _get_tables(db)["price_bars"]
    existing = db.execute(
        sa.select(price_bars.c.id).where(
            price_bars.c.instrument_id == instrument_id,
            price_bars.c.trade_date == bar.trade_date,
            price_bars.c.provider == bar.provider,
        )
    ).first()
    if existing is not None:
        return False

    db.execute(
        price_bars.insert().values(
            id=f"{instrument_id}:{bar.trade_date.isoformat()}:{bar.provider}",
            instrument_id=instrument_id,
            company_id=bar.company_id,
            trade_date=bar.trade_date,
            currency=bar.currency,
            open=bar.open,
            high=bar.high,
            low=bar.low,
            close=bar.close,
            volume=bar.volume,
            provider=bar.provider,
            created_at=_utc_now(),
        )
    )
    return True


def search_stored_companies(db: Session, query: str) -> list[Company]:
    """Search locally stored companies by name or ticker."""
    companies = _get_tables(db)["companies"]
    instruments = _get_tables(db)["instruments"]
    pattern = f"%{query.strip()}%"
    stmt = (
        sa.select(companies)
        .outerjoin(instruments, companies.c.id == instruments.c.company_id)
        .where(
            sa.or_(
                companies.c.name.ilike(pattern),
                instruments.c.ticker.ilike(pattern),
            )
        )
        .distinct()
        .order_by(companies.c.name.asc())
    )
    rows = db.execute(stmt).mappings().all()
    return [
        Company(
            company_id=str(row["id"]),
            name=str(row["name"]),
            sector=str(row["sector"]),
            market_code=str(row["market_code"]),
            fiscal_year_end_month=int(row["fiscal_year_end_month"]),
            external_ids=dict(row["external_ids"]),
        )
        for row in rows
    ]


def list_statements_for_company(db: Session, company_id: str) -> list[FinancialStatement]:
    """Return canonical FinancialStatement contracts stored for `company_id`."""
    statements = _get_tables(db)["financial_statements"]
    rows = (
        db.execute(
            sa.select(statements)
            .where(statements.c.company_id == company_id)
            .order_by(statements.c.period_end.desc())
        )
        .mappings()
        .all()
    )
    results: list[FinancialStatement] = []
    for row in rows:
        raw_ft = str(row["filing_type"])
        filing_type: Literal["10-K", "10-Q", "8-K", "annual", "quarterly"] = (
            "10-K"
            if raw_ft == "10-K"
            else ("10-Q" if raw_ft == "10-Q" else ("8-K" if raw_ft == "8-K" else "annual"))
        )
        period_type: Literal["annual", "quarterly"] = (
            "annual" if str(row["period_type"]) == "annual" else "quarterly"
        )
        raw_items = row["items"]
        decimal_items: dict[str, Decimal] = (
            {str(k): Decimal(str(v)) for k, v in raw_items.items()}
            if isinstance(raw_items, dict)
            else {}
        )
        period_end_val = row["period_end"]
        period_end_date = (
            period_end_val
            if isinstance(period_end_val, date)
            else date.fromisoformat(str(period_end_val))
        )
        filed_at_val = row["filed_at"]
        filed_at_dt = (
            _ensure_utc(filed_at_val)
            if isinstance(filed_at_val, datetime)
            else datetime.fromisoformat(str(filed_at_val)).replace(tzinfo=UTC)
        )
        results.append(
            FinancialStatement(
                statement_id=str(row["id"]),
                company_id=str(row["company_id"]),
                filing_type=filing_type,
                period_end=period_end_date,
                period_type=period_type,
                currency=str(row["currency"]),
                provider=str(row["provider"]),
                filing_reference=str(row["filing_reference"]),
                filed_at=filed_at_dt,
                items=decimal_items,
            )
        )
    return results
