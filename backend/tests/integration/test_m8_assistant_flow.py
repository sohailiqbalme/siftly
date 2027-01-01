# m8_assistant — integration tests: ask a real question end to end from
# seeded TEST data through M7 verification, voice, history and the login gate
# (FR-12, FR-13, FR-16, FR-17, FR-19.9, FR-22).

import base64
from collections.abc import Iterator
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine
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
    PriceBarRow,
)
from app.modules.m3_analysis.api import calculate_and_persist_metrics
from app.modules.m4_risk.api import evaluate_and_persist_rules
from app.modules.m8_assistant import api as m8_api
from app.modules.m8_assistant.adapters.fake_speech_adapter import FakeSpeechAdapter
from app.modules.m11_accounts.api import get_auth_rate_limiter
from app.modules.m11_accounts.domain.rate_limiter import AuthLimitsConfig, AuthRateLimiter
from tests.unit.m3_analysis.example_inputs import EXAMPLE_CURRENT, EXAMPLE_PRIOR

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]
TARGET_ID = "sec:0000000001"
PEER_IDS = ("sec:0000000002", "sec:0000000003", "sec:0000000004")
NOSTMT_ID = "sec:0000000005"


@pytest.fixture
def m8_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    """Provide an Alembic-migrated SQLite DB and TestClient for M8 flow tests."""
    db_file = tmp_path / "m8_assistant_integration.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)

    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    rate_limiter = AuthRateLimiter(
        AuthLimitsConfig(
            login_max_requests=50,
            login_window_seconds=900.0,
            lockout_max_failed_attempts=5,
            lockout_minutes=15,
            reset_max_requests=20,
            reset_window_seconds=3600.0,
        )
    )

    app = create_app()

    def override_get_db() -> Iterator[Session]:
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_auth_rate_limiter] = lambda: rate_limiter
    with TestClient(app) as client:
        yield client, testing_session
    engine.dispose()


def _seed_company(db: Session, company_id: str, *, with_statements: bool = True) -> None:
    """Seed one TEST company with annual statements and price bars."""
    db.add(
        CompanyRow(
            id=company_id,
            name=f"Test Synthetic {company_id[-1]}",
            sector="Technology",
            market_code="US",
            fiscal_year_end_month=9,
            external_ids={"sec_cik": company_id, "ticker": f"TEST{company_id[-1]}"},
        )
    )
    db.add(
        InstrumentRow(
            id=f"us:XNAS:TEST{company_id[-1]}",
            company_id=company_id,
            ticker=f"TEST{company_id[-1]}",
            exchange_mic="XNAS",
            currency="USD",
        )
    )
    if not with_statements:
        return
    for period_end, items, statement_id in (
        (date(2023, 9, 30), EXAMPLE_PRIOR, "stmt-2023"),
        (date(2024, 9, 30), EXAMPLE_CURRENT, "stmt-2024"),
    ):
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
                items={key: str(value) for key, value in items.items()},
            )
        )
    for trade_date, close in (
        (date(2023, 9, 29), Decimal("100")),
        (date(2024, 9, 27), Decimal("120")),
    ):
        db.add(
            PriceBarRow(
                id=f"us:XNAS:TEST{company_id[-1]}:{trade_date.isoformat()}:SYNTHETIC",
                instrument_id=f"us:XNAS:TEST{company_id[-1]}",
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
    """Seed the market, exchange, and TEST companies; validate them all."""
    db.add(MarketRow(code="US", name="United States", currency="USD"))
    db.add(ExchangeRow(mic="XNAS", name="NASDAQ", market_code="US"))
    _seed_company(db, TARGET_ID)
    for peer_id in PEER_IDS:
        _seed_company(db, peer_id)
    _seed_company(db, NOSTMT_ID, with_statements=False)
    db.commit()
    for company_id in (TARGET_ID, *PEER_IDS):
        report = validate_company(db, company_id)
        assert report.passed is True
    calculate_and_persist_metrics(db, TARGET_ID)
    evaluate_and_persist_rules(db, TARGET_ID)


def _register_and_login(client: TestClient, *, email: str) -> str:
    """Register and log in one TEST user; return the user id."""
    reg = client.post(
        "/api/v1/auth/register",
        json={"name": "Test User", "email": email, "password": "test-password-123"},
    )
    assert reg.status_code == 201, reg.text
    user_id = str(reg.json()["user"]["id"])
    login = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "test-password-123"}
    )
    assert login.status_code == 200, login.text
    return user_id


def test_ask_metric_question_end_to_end(
    m8_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A metric question is answered with a cited, verified answer (M8-02)."""
    client, testing_session = m8_env
    with testing_session() as db:
        _seed_all(db)
    _register_and_login(client, email="user-a@example.com")
    response = client.post(
        f"/api/v1/assistant/companies/{TARGET_ID}/ask",
        json={"question": "What is the net margin?"},
    )
    assert response.status_code == 200, response.text
    assert response.headers["X-Request-Id"]
    body = response.json()
    assert body["answer"]["mode"] == "deterministic_fallback"
    # Target net margin: 120 / 1000 = 0.12, shown in plain form.
    assert "12.0%" in body["answer"]["answer_text"]
    assert "Net margin" in body["answer"]["answer_text"]
    assert "MET-005" not in body["answer"]["answer_text"]
    assert "30 September 2024" in body["answer"]["answer_text"]
    assert "SEC EDGAR" in body["answer"]["answer_text"]
    assert body["answer"]["notice_key"] == "app.educationalNotice"
    assert all(check["supported"] for check in body["answer"]["claims"])
    assert body["answer"]["cited_evidence"]
    assert body["history_id"]
    assert body["input_method"] == "typed"


def test_ask_history_round_trip_and_isolation(
    m8_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """History is saved per user and readable only by its owner (M8-04, FR-19.9)."""
    client, testing_session = m8_env
    with testing_session() as db:
        _seed_all(db)
    _register_and_login(client, email="user-a@example.com")
    first = client.post(
        f"/api/v1/assistant/companies/{TARGET_ID}/ask",
        json={"question": "What is the net margin?"},
    )
    assert first.status_code == 200, first.text
    entry_a = first.json()["history_id"]
    client.cookies.clear()
    _register_and_login(client, email="user-b@example.com")
    second = client.post(
        f"/api/v1/assistant/companies/{TARGET_ID}/ask",
        json={"question": "What are the findings?"},
    )
    assert second.status_code == 200, second.text
    entry_b = second.json()["history_id"]

    history_b = client.get("/api/v1/assistant/history")
    assert history_b.status_code == 200, history_b.text
    assert [entry["id"] for entry in history_b.json()] == [entry_b]
    assert history_b.json()[0]["question"] == "What are the findings?"

    other_entry = client.get(f"/api/v1/assistant/history/{entry_a}")
    assert other_entry.status_code == 404
    own_entry = client.get(f"/api/v1/assistant/history/{entry_b}")
    assert own_entry.status_code == 200, own_entry.text
    assert own_entry.json()["answer"]["mode"] == "deterministic_fallback"


def test_ask_anonymous_caller_is_refused(
    m8_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """An anonymous caller cannot ask or read history (FR-19.9)."""
    client, testing_session = m8_env
    with testing_session() as db:
        _seed_all(db)
    ask = client.post(
        f"/api/v1/assistant/companies/{TARGET_ID}/ask",
        json={"question": "What is the net margin?"},
    )
    assert ask.status_code == 401
    assert ask.json()["error"] == "unauthorized"
    history = client.get("/api/v1/assistant/history")
    assert history.status_code == 401


def test_ask_out_of_scope_question_is_declined(
    m8_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """An advice question is declined over HTTP (M8-03)."""
    client, testing_session = m8_env
    with testing_session() as db:
        _seed_all(db)
    _register_and_login(client, email="user-a@example.com")
    response = client.post(
        f"/api/v1/assistant/companies/{TARGET_ID}/ask",
        json={"question": "Should I buy this company?"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["answer"]["mode"] == "scope_declined"
    assert "buy, sell or hold advice" in body["answer"]["answer_text"]
    assert body["history_id"]


def test_ask_spoken_question_end_to_end(
    m8_env: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A spoken question is answered with the same verified text (FR-16).

    The fake speech adapter is injected at the default-adapter seam:
    the runtime default is Groq Whisper, which tests never call.
    """
    monkeypatch.setattr(m8_api, "build_default_speech_adapter", lambda: FakeSpeechAdapter())
    client, testing_session = m8_env
    with testing_session() as db:
        _seed_all(db)
    _register_and_login(client, email="user-a@example.com")
    audio = base64.b64encode(b"\x1a\x45\xdf\xa3synthetic-webm-audio").decode("ascii")
    response = client.post(
        f"/api/v1/assistant/companies/{TARGET_ID}/voice",
        json={"audio_base64": audio},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["answer"]["mode"] == "deterministic_fallback"
    assert "12.0%" in body["answer"]["answer_text"]
    assert body["input_method"] == "spoken"
    assert body["speak_text"] == body["answer"]["answer_text"]
    assert body["audio_base64"] is None


def test_ask_urdu_answer_end_to_end(
    m8_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A Urdu answer carries Urdu text with plain figures and sources (FR-17)."""
    client, testing_session = m8_env
    with testing_session() as db:
        _seed_all(db)
    _register_and_login(client, email="user-a@example.com")
    response = client.post(
        f"/api/v1/assistant/companies/{TARGET_ID}/ask",
        json={"question": "What is the net margin?", "language": "ur"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["answer"]["mode"] == "deterministic_fallback"
    assert body["answer"]["language"] == "ur"
    assert "برائے" in body["answer"]["answer_text"]
    assert "12.0%" in body["answer"]["answer_text"]
    assert "خالص منافع کا تناسب" in body["answer"]["answer_text"]
    assert "MET-005" not in body["answer"]["answer_text"]
    assert "SEC EDGAR" in body["answer"]["answer_text"]


def test_ask_comparison_end_to_end(
    m8_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A comparison question compares with the suggested peers (M8-02)."""
    client, testing_session = m8_env
    with testing_session() as db:
        _seed_all(db)
    _register_and_login(client, email="user-a@example.com")
    response = client.post(
        f"/api/v1/assistant/companies/{TARGET_ID}/ask",
        json={"question": "Compare the net margin with peers."},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["answer"]["mode"] == "deterministic_fallback"
    assert "peer median" in body["answer"]["answer_text"]
    assert "12.0%" in body["answer"]["answer_text"]


def test_ask_company_with_no_validated_data_answers_prerequisite(
    m8_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """No validated statements: prerequisite answer, not a bare 422."""
    client, testing_session = m8_env
    with testing_session() as db:
        _seed_all(db)
    _register_and_login(client, email="user-a@example.com")
    response = client.post(
        f"/api/v1/assistant/companies/{NOSTMT_ID}/ask",
        json={"question": "What is the net margin?"},
    )
    assert response.status_code == 200, response.text
    assert "no validated statements" in response.json()["answer"]["answer_text"]


def test_ask_unknown_company_is_404(
    m8_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """An unknown company returns 404 (M8-08)."""
    client, testing_session = m8_env
    with testing_session() as db:
        _seed_all(db)
    _register_and_login(client, email="user-a@example.com")
    response = client.post(
        "/api/v1/assistant/companies/no-such-company/ask",
        json={"question": "What is the net margin?"},
    )
    assert response.status_code == 404
    assert response.json()["error"] == "not_found"


def test_voice_endpoint_with_invalid_base64_audio_is_422(
    m8_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """m-T03: invalid base64 audio at the voice endpoint is 422 (m8 router:65)."""
    client, testing_session = m8_env
    with testing_session() as db:
        _seed_all(db)
    _register_and_login(client, email="user-a@example.com")
    response = client.post(
        f"/api/v1/assistant/companies/{TARGET_ID}/voice",
        json={"audio_base64": "!!!not-base64!!!", "language": "en"},
    )
    assert response.status_code == 422
    assert response.json()["error"] == "validation_error"


def test_voice_endpoint_without_groq_key_is_503_bilingual(
    m8_env: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No GROQ_API_KEY: voice fails closed, never a fake transcript (FR-16)."""
    monkeypatch.setattr(settings, "groq_api_key", SecretStr(""))
    client, testing_session = m8_env
    with testing_session() as db:
        _seed_all(db)
    _register_and_login(client, email="user-voice@example.com")
    audio = base64.b64encode(b"\x1a\x45\xdf\xa3synthetic-webm-audio").decode("ascii")
    response = client.post(
        f"/api/v1/assistant/companies/{TARGET_ID}/voice",
        json={"audio_base64": audio},
    )
    assert response.status_code == 503, response.text
    body = response.json()
    assert body["error"] == "provider_unavailable"
    assert body["message"]
    assert body["message_ur"]
    assert body["request_id"]


def test_ask_end_to_end_with_gemini_to_groq_failover(
    m8_env: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """End-to-end HTTP /ask uses Gemini->Groq failover and verifies the response (FR-11, FR-12)."""
    import json

    import httpx

    from app.modules.m7_explain_verify import api as m7_api
    from app.modules.m7_explain_verify.adapters.failover_llm_adapter import FailoverLlmAdapter
    from app.modules.m7_explain_verify.adapters.gemini_llm_adapter import GeminiLlmAdapter
    from app.modules.m7_explain_verify.adapters.groq_llm_adapter import GroqLlmAdapter
    from app.modules.m7_explain_verify.adapters.provider_config import load_llm_settings

    client, testing_session = m8_env
    with testing_session() as db:
        _seed_all(db)
    _register_and_login(client, email="user-llm@example.com")

    llm = load_llm_settings()
    seen_providers: list[str] = []

    def gemini_timeout(request: httpx.Request) -> httpx.Response:
        seen_providers.append("gemini")
        raise httpx.ReadTimeout("timed out", request=request)

    def groq_answer(request: httpx.Request) -> httpx.Response:
        seen_providers.append("groq")
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "statements": [
                                        {
                                            "kind": "number",
                                            "text": (
                                                "Net margin for 2024-09-30 was 12.0% "
                                                "based on SEC_EDGAR data."
                                            ),
                                            "value": "0.120000",
                                            "evidence_index": 0,
                                        },
                                        {
                                            "kind": "plain",
                                            "text": (
                                                "This reflects the share of revenue kept "
                                                "as net profit."
                                            ),
                                        },
                                    ]
                                }
                            )
                        }
                    }
                ],
                "usage": {"prompt_tokens": 150, "completion_tokens": 45},
                "model": "openai/gpt-oss-120b",
            },
        )

    adapter = FailoverLlmAdapter(
        [
            GeminiLlmAdapter(
                llm,
                "test-gemini-key",
                http_client=httpx.Client(transport=httpx.MockTransport(gemini_timeout)),
            ),
            GroqLlmAdapter(
                llm,
                "test-groq-key",
                http_client=httpx.Client(transport=httpx.MockTransport(groq_answer)),
            ),
        ],
        llm,
    )
    monkeypatch.setattr(m7_api, "build_default_llm_adapter", lambda: adapter)

    response = client.post(
        f"/api/v1/assistant/companies/{TARGET_ID}/ask",
        json={"question": "What is the net margin?"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert seen_providers == ["gemini", "groq"]
    assert body["answer"]["mode"] == "llm_verified"
    assert "share of revenue kept as net profit" in body["answer"]["answer_text"]
    assert "12.0%" in body["answer"]["answer_text"]
    assert body["answer"]["cited_evidence"]
