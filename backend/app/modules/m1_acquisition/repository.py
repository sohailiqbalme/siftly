"""M1 idempotent persistence into Step 1 canonical tables via SQLAlchemy Core reflection.

Reflecting the canonical tables avoids duplicating Step 1 ORM models and respects
import-linter direction (m1 never imports m2_validation). The M2
``record_validation_statuses`` table is reflected the same way so the
latest-price read can require a passing validation outcome without
importing M2 code.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Literal, cast

import sqlalchemy as sa
from sqlalchemy.engine import Connection, CursorResult, RowMapping
from sqlalchemy.orm import Session

from app.contracts.canonical import (
    Company,
    FilingType,
    FinancialStatement,
    Instrument,
    ItemDuration,
    PriceBar,
    filing_family,
)
from app.core.db import allow_immutable_mutation, dialect_insert, session_dialect_name
from app.core.decimal_precision import validate_decimal_fits
from app.core.statement_lineage import select_latest_statement_versions

_CANONICAL_TABLE_NAMES = (
    "markets",
    "exchanges",
    "companies",
    "instruments",
    "financial_statements",
    "price_bars",
)
_OPTIONAL_TABLE_NAMES = ("record_validation_statuses", "price_bar_revisions")
# Test-only bars must never be served as a company's latest price.
EXCLUDED_LATEST_PROVIDERS = ("FAKE_TEST_PROVIDER",)
# Stored-company search cap, matching the 20-result EDGAR directory cap.
SEARCH_STORED_COMPANIES_LIMIT = 20

_FILING_TYPES: dict[str, FilingType] = {
    "10-K": "10-K",
    "10-K/A": "10-K/A",
    "10-Q": "10-Q",
    "10-Q/A": "10-Q/A",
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
    # AUD-040: no permanent reflected-table cache. Reflection is fresh on
    # every call so a live migration/DDL change is seen immediately
    # instead of serving a stale table shape for the process lifetime.
    metadata = sa.MetaData()
    tables = {
        name: sa.Table(name, metadata, autoload_with=engine) for name in _CANONICAL_TABLE_NAMES
    }
    existing = set(sa.inspect(engine).get_table_names())
    for name in _OPTIONAL_TABLE_NAMES:
        if name in existing:
            tables[name] = sa.Table(name, metadata, autoload_with=engine)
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
    stmt: FinancialStatement,
    columns: set[str] | None = None,
    *,
    row_id: str | None = None,
    version: int | None = None,
    supersedes_id: str | None = None,
) -> dict[str, object]:
    """Serialize one FinancialStatement into its canonical row values.

    Optional columns are written only when the reflected table has them,
    so a pre-migration database still ingests (fail-closed: see
    ``insert_statements_if_absent``).
    """
    values: dict[str, object] = {
        "id": row_id or stmt.statement_id,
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
    optional: dict[str, object] = {
        "item_sources": dict(stmt.item_sources),
        "item_durations": {
            key: duration.model_dump(mode="json") for key, duration in stmt.item_durations.items()
        },
        "filing_family": filing_family(stmt.filing_type),
        "period_start": stmt.period_start,
        "acceptance_at": (
            _ensure_utc(stmt.acceptance_at) if stmt.acceptance_at is not None else None
        ),
        "retrieved_at": (
            _ensure_utc(stmt.retrieved_at) if stmt.retrieved_at is not None else _utc_now()
        ),
        "version": version if version is not None else stmt.version,
        "supersedes_id": supersedes_id
        if supersedes_id is not None
        else stmt.supersedes_statement_id,
    }
    for key, value in optional.items():
        if columns is None or key in columns:
            values[key] = value
    return values


def _statement_content_key(values: Mapping[str, object]) -> tuple[object, ...]:
    """Content identity of a statement row for idempotent re-ingestion."""
    items = values.get("items")
    sources = values.get("item_sources")
    durations = values.get("item_durations")
    return (
        values.get("filing_type"),
        values.get("filing_reference"),
        values.get("currency"),
        values.get("period_start"),
        tuple(sorted(items.items())) if isinstance(items, dict) else (),
        tuple(sorted(sources.items())) if isinstance(sources, dict) else (),
        tuple(sorted((str(k), str(sorted(v.items()))) for k, v in durations.items()))
        if isinstance(durations, dict)
        else (),
    )


def _row_content_key(row: RowMapping) -> tuple[object, ...]:
    """Content identity of a stored statement row (see _statement_content_key)."""
    items = row["items"] if isinstance(row["items"], dict) else {}
    sources = (
        row["item_sources"]
        if "item_sources" in row and isinstance(row["item_sources"], dict)
        else {}
    )
    durations = (
        row["item_durations"]
        if "item_durations" in row and isinstance(row["item_durations"], dict)
        else {}
    )
    return (
        row["filing_type"],
        row["filing_reference"],
        row["currency"],
        row["period_start"] if "period_start" in row else None,
        tuple(sorted((str(k), str(v)) for k, v in items.items())),
        tuple(sorted((str(k), str(v)) for k, v in sources.items())),
        tuple(
            sorted(
                (str(k), str(sorted(v.items())) if isinstance(v, dict) else str(v))
                for k, v in durations.items()
            )
        ),
    )


def _price_bar_values(
    bar: PriceBar, instrument_id: str, columns: set[str] | None = None
) -> dict[str, object]:
    """Serialize one PriceBar into its canonical row values.

    Provenance columns (adjustment / retrieved_at / version, migration
    0006) are written only when the reflected table has them, so a
    pre-migration database still ingests instead of crashing.
    """
    values: dict[str, object] = {
        # Basis is part of bar identity (AUD-014): the same provider may
        # legitimately store unadjusted and adjusted bars for one date.
        "id": (
            f"{instrument_id}:{bar.trade_date.isoformat()}:{bar.provider}"
            f":{bar.adjustment or 'unknown'}"
        ),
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
        values["version"] = bar.version or 1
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
    # Legitimate deletion of legacy rows: scoped Postgres trigger bypass.
    allow_immutable_mutation(db)
    db.execute(statements.delete().where(statements.c.id.in_(empty_ids)))
    return len(empty_ids)


def insert_statements_if_absent(
    db: Session, statements_to_insert: list[FinancialStatement]
) -> tuple[int, int]:
    """Insert statements as versioned rows; never overwrite history (AUD-024).

    Idempotent: re-ingesting identical content for a lineage is skipped.
    A restatement (same filing reference, changed content), an amendment
    (10-K/A, 10-Q/A) or any later filing for the same lineage inserts a
    new row with ``version = max + 1`` and ``supersedes_id`` pointing at
    the previously latest version; the superseded row is retained
    unchanged so snapshots built from it keep their original evidence.
    Concurrent identical ingestion is absorbed by the lineage unique
    constraint via ON CONFLICT DO NOTHING (one writer wins, the other
    counts the row as skipped). Returns (inserted, skipped).

    On a pre-0013 schema (no lineage columns) changed content cannot be
    versioned, so it is skipped rather than overwritten — fail closed
    until the migration runs.
    """
    if not statements_to_insert:
        return 0, 0
    statements = _get_tables(db)["financial_statements"]
    columns = set(statements.c.keys())
    versioned = "version" in columns and "filing_family" in columns

    company_ids = {stmt.company_id for stmt in statements_to_insert}
    existing_rows = list(
        db.execute(sa.select(statements).where(statements.c.company_id.in_(company_ids))).mappings()
    )
    # Lineage -> stored rows, and every taken row id.
    by_lineage: dict[tuple[object, ...], list[RowMapping]] = {}
    taken_ids: set[str] = set()
    for row in existing_rows:
        taken_ids.add(str(row["id"]))
        family = (
            str(row["filing_family"])
            if "filing_family" in row and row["filing_family"]
            else filing_family(str(row["filing_type"]))
        )
        key = (row["company_id"], family, row["period_type"], row["period_end"], row["provider"])
        by_lineage.setdefault(key, []).append(row)

    def _filed_key(row: RowMapping) -> tuple[datetime, int, str]:
        filed = row["filed_at"]
        filed_dt = (
            _ensure_utc(filed)
            if isinstance(filed, datetime)
            else _ensure_utc(datetime.fromisoformat(str(filed)))
        )
        version = int(row["version"]) if "version" in row and row["version"] else 1
        return (filed_dt, version, str(row["id"]))

    inserted = 0
    skipped = 0
    # Oldest filing first so a batch containing an original and its
    # amendment versions them in filing order.
    ordered = sorted(
        statements_to_insert,
        key=lambda s: (s.filed_at, s.version, s.statement_id),
    )
    for stmt in ordered:
        key = (
            stmt.company_id,
            filing_family(stmt.filing_type),
            stmt.period_type,
            stmt.period_end,
            stmt.provider,
        )
        lineage_rows = by_lineage.get(key, [])
        probe = _statement_values(stmt, columns)
        content_key = _statement_content_key(probe)
        identical = any(_row_content_key(row) == content_key for row in lineage_rows)
        latest = max(lineage_rows, key=_filed_key) if lineage_rows else None
        if identical:
            skipped += 1
            continue
        if latest is not None and not versioned:
            # Pre-0013 schema cannot hold a second version; never overwrite.
            skipped += 1
            continue
        if latest is not None:
            # A stale duplicate (same items/sources, filed no later than
            # the latest version) adds no information, whatever reference
            # it arrived under.
            latest_content = _row_content_key(latest)
            same_payload = content_key[2:] == latest_content[2:]
            if same_payload and _ensure_utc(stmt.filed_at) <= _filed_key(latest)[0]:
                skipped += 1
                continue
        version = 1
        supersedes_id: str | None = None
        if lineage_rows:
            version = max(_filed_key(row)[1] for row in lineage_rows) + 1
            supersedes_id = str(latest["id"]) if latest is not None else None
        elif stmt.version > 1:
            version = stmt.version
            supersedes_id = stmt.supersedes_statement_id
        row_id = stmt.statement_id
        if row_id in taken_ids:
            row_id = f"{stmt.statement_id}:v{version}"
        suffix = 2
        while row_id in taken_ids:
            row_id = f"{stmt.statement_id}:v{version}:{suffix}"
            suffix += 1
        values = _statement_values(
            stmt, columns, row_id=row_id, version=version, supersedes_id=supersedes_id
        )
        result = (
            db.execute(
                dialect_insert(statements, session_dialect_name(db))
                .values(**values)
                .on_conflict_do_nothing()
                .returning(statements.c.id)
            )
            .scalars()
            .all()
        )
        if not result:
            # Lost a concurrent-insert race on the lineage unique key;
            # the winning row is the stored version, this is a duplicate.
            skipped += 1
            continue
        inserted += 1
        taken_ids.add(row_id)
        # Track the new row so later statements in this batch version
        # against it without another query.
        stored = dict(values)
        stored.setdefault("filing_family", filing_family(stmt.filing_type))
        stored.setdefault("version", version)
        stored.setdefault("item_sources", dict(stmt.item_sources))
        stored.setdefault(
            "item_durations",
            {k: d.model_dump(mode="json") for k, d in stmt.item_durations.items()},
        )
        stored.setdefault("period_start", stmt.period_start)
        by_lineage.setdefault(key, []).append(stored)  # type: ignore[arg-type]
    return inserted, skipped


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


def _revision_values(
    values: Mapping[str, object], *, version: int, recorded_at: datetime
) -> dict[str, object]:
    """Serialize one bar version into a price_bar_revisions row (AUD-024)."""
    price_bar_id = str(values["id"])
    return {
        "id": f"{price_bar_id}:v{version}",
        "price_bar_id": price_bar_id,
        "instrument_id": values["instrument_id"],
        "company_id": values["company_id"],
        "trade_date": values["trade_date"],
        "currency": values["currency"],
        "open": values["open"],
        "high": values["high"],
        "low": values["low"],
        "close": values["close"],
        "volume": values["volume"],
        "provider": values["provider"],
        "adjustment": values.get("adjustment"),
        "version": version,
        "retrieved_at": values.get("retrieved_at"),
        "recorded_at": recorded_at,
    }


def _stored_bar_values(row: object) -> dict[str, object]:
    """Current stored bar row as values, for prior-version backfill."""
    return {
        "id": str(getattr(row, "id")),
        "instrument_id": getattr(row, "instrument_id"),
        "company_id": getattr(row, "company_id"),
        "trade_date": getattr(row, "trade_date"),
        "currency": getattr(row, "currency"),
        "open": Decimal(str(getattr(row, "open"))),
        "high": Decimal(str(getattr(row, "high"))),
        "low": Decimal(str(getattr(row, "low"))),
        "close": Decimal(str(getattr(row, "close"))),
        "volume": int(getattr(row, "volume")),
        "provider": getattr(row, "provider"),
        "adjustment": getattr(row, "adjustment", None),
        "retrieved_at": getattr(row, "retrieved_at", None),
    }


def _insert_revisions(
    db: Session, tables: dict[str, sa.Table], revision_rows: list[dict[str, object]]
) -> int:
    """Append revision rows; a concurrent identical version is absorbed.

    The (price_bar_id, version) unique constraint plus ON CONFLICT DO
    NOTHING means two writers racing the same correction keep exactly
    one retained row for that version. No-op pre-migration 0018.
    """
    revisions = tables.get("price_bar_revisions")
    if revisions is None or not revision_rows:
        return 0
    return len(
        db.execute(
            dialect_insert(revisions, session_dialect_name(db))
            .values(revision_rows)
            .on_conflict_do_nothing()
            .returning(revisions.c.id)
        )
        .scalars()
        .all()
    )


def _existing_revisions(
    db: Session, tables: dict[str, sa.Table], price_bar_ids: list[str]
) -> dict[str, list[object]]:
    """Retained revisions per bar id (empty pre-migration 0018)."""
    revisions = tables.get("price_bar_revisions")
    if revisions is None or not price_bar_ids:
        return {}
    grouped: dict[str, list[object]] = {}
    for row in db.execute(
        sa.select(revisions).where(revisions.c.price_bar_id.in_(price_bar_ids))
    ).all():
        grouped.setdefault(str(row.price_bar_id), []).append(row)
    return grouped


def _as_utc_or_none(value: object) -> datetime | None:
    if isinstance(value, datetime):
        return _ensure_utc(value)
    return None


def upsert_price_bars(db: Session, bars: list[PriceBar], instrument_id: str) -> tuple[int, int]:
    """Insert new bars and apply provider corrections, retaining priors.

    Returns (inserted_or_corrected, unchanged). Every version is kept
    row-wise in ``price_bar_revisions`` (AUD-024, migration 0018): a
    correction first backfills the stored version if it has no revision
    row yet, then updates the current bar, bumps ``version``, stamps
    ``retrieved_at``, appends the new revision, and drops any prior M2
    validation status so the bar is not served as validated until
    revalidated. Identical re-fetches are skipped (no version churn).
    A late-arriving older retrieval (``retrieved_at`` earlier than the
    stored bar's) never overwrites the newer current bar; it is
    retained as a revision at its own effective time so as-of reads
    stay truthful, and re-ingesting it is a no-op. Concurrent writers
    racing one correction keep exactly one revision per version: the
    current-bar update is conditional on the version read, and revision
    inserts absorb unique conflicts. Pre-0018 databases ingest as
    before, without retained history.
    """
    if not bars:
        return 0, 0
    for bar in bars:
        for field_name, value in (
            ("open", bar.open),
            ("high", bar.high),
            ("low", bar.low),
            ("close", bar.close),
        ):
            validate_decimal_fits(value, precision=28, scale=8, field=f"price bar {field_name}")
    tables = _get_tables(db)
    price_bars = tables["price_bars"]
    columns = set(price_bars.c.keys())
    values_list = [_price_bar_values(bar, instrument_id, columns) for bar in bars]

    def _identity(values: Mapping[str, object]) -> tuple[object, object, object, object | None]:
        # Full bar identity (AUD-014): instrument, date, provider, basis.
        return (
            values["instrument_id"],
            values["trade_date"],
            values["provider"],
            values.get("adjustment"),
        )

    # Dedupe within the batch by identity (last wins; adapters already
    # reject conflicting duplicates, this guards direct callers).
    by_identity: dict[tuple[object, object, object, object | None], dict[str, object]] = {
        _identity(v): v for v in values_list
    }
    values_list = list(by_identity.values())

    trade_dates = {v["trade_date"] for v in values_list}
    existing_rows = db.execute(
        sa.select(price_bars).where(
            price_bars.c.instrument_id == instrument_id,
            price_bars.c.trade_date.in_(trade_dates),
        )
    ).all()
    existing_by_identity = {
        (
            row.instrument_id,
            row.trade_date,
            row.provider,
            getattr(row, "adjustment", None),
        ): row
        for row in existing_rows
    }
    revisions_by_bar = _existing_revisions(db, tables, [str(row.id) for row in existing_rows])
    recorded_at = _utc_now()

    new_values: list[dict[str, object]] = []
    corrections: list[dict[str, object]] = []
    prior_backfills: list[dict[str, object]] = []
    late_revisions: list[dict[str, object]] = []
    unchanged = 0
    for values in values_list:
        row = existing_by_identity.get(_identity(values))
        if row is None:
            new_values.append(values)
            continue
        stored_version = int(getattr(row, "version", 1) or 1)
        retained = revisions_by_bar.get(str(row.id), [])
        retained_versions = {int(getattr(r, "version")) for r in retained}
        next_version = max([stored_version, *retained_versions]) + 1
        if stored_version not in retained_versions:
            # Pre-0018 bar (or a version written before retention): keep
            # the stored values row-wise before anything can replace them.
            prior_backfills.append(
                _revision_values(
                    _stored_bar_values(row), version=stored_version, recorded_at=recorded_at
                )
            )
        fresh_retrieved = _as_utc_or_none(values.get("retrieved_at"))
        stored_retrieved = _as_utc_or_none(getattr(row, "retrieved_at", None))
        if not _bar_row_changed(row, values):
            # Same values retrieved earlier than the stored bar: retain
            # that effective time once, so an as-of read between the two
            # retrievals can prove the values were already known.
            if (
                fresh_retrieved is not None
                and stored_retrieved is not None
                and fresh_retrieved < stored_retrieved
                and not any(
                    _as_utc_or_none(getattr(r, "retrieved_at", None)) == fresh_retrieved
                    for r in retained
                )
            ):
                late = dict(values)
                late["id"] = str(row.id)
                late_revisions.append(
                    _revision_values(late, version=next_version, recorded_at=recorded_at)
                )
            else:
                unchanged += 1
            continue
        if (
            fresh_retrieved is not None
            and stored_retrieved is not None
            and fresh_retrieved < stored_retrieved
        ):
            # Late-arriving older retrieval: retain, never overwrite the
            # newer current bar. Same content at the same effective time
            # already retained -> duplicate ingestion, no-op.
            already = any(
                _as_utc_or_none(getattr(r, "retrieved_at", None)) == fresh_retrieved
                and not _bar_row_changed(r, values)
                for r in retained
            )
            if already:
                unchanged += 1
            else:
                late = dict(values)
                late["id"] = str(row.id)
                late_revisions.append(
                    _revision_values(late, version=next_version, recorded_at=recorded_at)
                )
            continue
        correction = dict(values)
        correction["id"] = str(row.id)  # stored row keeps its identity
        correction.pop("created_at", None)  # first-stored time is kept
        correction["_expected_version"] = stored_version
        if "version" in columns:
            correction["version"] = next_version
        corrections.append(correction)

    _insert_revisions(db, tables, prior_backfills)

    inserted_ids: set[str] = set()
    if new_values:
        inserted_ids = set(
            db.execute(
                dialect_insert(price_bars, session_dialect_name(db))
                .values(new_values)
                .on_conflict_do_nothing()
                .returning(price_bars.c.id)
            )
            .scalars()
            .all()
        )
        _insert_revisions(
            db,
            tables,
            [
                _revision_values(
                    v, version=int(str(v.get("version") or 1)), recorded_at=recorded_at
                )
                for v in new_values
                if str(v["id"]) in inserted_ids
            ],
        )

    applied_corrections: list[dict[str, object]] = []
    for correction in corrections:
        update_values: dict[str, object] = {
            "currency": correction["currency"],
            "open": correction["open"],
            "high": correction["high"],
            "low": correction["low"],
            "close": correction["close"],
            "volume": correction["volume"],
        }
        if "adjustment" in columns:
            update_values["adjustment"] = correction.get("adjustment")
        if "retrieved_at" in columns:
            update_values["retrieved_at"] = correction.get("retrieved_at")
        if "version" in columns:
            update_values["version"] = correction.get("version", 1)
        stmt = price_bars.update().where(price_bars.c.id == correction["id"])
        if "version" in columns:
            # Conditional on the version read: a concurrent correction
            # that already landed wins; this writer counts as unchanged
            # instead of overwriting it or duplicating its revision.
            stmt = stmt.where(price_bars.c.version == int(str(correction["_expected_version"])))
        result = cast(CursorResult[object], db.execute(stmt.values(**update_values)))
        if result.rowcount == 0:
            unchanged += 1
            continue
        applied_corrections.append(correction)
    if applied_corrections:
        _insert_revisions(
            db,
            tables,
            [
                _revision_values(
                    v, version=int(str(v.get("version") or 1)), recorded_at=recorded_at
                )
                for v in applied_corrections
            ],
        )
        statuses = tables.get("record_validation_statuses")
        if statuses is not None:
            db.execute(
                statuses.delete().where(
                    statuses.c.record_type == "price_bar",
                    statuses.c.record_id.in_([str(v["id"]) for v in applied_corrections]),
                )
            )
    recorded_late = _insert_revisions(db, tables, late_revisions)
    unchanged += len(late_revisions) - recorded_late
    return len(inserted_ids) + len(applied_corrections) + recorded_late, unchanged


def insert_price_bars_if_absent(
    db: Session, bars: list[PriceBar], instrument_id: str
) -> tuple[int, int]:
    """Backwards-compatible name; semantics are now upsert-with-corrections."""
    return upsert_price_bars(db, bars, instrument_id)


def _price_bar_from_row(row: object) -> PriceBar:
    """Contract bar from a stored current/revision row."""
    return PriceBar(
        instrument_id=str(getattr(row, "instrument_id")),
        company_id=str(getattr(row, "company_id")),
        trade_date=getattr(row, "trade_date"),
        currency=str(getattr(row, "currency")),
        open=Decimal(str(getattr(row, "open"))),
        high=Decimal(str(getattr(row, "high"))),
        low=Decimal(str(getattr(row, "low"))),
        close=Decimal(str(getattr(row, "close"))),
        volume=int(getattr(row, "volume")),
        provider=str(getattr(row, "provider")),
        adjustment=getattr(row, "adjustment", None),
        retrieved_at=_as_utc_or_none(getattr(row, "retrieved_at", None)),
        version=int(getattr(row, "version", 1) or 1),
    )


def list_price_bar_revisions(
    db: Session,
    *,
    instrument_id: str,
    trade_date: date,
    provider: str,
    adjustment: str | None = None,
) -> list[PriceBar]:
    """Every retained version of one bar identity, oldest version first.

    Empty pre-migration 0018 or when the bar was never stored; retained
    history is never reconstructed from the current row here.
    """
    tables = _get_tables(db)
    revisions = tables.get("price_bar_revisions")
    if revisions is None:
        return []
    stmt = sa.select(revisions).where(
        revisions.c.instrument_id == instrument_id,
        revisions.c.trade_date == trade_date,
        revisions.c.provider == provider,
    )
    stmt = (
        stmt.where(revisions.c.adjustment.is_(None))
        if adjustment is None
        else stmt.where(revisions.c.adjustment == adjustment)
    )
    rows = db.execute(stmt.order_by(revisions.c.version.asc())).all()
    return [_price_bar_from_row(row) for row in rows]


def get_price_bar_as_of(
    db: Session,
    *,
    instrument_id: str,
    trade_date: date,
    provider: str,
    as_of: datetime,
    adjustment: str | None = None,
) -> PriceBar | None:
    """Bar version known at ``as_of`` (by provider retrieval time).

    Picks the retained revision with the latest ``retrieved_at`` not
    after ``as_of`` (ties: highest version), so a later correction —
    including a late-arriving older retrieval recorded after ``as_of``
    but effective before it — never rewrites what an earlier as-of read
    returns for times before the correction's retrieval. A revision
    whose retrieval time was never recorded (pre-0018 backfill with
    NULL) cannot prove it was known at ``as_of`` and is not served.
    Pre-0018 databases fall back to the current bar only when its own
    retrieval time is not after ``as_of``.
    """
    moment = _ensure_utc(as_of)
    tables = _get_tables(db)
    revisions = tables.get("price_bar_revisions")
    if revisions is None:
        price_bars = tables["price_bars"]
        stmt = sa.select(price_bars).where(
            price_bars.c.instrument_id == instrument_id,
            price_bars.c.trade_date == trade_date,
            price_bars.c.provider == provider,
        )
        stmt = (
            stmt.where(price_bars.c.adjustment.is_(None))
            if adjustment is None
            else stmt.where(price_bars.c.adjustment == adjustment)
        )
        row = db.execute(stmt).first()
        if row is None:
            return None
        retrieved = _as_utc_or_none(getattr(row, "retrieved_at", None))
        if retrieved is None or retrieved > moment:
            return None
        return _price_bar_from_row(row)
    candidates = [
        bar
        for bar in list_price_bar_revisions(
            db,
            instrument_id=instrument_id,
            trade_date=trade_date,
            provider=provider,
            adjustment=adjustment,
        )
        if bar.retrieved_at is not None and bar.retrieved_at <= moment
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda bar: (bar.retrieved_at, bar.version or 1))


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


def _row_date(row: RowMapping, key: str) -> date | None:
    """Optional date column from a reflected row; None when absent/NULL."""
    if key not in row or row[key] is None:
        return None
    value = row[key]
    return value if isinstance(value, date) else date.fromisoformat(str(value))


def _row_datetime(row: RowMapping, key: str) -> datetime | None:
    """Optional datetime column from a reflected row; None when absent/NULL."""
    if key not in row or row[key] is None:
        return None
    value = row[key]
    return (
        _ensure_utc(value)
        if isinstance(value, datetime)
        else _ensure_utc(datetime.fromisoformat(str(value)))
    )


def list_statements_for_company(
    db: Session,
    company_id: str,
    *,
    cutoff: datetime | None = None,
    latest_only: bool = False,
) -> list[FinancialStatement]:
    """Return stored FinancialStatement contracts for `company_id`.

    By default every version is returned (history is retained). With
    ``latest_only`` only the latest version per lineage is returned;
    ``cutoff`` additionally bounds selection to versions filed at or
    before that moment, so a later restatement cannot leak into a
    historical view. Unknown stored period_type values fail closed
    instead of being read as quarterly.
    """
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
        raw_period_type = str(row["period_type"])
        if raw_period_type not in ("annual", "quarterly"):
            raise ValueError(
                f"Unknown period_type stored for statement {row['id']!r}: {raw_period_type!r}"
            )
        period_type: Literal["annual", "quarterly"] = (
            "annual" if raw_period_type == "annual" else "quarterly"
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
                item_durations=(
                    {
                        str(k): ItemDuration.model_validate_json(json.dumps(v))
                        for k, v in row["item_durations"].items()
                        if isinstance(v, dict)
                    }
                    if "item_durations" in row and isinstance(row["item_durations"], dict)
                    else {}
                ),
                period_start=_row_date(row, "period_start"),
                acceptance_at=_row_datetime(row, "acceptance_at"),
                retrieved_at=_row_datetime(row, "retrieved_at"),
                version=(
                    int(row["version"]) if "version" in row and row["version"] is not None else 1
                ),
                supersedes_statement_id=(
                    str(row["supersedes_id"])
                    if "supersedes_id" in row and row["supersedes_id"] is not None
                    else None
                ),
            )
        )
    if latest_only or cutoff is not None:
        return select_latest_statement_versions(results, cutoff=cutoff)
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
