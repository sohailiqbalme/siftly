"""M1 idempotent persistence into Step 1 canonical tables via SQLAlchemy Core reflection.

Reflecting the canonical tables avoids duplicating Step 1 ORM models and respects
import-linter direction (m1 never imports m2_validation). The M2
``record_validation_statuses`` table is reflected the same way so the
latest-price read can require a passing validation outcome without
importing M2 code.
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
_OPTIONAL_TABLE_NAMES = ("record_validation_statuses",)
# Test-only bars must never be served as a company's latest price.
EXCLUDED_LATEST_PROVIDERS = ("FAKE_TEST_PROVIDER",)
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
    existing = set(sa.inspect(engine).get_table_names())
    for name in _OPTIONAL_TABLE_NAMES:
        if name in existing:
            tables[name] = sa.Table(name, metadata, autoload_with=engine)
    _TABLE_CACHE[engine] = tables
    return tables


def ensure_market(
    db: Session,
    *,
    market_code: str,
    market_name: str,
    currency: str,
) -> None:
    """Idempotently ensure the Market row exists (no exchange assumed)."""
    markets = _get_tables(db)["markets"]
    existing_market = db.execute(
        sa.select(markets.c.code).where(markets.c.code == market_code)
    ).first()
    if existing_market is None:
        db.execute(
            markets.insert().values(
                code=market_code,
                name=market_name,
                currency=currency,
                created_at=_utc_now(),
            )
        )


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
    ensure_market(db, market_code=market_code, market_name=market_name, currency=currency)
    exchanges = _get_tables(db)["exchanges"]
    existing_exchange = db.execute(
        sa.select(exchanges.c.mic).where(exchanges.c.mic == exchange_mic)
    ).first()
    if existing_exchange is None:
        db.execute(
            exchanges.insert().values(
                mic=exchange_mic,
                name=exchange_name,
                market_code=market_code,
                created_at=_utc_now(),
            )
        )


def get_stored_instrument(db: Session, *, company_id: str, ticker: str) -> Instrument | None:
    """Stored instrument for this company+ticker, or None when never stored.

    Ingest uses this to resolve the listing MIC on re-ingest when the
    request and the filing directory do not state it — a previously
    verified identity, never an assumed default.
    """
    instruments = _get_tables(db)["instruments"]
    row = db.execute(
        sa.select(
            instruments.c.id,
            instruments.c.company_id,
            instruments.c.ticker,
            instruments.c.exchange_mic,
            instruments.c.currency,
        ).where(
            instruments.c.company_id == company_id,
            instruments.c.ticker == ticker.strip().upper(),
        )
    ).first()
    if row is None:
        return None
    return Instrument(
        instrument_id=str(row.id),
        company_id=str(row.company_id),
        ticker=str(row.ticker),
        exchange_mic=str(row.exchange_mic),
        currency=str(row.currency),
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


def _statement_values(
    stmt: FinancialStatement, columns: set[str] | None = None
) -> dict[str, object]:
    """Serialize one FinancialStatement into its canonical row values.

    ``item_sources`` (migration 0007) is written only when the reflected
    table has the column, so a pre-migration database still ingests.
    """
    values: dict[str, object] = {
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
    if columns is None or "item_sources" in columns:
        values["item_sources"] = dict(stmt.item_sources)
    return values


def _price_bar_values(
    bar: PriceBar, instrument_id: str, columns: set[str] | None = None
) -> dict[str, object]:
    """Serialize one PriceBar into its canonical row values.

    Provenance columns (adjustment / retrieved_at / version, migration
    0006) are written only when the reflected table has them, so a
    pre-migration database still ingests instead of crashing.
    """
    values: dict[str, object] = {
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
    if columns is None or "adjustment" in columns:
        values["adjustment"] = bar.adjustment
    if columns is None or "retrieved_at" in columns:
        values["retrieved_at"] = (
            _ensure_utc(bar.retrieved_at) if bar.retrieved_at is not None else _utc_now()
        )
    if columns is None or "version" in columns:
        values["version"] = 1
    return values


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
    has_sources = "item_sources" in statements.c
    values_list = [
        _statement_values(stmt, set(statements.c.keys())) for stmt in statements_to_insert
    ]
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
        select_columns = [
            statements.c.id,
            statements.c.company_id,
            statements.c.filing_type,
            statements.c.period_end,
            statements.c.provider,
            statements.c["items"],
        ]
        if has_sources:
            select_columns.append(statements.c["item_sources"])
        existing_rows = db.execute(
            sa.select(*select_columns).where(statements.c.company_id.in_(company_ids))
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
            if existing is None:
                continue
            items_changed = dict(existing.items or {}) != val["items"]
            sources_changed = has_sources and dict(
                getattr(existing, "item_sources", None) or {}
            ) != val.get("item_sources", {})
            if items_changed or sources_changed:
                changed.append(
                    {
                        "row_id": existing.id,
                        "items": val["items"],
                        "item_sources": val.get("item_sources", {}),
                        "filing_reference": val["filing_reference"],
                        "filed_at": val["filed_at"],
                    }
                )
        if changed:
            # One bulk UPDATE for all changed rows (executemany over a
            # single statement), not one UPDATE per row in a Python loop.
            update_values: dict[str, object] = {
                "items": sa.bindparam("upd_items"),
                "filing_reference": sa.bindparam("upd_filing_reference"),
                "filed_at": sa.bindparam("upd_filed_at"),
            }
            if has_sources:
                update_values["item_sources"] = sa.bindparam("upd_item_sources")
            db.execute(
                statements.update()
                .where(statements.c.id == sa.bindparam("row_id"))
                .values(**update_values),
                [
                    {
                        "row_id": row["row_id"],
                        "upd_items": row["items"],
                        "upd_item_sources": row["item_sources"],
                        "upd_filing_reference": row["filing_reference"],
                        "upd_filed_at": row["filed_at"],
                    }
                    for row in changed
                ],
            )
            refreshed = len(changed)
    upserted = len(inserted_ids) + refreshed
    return upserted, len(statements_to_insert) - upserted


def _bar_row_changed(row: object, values: dict[str, object]) -> bool:
    """True when a stored bar differs from the freshly fetched values."""
    for key in ("currency", "open", "high", "low", "close", "volume", "adjustment"):
        if key not in values:
            continue
        stored = getattr(row, key, None)
        fresh = values[key]
        if isinstance(fresh, Decimal):
            if stored is None or Decimal(str(stored)) != fresh:
                return True
        elif stored != fresh:
            return True
    return False


def upsert_price_bars(db: Session, bars: list[PriceBar], instrument_id: str) -> tuple[int, int]:
    """Insert new bars and apply provider corrections to stored ones.

    Returns (inserted_or_corrected, unchanged). A correction updates OHLCV /
    currency / adjustment in place, bumps ``version``, stamps
    ``retrieved_at`` with the fetch time, and drops any prior M2 validation
    status for that bar so it is not served as validated until revalidated.
    Identical re-fetches are skipped (no version churn).
    """
    if not bars:
        return 0, 0
    tables = _get_tables(db)
    price_bars = tables["price_bars"]
    columns = set(price_bars.c.keys())
    values_list = [_price_bar_values(bar, instrument_id, columns) for bar in bars]
    # Dedupe within the batch by row id (last wins; adapters already reject
    # conflicting duplicates, this guards direct callers).
    by_id: dict[str, dict[str, object]] = {str(v["id"]): v for v in values_list}
    values_list = list(by_id.values())

    existing_rows = db.execute(sa.select(price_bars).where(price_bars.c.id.in_(list(by_id)))).all()
    existing_by_id = {str(row.id): row for row in existing_rows}

    new_values: list[dict[str, object]] = []
    corrections: list[dict[str, object]] = []
    unchanged = 0
    for values in values_list:
        row = existing_by_id.get(str(values["id"]))
        if row is None:
            new_values.append(values)
        elif _bar_row_changed(row, values):
            correction = dict(values)
            correction.pop("created_at", None)  # first-stored time is kept
            if "version" in columns:
                correction["version"] = int(getattr(row, "version", 1) or 1) + 1
            corrections.append(correction)
        else:
            unchanged += 1

    inserted = 0
    if new_values:
        inserted = len(
            db.execute(
                dialect_insert(price_bars, session_dialect_name(db))
                .values(new_values)
                .on_conflict_do_nothing()
                .returning(price_bars.c.id)
            )
            .scalars()
            .all()
        )
    if corrections:
        update_values: dict[str, object] = {
            "currency": sa.bindparam("upd_currency"),
            "open": sa.bindparam("upd_open"),
            "high": sa.bindparam("upd_high"),
            "low": sa.bindparam("upd_low"),
            "close": sa.bindparam("upd_close"),
            "volume": sa.bindparam("upd_volume"),
        }
        if "adjustment" in columns:
            update_values["adjustment"] = sa.bindparam("upd_adjustment")
        if "retrieved_at" in columns:
            update_values["retrieved_at"] = sa.bindparam("upd_retrieved_at")
        if "version" in columns:
            update_values["version"] = sa.bindparam("upd_version")
        db.execute(
            price_bars.update()
            .where(price_bars.c.id == sa.bindparam("row_id"))
            .values(**update_values),
            [
                {
                    "row_id": v["id"],
                    "upd_currency": v["currency"],
                    "upd_open": v["open"],
                    "upd_high": v["high"],
                    "upd_low": v["low"],
                    "upd_close": v["close"],
                    "upd_volume": v["volume"],
                    "upd_adjustment": v.get("adjustment"),
                    "upd_retrieved_at": v.get("retrieved_at"),
                    "upd_version": v.get("version", 1),
                }
                for v in corrections
            ],
        )
        statuses = tables.get("record_validation_statuses")
        if statuses is not None:
            db.execute(
                statuses.delete().where(
                    statuses.c.record_type == "price_bar",
                    statuses.c.record_id.in_([str(v["id"]) for v in corrections]),
                )
            )
    return inserted + len(corrections), unchanged


def insert_price_bars_if_absent(
    db: Session, bars: list[PriceBar], instrument_id: str
) -> tuple[int, int]:
    """Backwards-compatible name; semantics are now upsert-with-corrections."""
    return upsert_price_bars(db, bars, instrument_id)


def get_latest_stored_trade_date(
    db: Session, *, ticker: str, exchange_mic: str, provider: str
) -> date | None:
    """Latest stored trade date for one instrument+provider (incremental fetch)."""
    tables = _get_tables(db)
    price_bars = tables["price_bars"]
    instruments = tables["instruments"]
    value = db.execute(
        sa.select(sa.func.max(price_bars.c.trade_date))
        .join(instruments, instruments.c.id == price_bars.c.instrument_id)
        .where(
            instruments.c.ticker == ticker.strip().upper(),
            instruments.c.exchange_mic == exchange_mic.strip().upper(),
            price_bars.c.provider == provider,
        )
    ).scalar()
    if value is None:
        return None
    return value if isinstance(value, date) else date.fromisoformat(str(value))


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
                item_sources=(
                    {str(k): str(v) for k, v in row["item_sources"].items()}
                    if "item_sources" in row and isinstance(row["item_sources"], dict)
                    else {}
                ),
            )
        )
    return results


@dataclass(frozen=True)
class LatestPriceBar:
    """Latest validated price bar for a company, with listing identity."""

    bar: PriceBar
    ticker: str | None
    exchange_mic: str | None = None
    market_code: str | None = None
    retrieved_at: datetime | None = None


def get_latest_price_bar(
    db: Session,
    company_id: str,
    *,
    reference_date: date | None = None,
    provider_precedence: tuple[str, ...] = ("twelve_data", "massive"),
    ticker: str | None = None,
    instrument_id: str | None = None,
) -> LatestPriceBar | None:
    """Return the latest validated PriceBar for `company_id`, or None.

    Only bars with a passing M2 validation outcome
    (``record_validation_statuses`` is_valid) are served; unvalidated,
    invalid, fake-provider, future, zero-priced, OHLC-inconsistent, and
    currency-mismatched bars are excluded. Ordering is deterministic:
    trade_date desc, then configured provider precedence, then latest
    retrieval, then row id. ``reference_date`` caps trade_date (completed
    sessions only); ``ticker``/``instrument_id`` scope to one instrument.
    """
    tables = _get_tables(db)
    price_bars = tables["price_bars"]
    instruments = tables["instruments"]
    exchanges = tables["exchanges"]
    statuses = tables.get("record_validation_statuses")
    if statuses is None:
        return None  # no validation outcomes exist: fail closed
    cap = reference_date if reference_date is not None else _utc_now().date()
    precedence_case = sa.case(
        *(
            (price_bars.c.provider == provider, rank)
            for rank, provider in enumerate(provider_precedence)
        ),
        else_=len(provider_precedence),
    )
    retrieved_col = (
        price_bars.c["retrieved_at"] if "retrieved_at" in price_bars.c else price_bars.c.created_at
    )
    stmt = (
        sa.select(
            price_bars,
            instruments.c.ticker.label("instrument_ticker"),
            instruments.c.exchange_mic.label("instrument_exchange_mic"),
            exchanges.c.market_code.label("exchange_market_code"),
        )
        .join(instruments, instruments.c.id == price_bars.c.instrument_id)
        .outerjoin(exchanges, exchanges.c.mic == instruments.c.exchange_mic)
        .join(
            statuses,
            sa.and_(
                statuses.c.record_type == "price_bar",
                statuses.c.record_id == price_bars.c.id,
                statuses.c.is_valid.is_(True),
            ),
        )
        .where(
            price_bars.c.company_id == company_id,
            instruments.c.company_id == company_id,
            price_bars.c.trade_date <= cap,
            price_bars.c.provider.not_in(EXCLUDED_LATEST_PROVIDERS),
            price_bars.c.currency == instruments.c.currency,
            price_bars.c.open > 0,
            price_bars.c.high > 0,
            price_bars.c.low > 0,
            price_bars.c.close > 0,
            price_bars.c.high >= price_bars.c.open,
            price_bars.c.high >= price_bars.c.close,
            price_bars.c.low <= price_bars.c.open,
            price_bars.c.low <= price_bars.c.close,
            price_bars.c.volume >= 0,
        )
        .order_by(
            price_bars.c.trade_date.desc(),
            precedence_case.asc(),
            retrieved_col.desc(),
            price_bars.c.created_at.desc(),
            price_bars.c.id.asc(),
        )
        .limit(1)
    )
    if ticker is not None:
        stmt = stmt.where(instruments.c.ticker == ticker.strip().upper())
    if instrument_id is not None:
        stmt = stmt.where(price_bars.c.instrument_id == instrument_id)
    row = db.execute(stmt).mappings().first()
    if row is None:
        return None
    trade_date_val = row["trade_date"]
    retrieved_val = row["retrieved_at"] if "retrieved_at" in row else None
    if retrieved_val is None:
        retrieved_val = row["created_at"]
    retrieved_at = (
        _ensure_utc(retrieved_val)
        if isinstance(retrieved_val, datetime)
        else _ensure_utc(datetime.fromisoformat(str(retrieved_val)))
        if retrieved_val is not None
        else None
    )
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
        adjustment=row["adjustment"] if "adjustment" in row else None,
        retrieved_at=retrieved_at,
        symbol=str(row["instrument_ticker"]) if row["instrument_ticker"] else None,
        exchange_mic=(
            str(row["instrument_exchange_mic"]) if row["instrument_exchange_mic"] else None
        ),
        market_code=str(row["exchange_market_code"]) if row["exchange_market_code"] else None,
    )
    ticker_value = row["instrument_ticker"]
    return LatestPriceBar(
        bar=bar,
        ticker=str(ticker_value) if ticker_value is not None else None,
        exchange_mic=bar.exchange_mic,
        market_code=bar.market_code,
        retrieved_at=retrieved_at,
    )
