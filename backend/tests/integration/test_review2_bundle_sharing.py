"""Review Round 2 (A2a) — M02: one bundle load per company; m-P15: filtered market lookups.

Integration tests with an Alembic-migrated SQLite DB and two seeded companies.
Bundle loads are counted by wrapping the real repository loader.
"""

from collections.abc import Iterator
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import settings
from app.modules.m2_validation.api import validate_company
from app.modules.m2_validation.models import (
    CompanyRow,
    ExchangeRow,
    FinancialStatementRow,
    InstrumentRow,
    MarketRow,
    PriceBarRow,
)
from app.modules.m2_validation.repository import (
    LoadedCompanyBundle,
)
from app.modules.m2_validation.repository import (
    load_company_bundle as real_load_bundle,
)
from app.modules.m3_analysis.api import calculate_metrics
from app.modules.m4_risk.api import evaluate_rules
from app.modules.m5_peers.api import compare_peers
from tests.unit.m3_analysis.example_inputs import (
    EXAMPLE_CURRENT,
    EXAMPLE_PRIOR,
    EXAMPLE_PRIOR2,
)

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]
TARGET_ID = "sec:0000000001"
PEER_ID = "sec:0000000002"


@pytest.fixture
def db_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Session]:
    """Alembic-migrated SQLite session for bundle-sharing tests."""
    db_file = tmp_path / "review2_bundle.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with testing_session() as db:
        # Reference rows for other markets exist in the DB: the bundle load
        # must not read them (m-P15).
        db.add(MarketRow(code="US", name="United States", currency="USD"))
        db.add(MarketRow(code="PK", name="Pakistan", currency="PKR"))
        db.add(ExchangeRow(mic="XNAS", name="NASDAQ", market_code="US"))
        db.add(ExchangeRow(mic="XPSX", name="PSX", market_code="PK"))
        db.commit()
        yield db
    engine.dispose()


def _seed_company(db: Session, *, company_id: str, ticker: str, cik: str) -> None:
    """Seed one company with three annual statements and three price bars."""
    db.add(
        CompanyRow(
            id=company_id,
            name=f"Test Synthetic {ticker}",
            sector="Technology",
            market_code="US",
            fiscal_year_end_month=9,
            external_ids={"sec_cik": cik, "ticker": ticker},
        )
    )
    db.add(
        InstrumentRow(
            id=f"us:XNAS:{ticker}",
            company_id=company_id,
            ticker=ticker,
            exchange_mic="XNAS",
            currency="USD",
        )
    )
    periods = (
        (date(2022, 9, 30), EXAMPLE_PRIOR2, f"stmt-{ticker}-2022"),
        (date(2023, 9, 30), EXAMPLE_PRIOR, f"stmt-{ticker}-2023"),
        (date(2024, 9, 30), EXAMPLE_CURRENT, f"stmt-{ticker}-2024"),
    )
    for period_end, items, statement_id in periods:
        db.add(
            FinancialStatementRow(
                id=statement_id,
                company_id=company_id,
                filing_type="10-K",
                period_end=period_end,
                period_type="annual",
                currency="USD",
                provider="SEC_EDGAR",
                filing_reference=f"accn-{statement_id}",
                filed_at=datetime(period_end.year, 10, 15, tzinfo=UTC),
                items={key: str(value) for key, value in items.items()},
            )
        )
    for trade_date, close in (
        (date(2022, 9, 30), Decimal("90")),
        (date(2023, 9, 29), Decimal("100")),
        (date(2024, 9, 27), Decimal("120")),
    ):
        db.add(
            PriceBarRow(
                id=f"us:XNAS:{ticker}:{trade_date.isoformat()}:SYNTHETIC",
                instrument_id=f"us:XNAS:{ticker}",
                company_id=company_id,
                trade_date=trade_date,
                currency="USD",
                open=close,
                high=close,
                low=close,
                close=close,
                volume=1000,
                provider="SYNTHETIC",
            )
        )
    db.commit()


def _seed_validated_companies(db: Session) -> None:
    """Seed target + peer and validate both so their records are valid."""
    _seed_company(db, company_id=TARGET_ID, ticker="TEST", cik="0000000001")
    _seed_company(db, company_id=PEER_ID, ticker="TSTB", cik="0000000002")
    assert validate_company(db, TARGET_ID).passed is True
    assert validate_company(db, PEER_ID).passed is True


def _counting_loader(monkeypatch: pytest.MonkeyPatch) -> dict[str, int]:
    """Wrap the real bundle loader and count calls from here on."""
    calls = {"count": 0}

    def counting(db: Session, company_id: str) -> LoadedCompanyBundle | None:
        calls["count"] += 1
        return real_load_bundle(db, company_id)

    monkeypatch.setattr("app.modules.m2_validation.repository.load_company_bundle", counting)
    return calls


def test_calculate_metrics_loads_the_bundle_once(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M02: M3 metric calculation loads the company bundle once, not twice."""
    _seed_validated_companies(db_session)
    calls = _counting_loader(monkeypatch)
    results = calculate_metrics(db_session, TARGET_ID)
    assert len(results) == 78
    assert calls["count"] == 1


def test_evaluate_rules_loads_the_bundle_once(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M02: M4 rule evaluation loads the company bundle once, not three times."""
    _seed_validated_companies(db_session)
    calls = _counting_loader(monkeypatch)
    findings = evaluate_rules(db_session, TARGET_ID)
    assert len(findings) == 8
    assert calls["count"] == 1


def test_compare_peers_loads_one_bundle_per_company(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M02: comparing a target with one peer loads two bundles, one per company."""
    _seed_validated_companies(db_session)
    calls = _counting_loader(monkeypatch)
    comparison = compare_peers(db_session, TARGET_ID, [PEER_ID])
    assert comparison.target_company_id == TARGET_ID
    assert calls["count"] == 2


def test_bundle_load_reads_only_the_companys_market_and_exchanges(
    db_session: Session,
) -> None:
    """m-P15: the bundle carries only this company's market and its instruments' exchanges."""
    _seed_validated_companies(db_session)
    bundle = real_load_bundle(db_session, TARGET_ID)
    assert bundle is not None
    assert bundle.market_codes == {"US"}
    assert bundle.market_currency == "USD"
    assert bundle.exchange_to_market == {"XNAS": "US"}
