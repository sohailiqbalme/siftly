"""Review Round 2 (D1) — m-T16: M2 repository corrupt-row fallback payloads
and the validated_at microsecond bump. Alembic-migrated SQLite DB.
"""

from collections.abc import Generator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import settings
from app.modules.m2_validation import repository
from app.modules.m2_validation.api import list_valid_price_bars, list_valid_statements
from app.modules.m2_validation.domain.validation_engine import CompanyValidationOutcome
from app.modules.m2_validation.models import (
    CompanyRow,
    FinancialStatementRow,
    InstrumentRow,
    PriceBarRow,
)
from tests.unit.m6_evidence.example_inputs import make_data_quality_report

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]
COMPANY_ID = "sec:0000000001"
FIXED_VALIDATED_AT = datetime(2026, 12, 9, 12, 0, 0, tzinfo=UTC)


@pytest.fixture
def m2_repo_db(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[Session, None, None]:
    """Alembic-migrated SQLite session for M2 repository tests."""
    db_file = tmp_path / "m2_repo_review2.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with testing_session() as db:
        yield db
    engine.dispose()


def _seed_company(db: Session) -> None:
    db.add(
        CompanyRow(
            id=COMPANY_ID,
            name="Test Synthetic Corp",
            sector="Technology",
            market_code="US",
            fiscal_year_end_month=9,
            external_ids={"sec_cik": "0000000001", "ticker": "TEST"},
        )
    )
    db.add(
        InstrumentRow(
            id="us:XNAS:TEST",
            company_id=COMPANY_ID,
            ticker="TEST",
            exchange_mic="XNAS",
            currency="USD",
        )
    )
    db.commit()


def test_load_bundle_keeps_a_corrupt_statement_row_as_a_dict_payload(
    m2_repo_db: Session,
) -> None:
    """m-T16: a statement row that fails the contract is kept as a raw dict, not dropped."""
    _seed_company(m2_repo_db)
    m2_repo_db.add(
        FinancialStatementRow(
            id=f"{COMPANY_ID}:10-K:2026-09-30",
            company_id=COMPANY_ID,
            filing_type="BOGUS",
            period_end=date(2026, 9, 30),
            period_type="annual",
            currency="USD",
            provider="SEC_EDGAR",
            filing_reference="0001-26-0001",
            filed_at=datetime(2026, 10, 20, tzinfo=UTC),
            items={"revenue": "2000.0000"},
        )
    )
    m2_repo_db.commit()
    bundle = repository.load_company_bundle(m2_repo_db, COMPANY_ID)
    assert bundle is not None
    assert len(bundle.statement_payloads) == 1
    assert isinstance(bundle.statement_payloads[0], dict)
    # The corrupt row is still visible to the Tier-1 shape rule, not lost.
    assert list_valid_statements(m2_repo_db, COMPANY_ID) == []


def test_load_bundle_keeps_a_corrupt_price_bar_row_as_a_dict_payload(
    m2_repo_db: Session,
) -> None:
    """m-T16: a price-bar row that fails the contract is kept as a raw dict, not dropped.

    The DB CHECK constraint already rejects negative OHLC, so the corrupt
    row here breaks the contract another way: a 4-letter currency.
    """
    _seed_company(m2_repo_db)
    m2_repo_db.add(
        PriceBarRow(
            id="us:XNAS:TEST:2026-11-20:FAKE_TEST_PROVIDER",
            instrument_id="us:XNAS:TEST",
            company_id=COMPANY_ID,
            trade_date=date(2026, 11, 20),
            currency="USDD",
            open=Decimal("100.0000"),
            high=Decimal("105.0000"),
            low=Decimal("98.0000"),
            close=Decimal("102.0000"),
            volume=5000,
            provider="FAKE_TEST_PROVIDER",
        )
    )
    m2_repo_db.commit()
    bundle = repository.load_company_bundle(m2_repo_db, COMPANY_ID)
    assert bundle is not None
    assert len(bundle.price_bar_payloads) == 1
    assert isinstance(bundle.price_bar_payloads[0], dict)
    assert list_valid_price_bars(m2_repo_db, COMPANY_ID) == []


def test_save_validation_outcome_bumps_validated_at_by_one_microsecond(
    m2_repo_db: Session,
) -> None:
    """m-T16: two runs with equal timestamps stay strictly increasing by 1 µs."""
    outcome = CompanyValidationOutcome(
        report=make_data_quality_report(),
        record_statuses=(),
        validated_at=FIXED_VALIDATED_AT,
    )
    first = repository.save_validation_outcome(m2_repo_db, outcome)
    second = repository.save_validation_outcome(m2_repo_db, outcome)
    # SQLite stores datetimes naive; re-attach UTC for the comparison.
    assert first.validated_at.replace(tzinfo=UTC) == FIXED_VALIDATED_AT
    assert second.validated_at.replace(tzinfo=UTC) == FIXED_VALIDATED_AT + timedelta(microseconds=1)
