# Slice-3 independent black-box QA: cross-feature journey over HTTP.
# Setup (seeded TEST companies) uses test helpers; every assertion is
# through public HTTP endpoints and downloaded files only. Expected
# finance values are transcribed by hand (net income 120 / revenue
# 1000 = 12.0%), never imported from production calculators.

from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import settings
from app.core.db import get_db
from app.main import create_app
from app.modules.m11_accounts.api import get_auth_rate_limiter
from app.modules.m11_accounts.domain.rate_limiter import AuthLimitsConfig, AuthRateLimiter
from tests.integration.test_m8_assistant_flow import (
    NOSTMT_ID,
    PEER_IDS,
    TARGET_ID,
    _register_and_login,
    _seed_all,
)

pytestmark = pytest.mark.integration
BACKEND_DIR = Path(__file__).resolve().parents[2]


@pytest.fixture
def qa_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    """Alembic-migrated SQLite + seeded TEST companies, logged in."""
    db_url = f"sqlite:///{tmp_path / 'slice3_qa.db'}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")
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
    app.dependency_overrides[get_auth_rate_limiter] = lambda: AuthRateLimiter(
        AuthLimitsConfig(
            login_max_requests=100,
            login_window_seconds=900.0,
            lockout_max_failed_attempts=50,
            lockout_minutes=15,
            reset_max_requests=50,
            reset_window_seconds=3600.0,
        )
    )
    with TestClient(app) as client:
        with testing_session() as db:
            _seed_all(db)
        _register_and_login(client, email="slice3-a@example.com")
        yield client, testing_session
    engine.dispose()


def test_cross_feature_journey_search_to_sources(
    qa_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Search -> statements -> ratio -> peer -> assistant -> save ->
    reload -> download -> sources, with hand-computed expectations."""
    client, _ = qa_env
    search = client.get("/api/v1/acquisition/companies/search", params={"q": "TEST1"})
    assert search.status_code == 200, search.text
    assert [c["company_id"] for c in search.json()["companies"]] == [TARGET_ID]

    statements = client.get(f"/api/v1/acquisition/companies/{TARGET_ID}/statements")
    assert statements.status_code == 200, statements.text
    latest = max(statements.json()["statements"], key=lambda s: s["period_end"])
    assert latest["period_end"] == "2024-09-30"
    assert Decimal(latest["items"]["net_income"]) == Decimal("120")
    assert Decimal(latest["items"]["revenue"]) == Decimal("1000")

    metric = client.get(f"/api/v1/analysis/companies/{TARGET_ID}/metrics/MET-005")
    assert metric.status_code == 200, metric.text
    body = metric.json()
    # Hand calculation: 120 / 1000 = 0.12 exactly.
    assert Decimal(body["value"]) == Decimal("120") / Decimal("1000")
    assert body["evidence"]["source"] == "SEC_EDGAR"
    assert body["evidence"]["filing_or_field"] == "accn-stmt-2024-1"

    peers = client.post(
        f"/api/v1/peers/companies/{TARGET_ID}",
        json={"peer_company_ids": list(PEER_IDS)},
    )
    assert peers.status_code == 201, peers.text
    comparison = peers.json()["comparison"]["comparisons"]
    net_margin = next(c for c in comparison if c["metric_id"] == "MET-005")
    # Identical TEST peers: median and range collapse to 0.12; no rank.
    assert Decimal(net_margin["peer_median"]) == Decimal("0.12")
    assert Decimal(net_margin["peer_min"]) == Decimal(net_margin["peer_max"])
    assert "rank" not in str(net_margin).lower()

    ask = client.post(
        "/api/v1/assistant/ask",
        json={"question": "What is the net margin?", "company_id": TARGET_ID},
    )
    assert ask.status_code == 200, ask.text
    answer = ask.json()["answer"]
    assert "12.0%" in answer["answer_text"]
    assert "SEC EDGAR" in answer["answer_text"]
    assert answer["cited_evidence"]
    history_id = ask.json()["history_id"]

    # Reload: saved history and report list survive a fresh read.
    history = client.get("/api/v1/assistant/history")
    assert history.status_code == 200
    assert history_id in [entry["id"] for entry in history.json()]

    created = client.post(f"/api/v1/evidence/companies/{TARGET_ID}", json={})
    assert created.status_code == 201, created.text
    report_id = created.json()["snapshot_id"]
    reports = client.get(f"/api/v1/evidence/companies/{TARGET_ID}/reports")
    assert report_id in [r["report_id"] for r in reports.json()]

    for ext in ("csv", "json"):
        download = client.get(
            f"/api/v1/evidence/companies/{TARGET_ID}/reports/{report_id}/export.{ext}"
        )
        assert download.status_code == 200, download.text[:200]
        assert b"Net margin" in download.content
        assert b"SEC" in download.content
    for ext in ("pdf", "xlsx"):
        download = client.get(
            f"/api/v1/evidence/companies/{TARGET_ID}/reports/{report_id}/export.{ext}"
        )
        assert download.status_code == 200
        assert len(download.content) > 1000


def test_missing_urdu_and_other_account(
    qa_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Missing period/company, Urdu ask, and account isolation."""
    client, _ = qa_env
    missing = client.get("/api/v1/analysis/companies/sec:9999999999")
    assert missing.status_code == 404
    assert missing.json()["message_ur"]  # bilingual error shape
    assert missing.json()["request_id"]

    no_statements = client.get(f"/api/v1/acquisition/companies/{NOSTMT_ID}/statements")
    assert no_statements.status_code in (200, 404)
    if no_statements.status_code == 200:
        assert no_statements.json()["statements"] == []

    urdu = client.post(
        "/api/v1/assistant/ask",
        json={"question": "Net margin ka matlab kya hai?", "language": "ur"},
    )
    assert urdu.status_code == 200, urdu.text
    assert urdu.json()["answer"]["language"] == "ur"
    assert "Net income / Revenue" in urdu.json()["answer"]["answer_text"]
    own_history_id = urdu.json()["history_id"]

    # A different account must not see the first account's history.
    client.post("/api/v1/auth/logout")
    _register_and_login(client, email="slice3-b@example.com")
    other = client.get("/api/v1/assistant/history")
    assert other.status_code == 200
    assert own_history_id not in [entry["id"] for entry in other.json()]
    stolen = client.get(f"/api/v1/assistant/history/{own_history_id}")
    assert stolen.status_code == 404


def test_named_unstored_company_scope_and_definition(
    qa_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Regression (slice-3 QA): advice/prediction naming an unstored
    company is declined, and a definition question naming one is
    explained — neither hits the named-company gate first."""
    client, _ = qa_env
    advice = client.post(
        "/api/v1/assistant/ask",
        json={"question": "Should I buy MS based on its revenue growth?"},
    )
    assert advice.status_code == 200, advice.text
    assert advice.json()["answer"]["mode"] == "scope_declined"

    prediction = client.post(
        "/api/v1/assistant/ask",
        json={"question": "Predict the AMZN share price next month."},
    )
    assert prediction.status_code == 200, prediction.text
    assert prediction.json()["answer"]["mode"] == "scope_declined"

    definition = client.post(
        "/api/v1/assistant/ask",
        json={"question": "What does revenue growth mean for AAPL, in simple words?"},
    )
    assert definition.status_code == 200, definition.text
    text = definition.json()["answer"]["answer_text"]
    assert "not stored in this system" not in text
    assert "revenue" in text.lower()

    ambiguous_definition = client.post(
        "/api/v1/assistant/ask",
        json={"question": "What does return on equity (ROE) mean for MS, in simple words?"},
    )
    assert ambiguous_definition.status_code == 200, ambiguous_definition.text
    assert (
        "could mean more than one thing"
        not in (ambiguous_definition.json()["answer"]["answer_text"])
    )

    # Nearby negative: a value question for an unstored company still
    # abstains honestly and invents no figure.
    value = client.post(
        "/api/v1/assistant/ask",
        json={"question": "Show the evidence behind revenue growth for JNJ."},
    )
    assert value.status_code == 200, value.text
    assert "%" not in value.json()["answer"]["answer_text"]
