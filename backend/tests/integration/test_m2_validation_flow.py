"""Integration tests for M2 validation DB outcomes, migration 0003, and /api/v1/validation."""

from collections.abc import Iterator
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import settings
from app.core.db import get_db
from app.main import create_app
from app.modules.m2_validation.api import (
    ValidationDomainError,
    is_record_valid,
    list_valid_price_bars,
    list_valid_statement_ids,
    validate_company,
)
from app.modules.m2_validation.models import (
    CompanyRow,
    ExchangeRow,
    FinancialStatementRow,
    InstrumentRow,
    MarketRow,
    PriceBarRow,
)

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]
STEP1_TABLES = {
    "markets",
    "exchanges",
    "companies",
    "instruments",
    "financial_statements",
    "price_bars",
}
STEP4_TABLES = {"validation_runs", "record_validation_statuses"}


@pytest.fixture
def m2_val_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    """Provide Alembic-migrated SQLite DB and TestClient for M2 validation flow tests."""
    db_file = tmp_path / "m2_validation_integration.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)

    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    app = create_app()

    def override_get_db() -> Iterator[Session]:
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, testing_session
    engine.dispose()


def test_alembic_0003_validation_outcomes_upgrade_downgrade_cycle(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """0003_m2_validation_outcomes upgrades, downgrades cleanly to 0002, and re-upgrades."""
    db_file = tmp_path / "m2_val_migration.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))

    command.upgrade(alembic_cfg, "head")
    engine = create_engine(db_url)
    tables_up = set(inspect(engine).get_table_names())
    assert STEP4_TABLES.issubset(tables_up)
    assert STEP1_TABLES.issubset(tables_up)

    command.downgrade(alembic_cfg, "0002_m2_canonical_model")
    tables_down = set(inspect(engine).get_table_names())
    assert STEP4_TABLES.isdisjoint(tables_down)
    assert STEP1_TABLES.issubset(tables_down)

    command.upgrade(alembic_cfg, "head")
    tables_reup = set(inspect(engine).get_table_names())
    assert STEP4_TABLES.issubset(tables_reup)
    engine.dispose()


def _seed_synthetic_company(
    db: Session,
    *,
    company_id: str = "sec:0000000001",
    ticker: str = "TEST",
    include_invalid_seeded_rows: bool = False,
) -> None:
    if db.get(MarketRow, "US") is None:
        db.add(MarketRow(code="US", name="United States", currency="USD"))
    if db.get(ExchangeRow, "XNAS") is None:
        db.add(ExchangeRow(mic="XNAS", name="NASDAQ", market_code="US"))
    db.flush()

    db.add(
        CompanyRow(
            id=company_id,
            name="Test Synthetic Corp",
            sector="Technology",
            market_code="US",
            fiscal_year_end_month=9,
            external_ids={"sec_cik": "0000000001", "ticker": ticker},
        )
    )
    inst_id = f"us:XNAS:{ticker}"
    db.add(
        InstrumentRow(
            id=inst_id,
            company_id=company_id,
            ticker=ticker,
            exchange_mic="XNAS",
            currency="USD",
        )
    )
    db.add(
        FinancialStatementRow(
            id=f"{company_id}:10-K:2025-09-30",
            company_id=company_id,
            filing_type="10-K",
            period_end=date(2025, 9, 30),
            period_type="annual",
            currency="USD",
            provider="SEC_EDGAR",
            filing_reference="0001-25-0001",
            filed_at=datetime(2025, 10, 20, 0, 0, tzinfo=UTC),
            items={
                "revenue": "2000.0000",
                "cost_of_goods_sold": "800.0000",
                "gross_profit": "1200.0000",
                "net_income": "300.0000",
                "total_assets": "4000.0000",
                "shareholders_equity": "2200.0000",
                "operating_cash_flow": "410.0000",
            },
        )
    )
    db.add(
        FinancialStatementRow(
            id=f"{company_id}:10-K:2026-09-30",
            company_id=company_id,
            filing_type="10-K",
            period_end=date(2026, 9, 30),
            period_type="annual",
            currency="USD",
            provider="SEC_EDGAR",
            filing_reference="0001-26-0001",
            filed_at=datetime(2026, 10, 20, 0, 0, tzinfo=UTC),
            items={
                "revenue": "2200.0000",
                "cost_of_goods_sold": "850.0000",
                "gross_profit": "1350.0000",
                "net_income": "350.0000",
                "total_assets": "4500.0000",
                "shareholders_equity": "2500.0000",
                "operating_cash_flow": "460.0000",
            },
        )
    )
    db.add(
        PriceBarRow(
            id=f"{inst_id}:2026-11-20:FAKE_TEST_PROVIDER",
            instrument_id=inst_id,
            company_id=company_id,
            trade_date=date(2026, 11, 20),
            currency="USD",
            open=Decimal("100.0000"),
            high=Decimal("105.0000"),
            low=Decimal("98.0000"),
            close=Decimal("102.0000"),
            volume=5000,
            provider="FAKE_TEST_PROVIDER",
        )
    )

    if include_invalid_seeded_rows:
        # 1. Same period from a different provider: legitimate under AUD-014,
        # not a duplicate (exact duplicates are prevented by DB lineage UQ).
        db.add(
            FinancialStatementRow(
                id=f"{company_id}:10-K:2026-09-30:DUP",
                company_id=company_id,
                filing_type="10-K",
                period_end=date(2026, 9, 30),
                period_type="annual",
                currency="USD",
                provider="ALT_PROVIDER",
                filing_reference="0001-26-0001-ALT",
                filed_at=datetime(2026, 10, 21, 0, 0, tzinfo=UTC),
                items={"revenue": "2200.0000"},
            )
        )
        # 2. Mis-scaled statement off by 1,000x (D4)
        db.add(
            FinancialStatementRow(
                id=f"{company_id}:10-K:2024-09-30:SCALED",
                company_id=company_id,
                filing_type="10-K",
                period_end=date(2024, 9, 30),
                period_type="annual",
                currency="USD",
                provider="SEC_EDGAR",
                filing_reference="0001-24-0001",
                filed_at=datetime(2024, 10, 20, 0, 0, tzinfo=UTC),
                items={
                    "revenue": "2500000.0000",
                    "total_assets": "5000000.0000",
                },
            )
        )
        # 3. Negative unsigned line item + filing before period_end (Tier 2)
        db.add(
            FinancialStatementRow(
                id=f"{company_id}:10-K:2023-09-30:BAD",
                company_id=company_id,
                filing_type="10-K",
                period_end=date(2023, 9, 30),
                period_type="annual",
                currency="USD",
                provider="SEC_EDGAR",
                filing_reference="0001-23-0001",
                filed_at=datetime(2023, 9, 1, 0, 0, tzinfo=UTC),
                items={"revenue": "-10.0000"},
            )
        )
        # 4. Same date from a second provider: legitimate under AUD-014.
        db.add(
            PriceBarRow(
                id=f"{inst_id}:2026-11-20:ALT_PRICE",
                instrument_id=inst_id,
                company_id=company_id,
                trade_date=date(2026, 11, 20),
                currency="USD",
                open=Decimal("100.0000"),
                high=Decimal("105.0000"),
                low=Decimal("98.0000"),
                close=Decimal("102.0000"),
                volume=5000,
                provider="ALT_PRICE",
            )
        )
    db.commit()


def test_validation_api_endpoints_fail_closed_and_preserve_canonical_rows(
    m2_val_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Validate clean + seeded-invalid DB companies end-to-end without editing source rows."""
    client, testing_session = m2_val_env

    # Unknown company returns standard bilingual 404 + X-Request-Id
    missing_res = client.post("/api/v1/validation/companies/sec:9999999999")
    assert missing_res.status_code == 404
    assert missing_res.json()["error"] == "not_found"
    assert missing_res.headers.get("X-Request-Id")

    unval_res = client.get("/api/v1/validation/companies/sec:0000000001/report")
    assert unval_res.status_code == 404

    with testing_session() as db:
        _seed_synthetic_company(db, company_id="sec:0000000001", ticker="TEST")
        # Before validation, fail-closed status is False
        assert is_record_valid(db, "statement", "sec:0000000001:10-K:2026-09-30") is False
        _seed_synthetic_company(
            db,
            company_id="sec:0000000002",
            ticker="TSTB",
            include_invalid_seeded_rows=True,
        )
        before_items = dict(
            db.scalar(
                select(FinancialStatementRow.items).where(
                    FinancialStatementRow.id == "sec:0000000002:10-K:2023-09-30:BAD"
                )
            )
            or {}
        )

    # Validate single clean company
    clean_res = client.post("/api/v1/validation/companies/sec:0000000001")
    assert clean_res.status_code == 200
    assert clean_res.json()["passed"] is True

    # GET latest stored report matches
    latest_res = client.get("/api/v1/validation/companies/sec:0000000001/report")
    assert latest_res.status_code == 200
    assert latest_res.json()["passed"] is True

    # Validate all runs both companies and flags every seeded invalid row on sec:0000000002
    all_res = client.post("/api/v1/validation/all")
    assert all_res.status_code == 200
    reports = {r["company_id"]: r for r in all_res.json()["reports"]}
    assert reports["sec:0000000001"]["passed"] is True
    assert reports["sec:0000000002"]["passed"] is False
    bad_codes = {f["code"] for f in reports["sec:0000000002"]["flags"]}
    assert {
        "SUSPECTED_SCALE_ERROR",
        "NEGATIVE_UNSIGNED_LINE_ITEM",
        "FILING_BEFORE_PERIOD_END",
    }.issubset(bad_codes)

    with testing_session() as db:
        assert is_record_valid(db, "statement", "sec:0000000001:10-K:2026-09-30") is True
        assert (
            is_record_valid(db, "price_bar", "us:XNAS:TEST:2026-11-20:FAKE_TEST_PROVIDER") is True
        )

        # Clean/multi-provider rows stay valid; seeded invalid rows stay False
        assert is_record_valid(db, "statement", "sec:0000000002:10-K:2026-09-30") is True
        assert is_record_valid(db, "statement", "sec:0000000002:10-K:2026-09-30:DUP") is True
        assert is_record_valid(db, "statement", "sec:0000000002:10-K:2024-09-30:SCALED") is False
        assert is_record_valid(db, "statement", "sec:0000000002:10-K:2023-09-30:BAD") is False
        assert is_record_valid(db, "price_bar", "us:XNAS:TSTB:2026-11-20:ALT_PRICE") is True

        valid_ids = list_valid_statement_ids(db, "sec:0000000002")
        assert set(valid_ids) == {
            "sec:0000000002:10-K:2025-09-30",
            "sec:0000000002:10-K:2026-09-30",
            "sec:0000000002:10-K:2026-09-30:DUP",
        }

        # Validation never mutates stored canonical data
        after_items = dict(
            db.scalar(
                select(FinancialStatementRow.items).where(
                    FinancialStatementRow.id == "sec:0000000002:10-K:2023-09-30:BAD"
                )
            )
            or {}
        )
        assert after_items == before_items


def test_list_valid_price_bars_refuses_unvalidated_bars(
    m2_val_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """M24 (review): list_valid_price_bars is fail-closed — a bar with no passing
    validation status never reaches a downstream module, and an unknown company
    raises not_found instead of returning an empty list. (The read-back shape
    re-check is defence-in-depth only: a malformed bar cannot be stored at all,
    because the price_bars CHECK constraints mirror the PriceBar contract, and
    the rule itself is covered by the VAL-003 unit tests.)"""
    _, testing_session = m2_val_env
    with testing_session() as db:
        _seed_synthetic_company(db, company_id="sec:0000000001", ticker="TEST")
        report = validate_company(db, "sec:0000000001")
        assert report.passed is True
        assert [bar.trade_date for bar in list_valid_price_bars(db, "sec:0000000001")] == [
            date(2026, 11, 20)
        ]

        # A good bar added after validation has no status row: refused.
        db.add(
            PriceBarRow(
                id="us:XNAS:TEST:2026-11-21:FAKE_TEST_PROVIDER",
                instrument_id="us:XNAS:TEST",
                company_id="sec:0000000001",
                trade_date=date(2026, 11, 21),
                currency="USD",
                open=Decimal("102.0000"),
                high=Decimal("106.0000"),
                low=Decimal("100.0000"),
                close=Decimal("104.0000"),
                volume=6000,
                provider="FAKE_TEST_PROVIDER",
            )
        )
        db.commit()

        bars = list_valid_price_bars(db, "sec:0000000001")
        assert [bar.trade_date for bar in bars] == [date(2026, 11, 20)]

    # Unknown company: not_found, never an empty list.
    with testing_session() as db:
        with pytest.raises(ValidationDomainError) as excinfo:
            list_valid_price_bars(db, "sec:9999999999")
        assert excinfo.value.code == "not_found"
        assert excinfo.value.status_code == 404
