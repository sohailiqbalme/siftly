"""AUD-024 price-bar prior-value retention (P01-045 / P02-034).

Authorized synthetic fixtures only: provider ``authorized_fixture``
bars with made-up values, never a real price and never a picked
primary provider. Alembic-migrated SQLite, offline.
"""

import threading
from collections.abc import Generator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.config import Config
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.contracts.canonical import Company, Instrument, PriceBar
from app.core.config import settings
from app.modules.m1_acquisition import repository

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]
COMPANY_ID = "sec:0000000001"
INSTRUMENT_ID = "us:XNAS:TEST"
PROVIDER = "authorized_fixture"
TRADE_DATE = date(2026, 12, 11)
T0 = datetime(2026, 12, 12, 9, 0, tzinfo=UTC)


@pytest.fixture
def sessionmaker_at_head(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[sessionmaker[Session], None, None]:
    db_url = f"sqlite:///{tmp_path / 'price_revisions.db'}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")
    engine = create_engine(db_url, connect_args={"check_same_thread": False, "timeout": 30})

    @event.listens_for(engine, "connect")
    def _busy_timeout(dbapi_connection: object, _record: object) -> None:
        cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=30000")
        cursor.close()

    yield sessionmaker(bind=engine, autoflush=False, autocommit=False)
    engine.dispose()


def _seed(db: Session) -> None:
    repository.ensure_market_and_exchange(
        db,
        market_code="US",
        market_name="United States",
        currency="USD",
        exchange_mic="XNAS",
        exchange_name="NASDAQ",
    )
    repository.upsert_company(
        db,
        Company(
            company_id=COMPANY_ID,
            name="Test Synthetic Tech Corp",
            sector="Technology",
            market_code="US",
            fiscal_year_end_month=9,
        ),
    )
    repository.upsert_instrument(
        db,
        Instrument(
            instrument_id=INSTRUMENT_ID,
            company_id=COMPANY_ID,
            ticker="TEST",
            exchange_mic="XNAS",
            currency="USD",
        ),
    )


def _bar(close: str, retrieved_at: datetime) -> PriceBar:
    return PriceBar(
        instrument_id=INSTRUMENT_ID,
        company_id=COMPANY_ID,
        trade_date=TRADE_DATE,
        currency="USD",
        open=Decimal(close),
        high=Decimal(close),
        low=Decimal(close),
        close=Decimal(close),
        volume=1000,
        provider=PROVIDER,
        adjustment="unadjusted",
        retrieved_at=retrieved_at,
    )


def _revisions(db: Session) -> list[PriceBar]:
    return repository.list_price_bar_revisions(
        db,
        instrument_id=INSTRUMENT_ID,
        trade_date=TRADE_DATE,
        provider=PROVIDER,
        adjustment="unadjusted",
    )


def _as_of(db: Session, moment: datetime) -> PriceBar | None:
    return repository.get_price_bar_as_of(
        db,
        instrument_id=INSTRUMENT_ID,
        trade_date=TRADE_DATE,
        provider=PROVIDER,
        as_of=moment,
        adjustment="unadjusted",
    )


def test_correction_retains_prior_and_as_of_reads(
    sessionmaker_at_head: sessionmaker[Session],
) -> None:
    with sessionmaker_at_head() as db:
        _seed(db)
        assert repository.upsert_price_bars(db, [_bar("51.0", T0)], INSTRUMENT_ID) == (1, 0)
        db.commit()
        # Duplicate ingestion: no version churn, no extra revision.
        assert repository.upsert_price_bars(db, [_bar("51.0", T0)], INSTRUMENT_ID) == (0, 1)
        db.commit()
        assert [bar.version for bar in _revisions(db)] == [1]

        corrected_at = T0 + timedelta(days=1)
        assert repository.upsert_price_bars(db, [_bar("49.5", corrected_at)], INSTRUMENT_ID) == (
            1,
            0,
        )
        db.commit()

        revisions = _revisions(db)
        assert [(bar.version, bar.close) for bar in revisions] == [
            (1, Decimal("51.0")),
            (2, Decimal("49.5")),
        ]
        # As-of before the correction still returns the prior values;
        # as-of after returns the correction; before any retrieval, None.
        before = _as_of(db, T0 + timedelta(hours=1))
        assert before is not None and before.close == Decimal("51.0") and before.version == 1
        after = _as_of(db, corrected_at + timedelta(hours=1))
        assert after is not None and after.close == Decimal("49.5") and after.version == 2
        assert _as_of(db, T0 - timedelta(seconds=1)) is None

        # Re-ingesting the correction is a duplicate no-op.
        assert repository.upsert_price_bars(db, [_bar("49.5", corrected_at)], INSTRUMENT_ID) == (
            0,
            1,
        )
        db.commit()
        assert [bar.version for bar in _revisions(db)] == [1, 2]


def test_late_correction_retained_without_overwriting_current(
    sessionmaker_at_head: sessionmaker[Session],
) -> None:
    with sessionmaker_at_head() as db:
        _seed(db)
        newer = T0 + timedelta(days=2)
        assert repository.upsert_price_bars(db, [_bar("52.0", newer)], INSTRUMENT_ID) == (1, 0)
        db.commit()

        # Older retrieval arrives late with different values.
        late_at = T0 + timedelta(days=1)
        assert repository.upsert_price_bars(db, [_bar("50.0", late_at)], INSTRUMENT_ID) == (1, 0)
        db.commit()
        # Duplicate late ingestion is a no-op.
        assert repository.upsert_price_bars(db, [_bar("50.0", late_at)], INSTRUMENT_ID) == (0, 1)
        db.commit()

        revisions = _revisions(db)
        assert len(revisions) == 2
        # Current bar is still the newer retrieval's values.
        tables = repository._get_tables(db)  # noqa: SLF001 - test inspection
        row = db.execute(sa.select(tables["price_bars"])).mappings().one()
        assert Decimal(str(row["close"])) == Decimal("52.0")
        # As-of between the two retrievals returns the late values;
        # as-of after the newer retrieval returns the newer values.
        between = _as_of(db, late_at + timedelta(hours=1))
        assert between is not None and between.close == Decimal("50.0")
        after = _as_of(db, newer + timedelta(hours=1))
        assert after is not None and after.close == Decimal("52.0")


def test_concurrent_duplicate_correction_keeps_one_revision(
    sessionmaker_at_head: sessionmaker[Session],
) -> None:
    with sessionmaker_at_head() as db:
        _seed(db)
        assert repository.upsert_price_bars(db, [_bar("51.0", T0)], INSTRUMENT_ID) == (1, 0)
        db.commit()

    corrected = _bar("49.5", T0 + timedelta(days=1))
    errors: list[BaseException] = []

    def writer() -> None:
        try:
            with sessionmaker_at_head() as db:
                repository.upsert_price_bars(db, [corrected], INSTRUMENT_ID)
                db.commit()
        except BaseException as exc:  # noqa: BLE001 - asserted below
            errors.append(exc)

    threads = [threading.Thread(target=writer) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    assert not any(thread.is_alive() for thread in threads)
    assert errors == []

    with sessionmaker_at_head() as db:
        revisions = _revisions(db)
        assert [(bar.version, bar.close) for bar in revisions] == [
            (1, Decimal("51.0")),
            (2, Decimal("49.5")),
        ]


def test_snapshot_unchanged_after_price_correction(
    sessionmaker_at_head: sessionmaker[Session],
) -> None:
    with sessionmaker_at_head() as db:
        _seed(db)
        assert repository.upsert_price_bars(db, [_bar("51.0", T0)], INSTRUMENT_ID) == (1, 0)
        snapshots = sa.Table("analysis_snapshots", sa.MetaData(), autoload_with=db.get_bind())
        reports = sa.Table("reports", sa.MetaData(), autoload_with=db.get_bind())
        report_json = {"company_id": COMPANY_ID, "figures": [{"id": "MET-020", "value": "x"}]}
        db.execute(
            snapshots.insert().values(
                id="snap-1",
                company_id=COMPANY_ID,
                created_at=T0,
                schema_version="1.0.0",
                contract_version="1.0.0",
            )
        )
        db.execute(
            reports.insert().values(
                id="snap-1",
                company_id=COMPANY_ID,
                report_json=report_json,
                created_at=T0,
                provenance_state="unknown",
            )
        )
        db.commit()
        before = db.execute(sa.select(reports.c.report_json)).scalar_one()

        assert repository.upsert_price_bars(
            db, [_bar("49.5", T0 + timedelta(days=1))], INSTRUMENT_ID
        ) == (1, 0)
        db.commit()
        after = db.execute(sa.select(reports.c.report_json)).scalar_one()
        assert after == before == report_json
        # The prior bar values behind the snapshot remain reproducible.
        prior = _as_of(db, T0 + timedelta(hours=1))
        assert prior is not None and prior.close == Decimal("51.0")


def test_migration_backfills_current_bar_and_downgrade_guards_history(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_url = f"sqlite:///{tmp_path / 'price_migration.db'}"
    monkeypatch.setattr(settings, "database_url", db_url)
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    command.upgrade(cfg, "0017_assistant_conversations")
    engine = create_engine(db_url)
    maker = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with maker() as db:
        _seed(db)
        # Pre-0018 ingest still works (no revisions table yet).
        assert repository.upsert_price_bars(db, [_bar("51.0", T0)], INSTRUMENT_ID) == (1, 0)
        assert _revisions(db) == []
        db.commit()
    engine.dispose()

    command.upgrade(cfg, "head")
    engine = create_engine(db_url)
    maker = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with maker() as db:
        revisions = _revisions(db)
        assert [(bar.version, bar.close) for bar in revisions] == [(1, Decimal("51.0"))]
        # A correction now creates retained history beyond the current bar.
        assert repository.upsert_price_bars(
            db, [_bar("49.5", T0 + timedelta(days=1))], INSTRUMENT_ID
        ) == (1, 0)
        db.commit()
    engine.dispose()

    # Downgrade refuses to discard the retained prior version.
    with pytest.raises(RuntimeError, match="retained price-bar"):
        command.downgrade(cfg, "0017_assistant_conversations")
