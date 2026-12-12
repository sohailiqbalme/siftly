"""M1 idempotent persistence into Step 1 canonical tables via SQLAlchemy Core reflection.

Reflecting the canonical tables avoids duplicating Step 1 ORM models and respects
import-linter direction (m1 never imports m2_validation).
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Literal
from weakref import WeakKeyDictionary

import sqlalchemy as sa
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session

from app.contracts.canonical import Company, FinancialStatement, Instrument, PriceBar
from app.core.db import dialect_insert, session_dialect_name

_TABLE_CACHE: WeakKeyDictionary[Engine, dict[str, sa.Table]] = WeakKeyDictionary()
_CANONICAL_TABLE_NAMES = (
    "markets",
    "exchanges",
    "companies",
    "instruments",
    "financial_statements",
    "price_bars",
)
# Stored-company search cap, matching the 20-result EDGAR directory cap.
SEARCH_STORED_COMPANIES_LIMIT = 20

_FILING_TYPES: dict[str, Literal["10-K", "10-Q", "8-K", "annual", "quarterly"]] = {
    "10-K": "10-K",
    "10-Q": "10-Q",
    "8-K": "8-K",
    "annual": "annual",
    "quarterly": "quarterly",
}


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


def _statement_values(stmt: FinancialStatement) -> dict[str, object]:
    """Serialize one FinancialStatement into its canonical row values."""
    return {
        "id": stmt.statement_id,
        "company_id": stmt.company_id,
        "filing_type": stmt.filing_type,
        "period_end": stmt.period_end,
        "period_type": stmt.period_type,
        "currency": stmt.currency,
        "provider": stmt.provider,
        "filing_reference": stmt.filing_reference,
        "filed_at": _ensure_utc(stmt.filed_at),
        "items": {k: str(v) for k, v in stmt.items.items()},
        "created_at": _utc_now(),
    }


def _price_bar_values(bar: PriceBar, instrument_id: str) -> dict[str, object]:
    """Serialize one PriceBar into its canonical row values."""
    return {
        "id": f"{instrument_id}:{bar.trade_date.isoformat()}:{bar.provider}",
        "instrument_id": instrument_id,
        "company_id": bar.company_id,
        "trade_date": bar.trade_date,
        "currency": bar.currency,
        "open": bar.open,
        "high": bar.high,
        "low": bar.low,
        "close": bar.close,
        "volume": bar.volume,
        "provider": bar.provider,
        "created_at": _utc_now(),
    }


def prune_empty_8k_statements(db: Session, company_id: str) -> int:
    """Remove legacy empty 8-K rows (no XBRL items) stored before 8-K filtering.

    Emptiness is tested in SQL — an empty items object serialises to the
    two-character text '{}' on both SQLite and PostgreSQL — so the full
    items JSON of every 8-K row is never loaded into Python. Post-8e07a3b
    ingestion never stores empty 8-Ks, so this is almost always a no-op
    cheap id scan instead of a full payload re-scan.
    """
    statements = _get_tables(db)["financial_statements"]
    empty_ids = [
        row.id
        for row in db.execute(
            sa.select(statements.c.id).where(
                statements.c.company_id == company_id,
                statements.c.filing_type == "8-K",
                sa.func.length(sa.cast(statements.c["items"], sa.Text)) <= 2,
            )
        ).all()
    ]
    if not empty_ids:
        return 0
    db.execute(statements.delete().where(statements.c.id.in_(empty_ids)))
    return len(empty_ids)


def insert_statements_if_absent(
    db: Session, statements_to_insert: list[FinancialStatement]
) -> tuple[int, int]:
    """Bulk-insert statements, refreshing changed items and skipping identical duplicates."""
    if not statements_to_insert:
        return 0, 0
    statements = _get_tables(db)["financial_statements"]
    values_list = [_statement_values(stmt) for stmt in statements_to_insert]
    inserted_ids = set(
        db.execute(
            dialect_insert(statements, session_dialect_name(db))
            .values(values_list)
            .on_conflict_do_nothing()
            .returning(statements.c.id)
        )
        .scalars()
        .all()
    )
    refreshed = 0
    if len(inserted_ids) < len(values_list):
        company_ids = {str(v["company_id"]) for v in values_list}
        existing_rows = db.execute(
            sa.select(
                statements.c.id,
                statements.c.company_id,
                statements.c.filing_type,
                statements.c.period_end,
                statements.c.provider,
                statements.c["items"],
            ).where(statements.c.company_id.in_(company_ids))
        ).all()
        existing_by_key = {
            (row.company_id, row.filing_type, row.period_end, row.provider): row
            for row in existing_rows
        }
        changed: list[dict[str, object]] = []
        for val in values_list:
            if val["id"] in inserted_ids:
                continue
            key = (val["company_id"], val["filing_type"], val["period_end"], val["provider"])
            existing = existing_by_key.get(key)
            if existing is not None and dict(existing.items or {}) != val["items"]:
                changed.append(
                    {
                        "row_id": existing.id,
                        "items": val["items"],
                        "filing_reference": val["filing_reference"],
                        "filed_at": val["filed_at"],
                    }
                )
        if changed:
            # One bulk UPDATE for all changed rows (executemany over a
            # single statement), not one UPDATE per row in a Python loop.
            db.execute(
                statements.update()
                .where(statements.c.id == sa.bindparam("row_id"))
                .values(
                    items=sa.bindparam("upd_items"),
                    filing_reference=sa.bindparam("upd_filing_reference"),
                    filed_at=sa.bindparam("upd_filed_at"),
                ),
                [
                    {
                        "row_id": row["row_id"],
                        "upd_items": row["items"],
                        "upd_filing_reference": row["filing_reference"],
                        "upd_filed_at": row["filed_at"],
                    }
                    for row in changed
                ],
            )
            refreshed = len(changed)
    upserted = len(inserted_ids) + refreshed
    return upserted, len(statements_to_insert) - upserted


def insert_price_bars_if_absent(
    db: Session, bars: list[PriceBar], instrument_id: str
) -> tuple[int, int]:
    """Bulk-insert price bars, skipping duplicates. Returns (inserted, skipped)."""
    if not bars:
        return 0, 0
    price_bars = _get_tables(db)["price_bars"]
    inserted = (
        db.execute(
            dialect_insert(price_bars, session_dialect_name(db))
            .values([_price_bar_values(bar, instrument_id) for bar in bars])
            .on_conflict_do_nothing()
            .returning(price_bars.c.id)
        )
        .scalars()
        .all()
    )
    return len(inserted), len(bars) - len(inserted)


def search_stored_companies(db: Session, query: str) -> list[Company]:
    """Search locally stored companies by name or ticker (at most 20 matches).

    The ticker match is an EXISTS subquery, not a join: a join would return
    one row per matching instrument and need DISTINCT to dedupe, and
    DISTINCT over the selected JSON column (companies.external_ids) has no
    equality operator in PostgreSQL, so it crashes with
    UndefinedFunction. The subquery returns each company once, on any
    backend, with no DISTINCT.
    """
    companies = _get_tables(db)["companies"]
    instruments = _get_tables(db)["instruments"]
    escaped = query.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    pattern = f"%{escaped}%"
    stmt = (
        sa.select(companies)
        .where(
            sa.or_(
                companies.c.name.ilike(pattern, escape="\\"),
                sa.exists(
                    sa.select(instruments.c.id).where(
                        instruments.c.company_id == companies.c.id,
                        instruments.c.ticker.ilike(pattern, escape="\\"),
                    )
                ),
            )
        )
        .order_by(companies.c.name.asc())
        .limit(SEARCH_STORED_COMPANIES_LIMIT)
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
        filing_type = _FILING_TYPES.get(raw_ft)
        if filing_type is None:
            raise ValueError(f"Unknown filing_type stored for statement {row['id']!r}: {raw_ft!r}")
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
            else _ensure_utc(datetime.fromisoformat(str(filed_at_val)))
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


@dataclass(frozen=True)
class LatestPriceBar:
    """Latest stored price bar for a company, with its instrument ticker."""

    bar: PriceBar
    ticker: str | None


def get_latest_price_bar(db: Session, company_id: str) -> LatestPriceBar | None:
    """Return the most recent stored PriceBar for `company_id`, or None.

    Ordered by trade_date (then insertion time) descending so the latest
    completed close wins even when several providers stored the same date.
    """
    tables = _get_tables(db)
    price_bars = tables["price_bars"]
    instruments = tables["instruments"]
    row = (
        db.execute(
            sa.select(price_bars, instruments.c.ticker.label("instrument_ticker"))
            .outerjoin(instruments, instruments.c.id == price_bars.c.instrument_id)
            .where(price_bars.c.company_id == company_id)
            .order_by(price_bars.c.trade_date.desc(), price_bars.c.created_at.desc())
            .limit(1)
        )
        .mappings()
        .first()
    )
    if row is None:
        return None
    trade_date_val = row["trade_date"]
    bar = PriceBar(
        instrument_id=str(row["instrument_id"]),
        company_id=str(row["company_id"]),
        trade_date=(
            trade_date_val
            if isinstance(trade_date_val, date)
            else date.fromisoformat(str(trade_date_val))
        ),
        currency=str(row["currency"]),
        open=Decimal(str(row["open"])),
        high=Decimal(str(row["high"])),
        low=Decimal(str(row["low"])),
        close=Decimal(str(row["close"])),
        volume=int(row["volume"]),
        provider=str(row["provider"]),
    )
    ticker = row["instrument_ticker"]
    return LatestPriceBar(bar=bar, ticker=str(ticker) if ticker is not None else None)
