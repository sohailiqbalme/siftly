# m5_peers — integration tests: suggest, compare, persist, read back (FR-7, FR-8, FR-22).

from collections.abc import Iterator
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import settings
from app.core.db import get_db
from app.main import create_app
from app.modules.m2_validation.api import validate_company
from app.modules.m2_validation.models import (
    CompanyRow,
    ExchangeRow,
    FinancialStatementRow,
    InstrumentRow,
    MarketRow,
    PeerComparisonRow,
    PriceBarRow,
)
from tests.unit.m3_analysis.example_inputs import (
    EXAMPLE_CURRENT,
    EXAMPLE_PRIOR,
    EXAMPLE_PRIOR2,
)

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]
TARGET_ID = "sec:0000000001"
PEER1_ID = "sec:0000000002"
PEER2_ID = "sec:0000000003"
PEER3_ID = "sec:0000000004"
OTHER_ID = "sec:0000000005"
PEER4_ID = "sec:0000000006"
NOSTMT_ID = "sec:0000000007"

# Per-company current-period net income (revenue is 1000 for all), so the
# net margins differ by hand: target 0.12, peer1 0.06, peer2 0.10, peer3 0.20.
CURRENT_NET_INCOME = {
    TARGET_ID: Decimal("120"),
    PEER1_ID: Decimal("60"),
    PEER2_ID: Decimal("100"),
    PEER3_ID: Decimal("200"),
    OTHER_ID: Decimal("120"),
    PEER4_ID: Decimal("150"),
}
CLOSES = {
    TARGET_ID: [Decimal("90"), Decimal("100"), Decimal("120")],
    PEER1_ID: [Decimal("45"), Decimal("50"), Decimal("60")],
    PEER2_ID: [Decimal("80"), Decimal("90"), Decimal("100")],
    PEER3_ID: [Decimal("100"), Decimal("105"), Decimal("110")],
    OTHER_ID: [Decimal("90"), Decimal("100"), Decimal("120")],
    PEER4_ID: [Decimal("70"), Decimal("80")],
}
FISCAL_MONTHS = {
    TARGET_ID: 9,
    PEER1_ID: 9,
    PEER2_ID: 9,
    PEER3_ID: 12,
    OTHER_ID: 12,
    PEER4_ID: 9,
    NOSTMT_ID: 9,
}
SECTORS = {
    TARGET_ID: "Technology",
    PEER1_ID: "Technology",
    PEER2_ID: "Technology",
    PEER3_ID: "Technology",
    OTHER_ID: "Health Care",
    PEER4_ID: "Technology",
    NOSTMT_ID: "Technology",
}
TICKERS = {
    TARGET_ID: "TEST",
    PEER1_ID: "TEST1",
    PEER2_ID: "TEST2",
    PEER3_ID: "TEST3",
    OTHER_ID: "TEST5",
    PEER4_ID: "TEST4",
    NOSTMT_ID: "TEST6",
}


@pytest.fixture
def m5_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    """Provide an Alembic-migrated SQLite DB and TestClient for M5 flow tests."""
    db_file = tmp_path / "m5_peers_integration.db"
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


def _seed_company(
    db: Session, company_id: str, *, with_statements: bool = True, short_history: bool = False
) -> None:
    """Seed one TEST company with annual statements and price bars."""
    db.add(
        CompanyRow(
            id=company_id,
            name=f"Test Synthetic {company_id[-1]}",
            sector=SECTORS[company_id],
            market_code="US",
            fiscal_year_end_month=FISCAL_MONTHS[company_id],
            external_ids={"sec_cik": company_id, "ticker": TICKERS[company_id]},
        )
    )
    db.add(
        InstrumentRow(
            id=f"us:XNAS:{TICKERS[company_id]}",
            company_id=company_id,
            ticker=TICKERS[company_id],
            exchange_mic="XNAS",
            currency="USD",
        )
    )
    if not with_statements:
        return
    periods = (
        (date(2022, 9, 30), EXAMPLE_PRIOR2, "stmt-2022"),
        (date(2023, 9, 30), EXAMPLE_PRIOR, "stmt-2023"),
        (date(2024, 9, 30), EXAMPLE_CURRENT, "stmt-2024"),
    )
    if short_history:
        periods = periods[:2]
    for period_end, items, statement_id in periods:
        statement_items = dict(items)
        if period_end == date(2024, 9, 30):
            statement_items["net_income"] = CURRENT_NET_INCOME[company_id]
        db.add(
            FinancialStatementRow(
                id=f"{statement_id}-{company_id[-1]}",
                company_id=company_id,
                filing_type="10-K",
                period_end=period_end,
                period_type="annual",
                currency="USD",
                provider="SEC_EDGAR",
                filing_reference=f"accn-{statement_id}-{company_id[-1]}",
                filed_at=datetime(period_end.year, 10, 15, tzinfo=UTC),
                items={key: str(value) for key, value in statement_items.items()},
            )
        )
    trade_dates = [date(2022, 9, 30), date(2023, 9, 29), date(2024, 9, 27)]
    if short_history:
        trade_dates = trade_dates[:2]
    for trade_date, close in zip(trade_dates, CLOSES[company_id], strict=True):
        if company_id == PEER3_ID and trade_date == date(2024, 9, 27):
            trade_date = date(2024, 9, 26)
        db.add(
            PriceBarRow(
                id=f"us:XNAS:{TICKERS[company_id]}:{trade_date.isoformat()}:SYNTHETIC",
                instrument_id=f"us:XNAS:{TICKERS[company_id]}",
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


def _seed_all(db: Session) -> None:
    """Seed the market, exchange, and every TEST company."""
    db.add(MarketRow(code="US", name="United States", currency="USD"))
    db.add(ExchangeRow(mic="XNAS", name="NASDAQ", market_code="US"))
    for company_id in (TARGET_ID, PEER1_ID, PEER2_ID, PEER3_ID, OTHER_ID):
        _seed_company(db, company_id)
    _seed_company(db, PEER4_ID, short_history=True)
    _seed_company(db, NOSTMT_ID, with_statements=False)
    db.commit()
    for company_id in (TARGET_ID, PEER1_ID, PEER2_ID, PEER3_ID, PEER4_ID):
        report = validate_company(db, company_id)
        assert report.passed is True


def _metric(body: dict, metric_id: str) -> dict:
    """Pick one metric comparison out of a comparison response body."""
    comparisons = body["comparison"]["comparisons"]
    return next(item for item in comparisons if item["metric_id"] == metric_id)


def test_suggest_peers_lists_same_sector_only(
    m5_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Suggestions list same-sector companies by id, excluding the target."""
    client, testing_session = m5_env
    with testing_session() as db:
        _seed_all(db)

    response = client.get(f"/api/v1/peers/companies/{TARGET_ID}/suggestions")
    assert response.status_code == 200
    assert [company["company_id"] for company in response.json()] == [
        PEER1_ID,
        PEER2_ID,
        PEER3_ID,
        PEER4_ID,
        NOSTMT_ID,
    ]
    assert all(company["sector"] == "Technology" for company in response.json())
    assert TARGET_ID not in [company["company_id"] for company in response.json()]
    assert OTHER_ID not in [company["company_id"] for company in response.json()]


def test_suggest_peers_unknown_company_is_404(
    m5_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Suggesting peers for an unknown company is a 404."""
    client, _testing_session = m5_env
    response = client.get("/api/v1/peers/companies/does-not-exist/suggestions")
    assert response.status_code == 404
    assert response.json()["error"] == "not_found"


def test_compare_persist_and_read_back(
    m5_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """POST compares + persists 26 metrics; GET reads the same comparison back."""
    client, testing_session = m5_env
    with testing_session() as db:
        _seed_all(db)

    response = client.post(
        f"/api/v1/peers/companies/{TARGET_ID}",
        json={"peer_company_ids": [PEER1_ID, PEER2_ID, PEER3_ID]},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["snapshot_id"]
    comparison = body["comparison"]
    assert comparison["target_company_id"] == TARGET_ID
    assert comparison["peer_company_ids"] == [PEER1_ID, PEER2_ID, PEER3_ID]
    assert len(comparison["comparisons"]) == 26
    assert [item["metric_id"] for item in comparison["comparisons"]] == [
        f"MET-{index:03d}" for index in range(1, 27)
    ]

    net_margin = _metric(body, "MET-005")
    assert net_margin["status"] == "comparable"
    assert Decimal(net_margin["peer_median"]) == Decimal("0.1")
    assert Decimal(net_margin["peer_min"]) == Decimal("0.06")
    assert Decimal(net_margin["peer_max"]) == Decimal("0.2")
    assert net_margin["target_position"] == "above_median"
    assert net_margin["evidence"]["inputs"]["target_value"] == "0.12"
    assert net_margin["evidence"]["inputs"]["difference"] == "0.02"
    assert net_margin["evidence"]["output_label"] == "system_calculated"
    assert [value["ticker"] for value in net_margin["peer_values"]] == [
        "TEST1",
        "TEST2",
        "TEST3",
    ]
    # Peer3 has fiscal year-end December (target: September) and a different
    # market-data date, so the mismatch flag is set.
    assert net_margin["fiscal_year_mismatch_flagged"] is True
    assert "rank" not in response.text.lower()
    assert "best" not in response.text.lower()

    with testing_session() as db:
        rows = list(db.scalars(select(PeerComparisonRow)).all())
        assert len(rows) == 26

    fetched = client.get(f"/api/v1/peers/companies/{TARGET_ID}")
    assert fetched.status_code == 200
    assert fetched.json()["comparison_id"] == comparison["comparison_id"]
    assert Decimal(_metric({"comparison": fetched.json()}, "MET-005")["peer_median"]) == Decimal(
        "0.1"
    )

    missing = client.get("/api/v1/peers/companies/does-not-exist")
    assert missing.status_code == 404
    assert missing.json()["error"] == "not_found"


def test_compare_with_two_peers_is_insufficient(
    m5_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Two peers are below the minimum of 3: every metric is insufficient_peers."""
    client, testing_session = m5_env
    with testing_session() as db:
        _seed_all(db)

    response = client.post(
        f"/api/v1/peers/companies/{TARGET_ID}",
        json={"peer_company_ids": [PEER1_ID, PEER2_ID]},
    )
    assert response.status_code == 201
    for item in response.json()["comparison"]["comparisons"]:
        assert item["status"] == "insufficient_peers"
        assert item["peer_median"] is None
        assert "2 eligible peer(s) of 2 supplied" in item["reason"]


def test_compare_rejects_unknown_self_and_duplicate_peers(
    m5_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Unknown peer is 404; the target as its own peer and repeats are 422."""
    client, testing_session = m5_env
    with testing_session() as db:
        _seed_all(db)

    unknown = client.post(
        f"/api/v1/peers/companies/{TARGET_ID}",
        json={"peer_company_ids": [PEER1_ID, "does-not-exist"]},
    )
    assert unknown.status_code == 404
    assert unknown.json()["error"] == "not_found"

    own = client.post(
        f"/api/v1/peers/companies/{TARGET_ID}",
        json={"peer_company_ids": [PEER1_ID, TARGET_ID]},
    )
    assert own.status_code == 422
    assert own.json()["error"] == "validation_error"

    duplicate = client.post(
        f"/api/v1/peers/companies/{TARGET_ID}",
        json={"peer_company_ids": [PEER1_ID, PEER1_ID, PEER2_ID]},
    )
    assert duplicate.status_code == 422
    assert duplicate.json()["error"] == "validation_error"


def test_compare_company_with_no_statements_is_422(
    m5_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A company with no validated statements has no period to compare at."""
    client, testing_session = m5_env
    with testing_session() as db:
        _seed_all(db)

    response = client.post(
        f"/api/v1/peers/companies/{NOSTMT_ID}",
        json={"peer_company_ids": [PEER1_ID, PEER2_ID, PEER3_ID]},
    )
    assert response.status_code == 422
    assert response.json()["error"] == "insufficient_data"


def test_peer_matched_on_latest_available_period_is_flagged(
    m5_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A peer with no 2024 result is matched on 2023 and flagged."""
    client, testing_session = m5_env
    with testing_session() as db:
        _seed_all(db)

    response = client.post(
        f"/api/v1/peers/companies/{TARGET_ID}",
        json={"peer_company_ids": [PEER1_ID, PEER2_ID, PEER4_ID]},
    )
    assert response.status_code == 201
    net_margin = _metric(response.json(), "MET-005")
    assert net_margin["status"] == "comparable"
    assert net_margin["fiscal_year_mismatch_flagged"] is True
    peer4_value = next(
        value for value in net_margin["peer_values"] if value["company_id"] == PEER4_ID
    )
    assert peer4_value["period_end"] == "2023-09-30"
    assert peer4_value["price_date"] == "2023-09-29"


def test_compare_refuses_an_invalid_statement(
    m5_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A statement that fails validation never reaches a comparison."""
    client, testing_session = m5_env
    with testing_session() as db:
        _seed_all(db)
        db.add(
            FinancialStatementRow(
                id="stmt-2025-bad",
                company_id=TARGET_ID,
                filing_type="10-K",
                period_end=date(2025, 9, 30),
                period_type="annual",
                currency="USD",
                provider="SEC_EDGAR",
                filing_reference="accn-stmt-2025-bad",
                filed_at=datetime(2025, 10, 15, tzinfo=UTC),
                items={"revenue": "-10", "net_income": "5"},
            )
        )
        db.commit()
        report = validate_company(db, TARGET_ID)
        assert report.passed is False

    response = client.post(
        f"/api/v1/peers/companies/{TARGET_ID}",
        json={"peer_company_ids": [PEER1_ID, PEER2_ID, PEER3_ID]},
    )
    assert response.status_code == 201
    net_margin = _metric(response.json(), "MET-005")
    assert net_margin["status"] == "comparable"
    assert net_margin["peer_values"][0]["period_end"] == "2024-09-30"


def test_second_run_supersedes_first_without_editing_rows(
    m5_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A second run writes new rows; read-back returns the latest run."""
    client, testing_session = m5_env
    with testing_session() as db:
        _seed_all(db)

    first = client.post(
        f"/api/v1/peers/companies/{TARGET_ID}",
        json={"peer_company_ids": [PEER1_ID, PEER2_ID, PEER3_ID]},
    )
    second = client.post(
        f"/api/v1/peers/companies/{TARGET_ID}",
        json={"peer_company_ids": [PEER1_ID, PEER2_ID, PEER4_ID]},
    )
    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["snapshot_id"] != second.json()["snapshot_id"]

    with testing_session() as db:
        rows = list(db.scalars(select(PeerComparisonRow)).all())
        assert len(rows) == 52

    fetched = client.get(f"/api/v1/peers/companies/{TARGET_ID}")
    assert fetched.status_code == 200
    assert fetched.json()["peer_company_ids"] == [PEER1_ID, PEER2_ID, PEER4_ID]


def test_interleaved_m3_m4_and_m5_runs_each_read_back_their_own_latest(
    m5_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """M3, M4 and M5 share analysis_snapshots: no run hides another's latest."""
    client, testing_session = m5_env
    with testing_session() as db:
        _seed_all(db)

    analysis = client.post(f"/api/v1/analysis/companies/{TARGET_ID}")
    assert analysis.status_code == 201
    assert len(analysis.json()["results"]) == 78

    peers = client.post(
        f"/api/v1/peers/companies/{TARGET_ID}",
        json={"peer_company_ids": [PEER1_ID, PEER2_ID, PEER3_ID]},
    )
    assert peers.status_code == 201
    assert len(peers.json()["comparison"]["comparisons"]) == 26

    risk = client.post(f"/api/v1/risk/companies/{TARGET_ID}")
    assert risk.status_code == 201
    assert len(risk.json()["findings"]) == 8

    # The M4 run must not hide the M3 or M5 runs.
    fetched_analysis = client.get(f"/api/v1/analysis/companies/{TARGET_ID}")
    assert fetched_analysis.status_code == 200
    assert len(fetched_analysis.json()) == 78
    fetched_peers = client.get(f"/api/v1/peers/companies/{TARGET_ID}")
    assert fetched_peers.status_code == 200
    assert len(fetched_peers.json()["comparisons"]) == 26

    # A later M3 run must not hide the M4 or M5 runs, and vice versa.
    again = client.post(f"/api/v1/analysis/companies/{TARGET_ID}")
    assert again.status_code == 201
    fetched_risk = client.get(f"/api/v1/risk/companies/{TARGET_ID}")
    assert fetched_risk.status_code == 200
    assert len(fetched_risk.json()) == 8
    fetched_peers = client.get(f"/api/v1/peers/companies/{TARGET_ID}")
    assert fetched_peers.status_code == 200
    assert len(fetched_peers.json()["comparisons"]) == 26

    peers_again = client.post(
        f"/api/v1/peers/companies/{TARGET_ID}",
        json={"peer_company_ids": [PEER1_ID, PEER2_ID, PEER3_ID]},
    )
    assert peers_again.status_code == 201
    fetched_analysis = client.get(f"/api/v1/analysis/companies/{TARGET_ID}")
    assert fetched_analysis.status_code == 200
    assert len(fetched_analysis.json()) == 78
    fetched_risk = client.get(f"/api/v1/risk/companies/{TARGET_ID}")
    assert fetched_risk.status_code == 200
    assert len(fetched_risk.json()) == 8


def test_latest_comparison_with_no_run_is_404(
    m5_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """GET latest for a known company with no comparison run yet is a 404
    (verification top-up: the read-back None path had no test)."""
    client, testing_session = m5_env
    with testing_session() as db:
        _seed_all(db)

    response = client.get(f"/api/v1/peers/companies/{TARGET_ID}")
    assert response.status_code == 404
    assert response.json()["error"] == "not_found"
