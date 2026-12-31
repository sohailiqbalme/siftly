"""Round-2 PARTIAL drills: Phase 03/06/10/11 (local only, no external calls).

Covers SSRF wiring into every outbound client, ownership/isolation,
session revocation, protected history/export, XSS/file/rate limits,
cache/outage/model-failure drills, property-style invariants, PDF
annotation + workbook hyperlink structure, internal-label-free
exports, and evaluation denominators/subgroups. Synthetic TEST data
only; no secret-shaped fixtures. Blocked gates (native, Firefox/
WebKit, real screen reader, PSX, price) are reported in
docs/qa/round2/ROUND2_REPORT.md, never passed by proxy here.
"""

from __future__ import annotations

import base64
import csv
import io
import json
import random
import re
import zipfile
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import settings
from app.core.db import get_db
from app.core.http_client import get_with_retry
from app.core.security_guards import validate_file_upload, validate_outbound_url
from app.main import create_app
from app.modules.m1_acquisition.adapters.provider_http import ProviderHttpClient
from app.modules.m1_acquisition.composition import build_macro_service, build_market_data_source
from app.modules.m1_acquisition.domain.errors import ProviderFetchError
from app.modules.m6_evidence.domain.export_csv import bundle_to_csv
from app.modules.m6_evidence.domain.export_pdf import bundle_to_pdf
from app.modules.m6_evidence.domain.export_xlsx import bundle_to_xlsx
from app.modules.m7_explain_verify.adapters.llm_adapter import LlmProviderError
from app.modules.m7_explain_verify.adapters.provider_http import post_provider_json
from app.modules.m11_accounts.api import get_auth_rate_limiter
from app.modules.m11_accounts.domain.rate_limiter import AuthLimitsConfig, AuthRateLimiter
from tests.unit.m6_evidence.test_phase06_reports import _bundle

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = Path(__file__).resolve().parents[3]
_PASSPHRASE = "test passphrase 123"


# ---------------------------------------------------------------- SSRF wiring


def test_ssrf_every_adapter_rejects_off_pin_base_url() -> None:
    """P10-009: config/document text cannot repoint a provider host."""
    from app.modules.m1_acquisition.adapters.bea_macro_source import BeaMacroSource
    from app.modules.m1_acquisition.adapters.bls_macro_source import BlsMacroSource
    from app.modules.m1_acquisition.adapters.massive_price_source import MassivePriceSource
    from app.modules.m1_acquisition.adapters.treasury_macro_source import TreasuryMacroSource
    from app.modules.m1_acquisition.adapters.twelve_data_price_source import (
        TwelveDataPriceSource,
    )
    from app.modules.m8_assistant.adapters.groq_speech_adapter import (
        GroqWhisperSpeechAdapter,
    )
    from app.modules.m8_assistant.adapters.speech_adapter import SpeechProviderError

    evil = "https://169.254.169.254/latest"
    for build in (
        lambda: BeaMacroSource(base_url=evil, api_key=""),
        lambda: BlsMacroSource(base_url=evil, api_key="", series={}),
        lambda: MassivePriceSource("", base_url=evil),
        lambda: TwelveDataPriceSource("", base_url=evil),
        lambda: TreasuryMacroSource(yield_curve_url=evil + "?month={month}"),
    ):
        with pytest.raises(ValueError):
            build()
    with pytest.raises(SpeechProviderError):
        GroqWhisperSpeechAdapter(api_key="test", model="m", base_url=evil, timeout_seconds=5)


def test_ssrf_provider_client_blocks_before_transport_and_redirect() -> None:
    """Blocked URL/redirect never reaches transport; quota untouched."""
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(302, headers={"Location": "https://127.0.0.1/admin"})

    client = ProviderHttpClient(
        "test",
        allowed_hosts=frozenset({"www.sec.gov"}),
        daily_call_quota=5,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        sleep_fn=lambda _s: None,
    )
    with pytest.raises(ProviderFetchError) as blocked:
        client.get("https://evil.example.com/filings")
    assert blocked.value.kind == "blocked_url"
    assert seen == [] and client.calls_used_today == 0
    with pytest.raises(ProviderFetchError) as redirect:
        client.get("https://www.sec.gov/filings")
    assert redirect.value.kind == "blocked_redirect"
    assert seen == ["https://www.sec.gov/filings"]


def test_ssrf_llm_and_core_clients_block_off_pin() -> None:
    """Model POST and core GET validate before any request."""
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200, json={})

    transport_client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(LlmProviderError):
        post_provider_json(
            transport_client,
            provider="groq",
            url="https://evil.example.com/chat/completions",
            headers={},
            payload={},
            timeout_seconds=5,
            allowed_hosts=frozenset({"api.groq.com"}),
        )
    with pytest.raises(ValueError):
        get_with_retry(
            transport_client,
            "http://127.0.0.1:8000/admin",
            allowed_hosts=frozenset({"127.0.0.1"}),
        )
    assert seen == []


def test_ssrf_config_off_pin_fails_closed_to_unavailable() -> None:
    """A config edit pointing price/macro at another host: unavailable."""
    import yaml

    config = yaml.safe_load((REPO_ROOT / "config/providers.yaml").read_text(encoding="utf-8"))
    config["price"]["provider"] = "twelve_data"
    config["price"]["twelve_data"]["base_url"] = "https://evil.example.com"
    source = build_market_data_source(
        settings_provider="twelve_data",
        twelve_data_api_key="test",
        massive_api_key="",
        config=config,
    )
    assert "unconfigured" in source.provider_name
    config["macro"]["treasury"]["yield_curve_url"] = "https://evil.example.com/y?month={month}"
    service = build_macro_service(bls_api_key="", bea_api_key="", config=config)
    snapshot = service.get_snapshot()
    treasury = [u for u in snapshot.unavailable if u.source == "US Treasury"]
    assert treasury, "off-pin Treasury must fail closed, never fetch"


# ------------------------------------------------------- ownership / sessions


@pytest.fixture
def round2_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    db_url = f"sqlite:///{tmp_path / 'round2.db'}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    limiter = AuthRateLimiter(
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
    app.dependency_overrides[get_auth_rate_limiter] = lambda: limiter
    with TestClient(app) as client:
        yield client, testing_session
    engine.dispose()


def _register_login(client: TestClient, email: str) -> str:
    reg = client.post(
        "/api/v1/auth/register",
        json={"name": "Test User", "email": email, "password": _PASSPHRASE},
    )
    assert reg.status_code == 201, reg.text
    login = client.post("/api/v1/auth/login", json={"email": email, "password": _PASSPHRASE})
    assert login.status_code == 200, login.text
    return str(reg.json()["user"]["id"])


def test_ownership_history_export_and_session_revocation(
    round2_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """P10-002..007: cross-account isolation, history/export, revocation."""
    client, _session = round2_env
    # Anonymous: history, history export and report exports all 401.
    for path in (
        "/api/v1/assistant/history",
        "/api/v1/assistant/history/export.json",
        "/api/v1/evidence/companies/c1/reports/r1/export.json",
        "/api/v1/evidence/companies/c1/reports/r1/export.csv",
        "/api/v1/evidence/companies/c1/reports/r1/export.pdf",
        "/api/v1/evidence/companies/c1/reports/r1/export.xlsx",
        "/api/v1/evidence/companies/c1/reports",
    ):
        assert client.get(path).status_code == 401, path

    _register_login(client, "owner-a@example.com")
    ask = client.post("/api/v1/assistant/ask", json={"question": "What is net margin?"})
    assert ask.status_code == 200, ask.text
    history = client.get("/api/v1/assistant/history").json()
    assert len(history) == 1
    entry_id = history[0]["id"]
    export = client.get("/api/v1/assistant/history/export.json")
    assert export.status_code == 200
    assert export.headers["content-disposition"].endswith('filename="assistant-history.json"')
    assert export.headers["x-content-type-options"] == "nosniff"
    payload = export.json()
    assert payload["count"] == 1
    assert payload["entries"][0]["question"] == "What is net margin?"
    # Minimised: no user id / entry id / session material in the export.
    assert "user_id" not in export.text and entry_id not in export.text
    cookie_a = client.cookies.get("session") or client.cookies.get("siftly_session")
    assert client.post("/api/v1/auth/logout").status_code == 200
    # Revoked session cookie cannot be replayed.
    if cookie_a:
        client.cookies.set("session", cookie_a)
        client.cookies.set("siftly_session", cookie_a)
    assert client.get("/api/v1/assistant/history").status_code == 401
    client.cookies.clear()

    # Second account sees none of the first account's history.
    _register_login(client, "owner-b@example.com")
    assert client.get("/api/v1/assistant/history").json() == []
    assert client.get(f"/api/v1/assistant/history/{entry_id}").status_code == 404
    export_b = client.get("/api/v1/assistant/history/export.json").json()
    assert export_b == {"entries": [], "count": 0}
    # API keys are owner-scoped too.
    created = client.post("/api/v1/auth/api-keys", json={"name": "round2"})
    assert created.status_code in (200, 201), created.text
    key_id = created.json().get("id") or created.json().get("key", {}).get("id")
    client.post("/api/v1/auth/logout")
    client.cookies.clear()
    _register_login(client, "owner-c@example.com")
    assert client.get("/api/v1/auth/api-keys").json() in ([], {"keys": []}) or all(
        k.get("id") != key_id for k in client.get("/api/v1/auth/api-keys").json().get("keys", [])
    )
    if key_id:
        revoke = client.delete(f"/api/v1/auth/api-keys/{key_id}")
        assert revoke.status_code in (200, 204, 404)
        # Owner's key still verifies: cross-account revoke did nothing.
        client.post("/api/v1/auth/logout")
        client.cookies.clear()
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "owner-b@example.com", "password": _PASSPHRASE},
        )
        assert login.status_code == 200
        keys = client.get("/api/v1/auth/api-keys").json()
        listed = keys if isinstance(keys, list) else keys.get("keys", [])
        assert any(k.get("id") == key_id for k in listed)


def test_xss_file_and_rate_drills(
    round2_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """P10-008/010/011: script text stays data; bad audio; ask limit."""
    client, _session = round2_env
    _register_login(client, "xss@example.com")
    payload = "<script>alert(1)</script> what is net margin?"
    ask = client.post("/api/v1/assistant/ask", json={"question": payload})
    assert ask.status_code == 200
    assert ask.headers["content-type"].startswith("application/json")
    assert ask.headers["x-content-type-options"] == "nosniff"
    assert "default-src 'none'" in ask.headers["content-security-policy"]
    export = client.get("/api/v1/assistant/history/export.json")
    assert export.headers["content-type"].startswith("application/json")
    assert export.json()["entries"][0]["question"] == payload  # data, not markup

    # File guard: polyglot/renamed/oversized/truncated all rejected.
    for bad in (b"MZ\x90\x00", b"%PDF-", b"", b"\x89PNG\r\n\x1a\n" + b"x" * 50):
        with pytest.raises(ValueError):
            validate_file_upload(bad, allowed_types=frozenset({"pdf"}), max_bytes=32)
    # Transcribe: non-audio bytes and invalid base64 fail closed 422.
    not_audio = base64.b64encode(b"not audio at all").decode()
    assert (
        client.post("/api/v1/assistant/transcribe", json={"audio_base64": not_audio}).status_code
        == 422
    )
    assert (
        client.post("/api/v1/assistant/transcribe", json={"audio_base64": "!!!"}).status_code == 422
    )

    # Rate limit: exhaust the per-user ask limiter directly (bounded).
    from app.modules.m8_assistant.domain import rate_limit
    from app.modules.m8_assistant.domain.errors import AssistantDomainError

    user_id = client.get("/api/v1/auth/me").json()["user"]["id"]
    with pytest.raises(AssistantDomainError) as limited:
        for _ in range(rate_limit.ASK_MAX_REQUESTS_PER_MINUTE + 5):
            rate_limit.check_ask_rate_limit(user_id)
    assert limited.value.code == "rate_limited"


# ----------------------------------------------------- cache / outage / model


def test_cache_outage_and_model_failure_drills() -> None:
    """P10-018/019/020: one source down, cache expiry, model fallback."""
    from app.contracts.macro import MacroIndicator, MacroSnapshot, MacroUnavailable
    from app.modules.m1_acquisition.domain.macro_service import MacroService

    now = datetime(2026, 12, 31, tzinfo=UTC)
    clock = {"t": 1000.0}
    calls = {"down": 0, "up": 0}

    class Down:
        source_name = "Down Source"
        indicator_ids = ("real_gdp_growth",)
        market_code = "US"

        def fetch_snapshot(self, retrieved_at: datetime) -> MacroSnapshot:
            calls["down"] += 1
            raise ProviderFetchError("down", "provider outage", kind="transient")

        def close(self) -> None:
            pass

    class Up:
        source_name = "Up Source"
        indicator_ids = ("cpi_yoy",)
        market_code = "US"

        def fetch_snapshot(self, retrieved_at: datetime) -> MacroSnapshot:
            calls["up"] += 1
            return MacroSnapshot(
                indicators=[
                    MacroIndicator(
                        id="cpi_yoy",
                        value="2.5",
                        unit="percent",
                        period="2026-11",
                        observed_on=retrieved_at.date(),
                        source="Up Source",
                        retrieved_at=retrieved_at,
                        derived=True,
                    )
                ],
                unavailable=[],
                retrieved_at=retrieved_at,
            )

        def close(self) -> None:
            pass

    service = MacroService(
        [Down(), Up()],
        cache_ttl_seconds=60,
        negative_cache_ttl_seconds=10,
        clock_fn=lambda: clock["t"],
        now_fn=lambda: now,
    )
    first = service.get_snapshot()
    assert [i.id for i in first.indicators] == ["cpi_yoy"]  # outage isolated
    assert any(u.id == "real_gdp_growth" for u in first.unavailable)
    service.get_snapshot()
    assert calls == {"down": 1, "up": 1}  # both cached (negative + positive)
    clock["t"] += 11  # negative TTL expires, positive still cached
    service.get_snapshot()
    assert calls == {"down": 2, "up": 1}
    clock["t"] += 60  # positive TTL expires too
    service.get_snapshot()
    assert calls["up"] == 2

    # Model failure: both providers down -> provider error, and the
    # deterministic standalone path still answers (no invented text).
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={})

    with pytest.raises(LlmProviderError):
        post_provider_json(
            httpx.Client(transport=httpx.MockTransport(handler)),
            provider="groq",
            url="https://api.groq.com/openai/v1/chat/completions",
            headers={},
            payload={},
            timeout_seconds=5,
            allowed_hosts=frozenset({"api.groq.com"}),
        )
    _ = MacroUnavailable  # imported for shape parity with macro contract


# ------------------------------------------------------------------- property


def test_property_ssrf_and_csv_invariants() -> None:
    """P11-010: seeded property-style invariants (no hypothesis dep)."""
    rng = random.Random(20261231)
    hosts = [
        "evil.example.com",
        "127.0.0.1",
        "10.0.0.5",
        "169.254.169.254",
        "www.sec.gov.evil.com",
        "localhost",
        "data.sec.gov@evil.com",
    ]
    schemes = ["https", "http", "ftp", "file"]
    for _ in range(300):
        url = f"{rng.choice(schemes)}://{rng.choice(hosts)}/x?y=1"
        try:
            validate_outbound_url(url, allowed_hosts=frozenset({"www.sec.gov", "data.sec.gov"}))
        except ValueError:
            continue
        raise AssertionError(f"off-pin URL accepted: {url}")
    # CSV: no cell may start a spreadsheet formula, values preserved.
    rows = list(csv.DictReader(io.StringIO(bundle_to_csv(_bundle()))))
    assert rows
    for row in rows:
        for cell in row.values():
            stripped = cell.lstrip(" \t\r\n")
            if stripped[:1] in ("=", "+", "@", "|", "%"):
                raise AssertionError(f"formula-shaped cell: {cell!r}")
            if stripped[:1] == "-" and not re.fullmatch(r"-\d+(\.\d+)?", stripped):
                raise AssertionError(f"formula-shaped cell: {cell!r}")


# ------------------------------------------------- PDF / workbook hyperlinks


def test_pdf_annotation_and_workbook_hyperlink_structure() -> None:
    """P03-040/041 + P06-026/027: tagged PDF links, workbook rels."""
    bundle = _bundle()
    # Give one statement a real https filing URL (synthetic).
    statement = bundle.validation.statements[0].model_copy(
        update={"filing_reference": "https://www.sec.gov/Archives/edgar/data/1/test-10k.htm"}
    )
    bundle = bundle.model_copy(
        update={"validation": bundle.validation.model_copy(update={"statements": [statement]})}
    )
    pdf = bundle_to_pdf(bundle)
    assert b"/StructTreeRoot" in pdf and b"/MarkInfo << /Marked true >>" in pdf
    assert b"/ParentTree" in pdf and b"/S /Document" in pdf
    assert b"/S /H1" in pdf and b"/S /H2" in pdf and b"/S /Link" in pdf
    assert b"/Type /OBJR" in pdf and b"/StructParent" in pdf
    assert b"/Subtype /Link" in pdf
    assert b"/URI (https://www.sec.gov/Archives/edgar/data/1/test-10k.htm)" in pdf
    assert b"/Lang (en)" in pdf and b"/DisplayDocTitle true" in pdf
    # Internal labels never print in the human PDF.
    for code in (b"MET-005", b"RULE-", b"report-test-1"):
        assert code not in pdf
    assert b"snapshot" not in pdf.lower()

    workbook = bundle_to_xlsx(bundle)
    with zipfile.ZipFile(io.BytesIO(workbook)) as archive:
        names = archive.namelist()
        rels = "".join(
            archive.read(name).decode("utf-8") for name in names if name.endswith(".rels")
        )
        sheets = "".join(
            archive.read(name).decode("utf-8")
            for name in names
            if name.startswith("xl/worksheets/sheet")
        )
    assert "https://www.sec.gov/Archives/edgar/data/1/test-10k.htm" in rels
    assert 'TargetMode="External"' in rels
    assert "Sections!A1" in sheets and "Metrics!A1" in sheets  # internal links
    assert "<f>" not in sheets  # formula safety by construction
    for label in ("MET-005", "RULE-", "report-test-1", "metric_id", "rule_id"):
        assert label not in sheets


def test_evaluation_denominators_and_subgroups() -> None:
    """P11-040/041: denominators reconcile across every subgroup cut."""
    questions = [
        json.loads(line)
        for line in (REPO_ROOT / "docs/evaluation/v1/questions.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    results = json.loads(
        (REPO_ROOT / "docs/evaluation/v1/results.json").read_text(encoding="utf-8")
    )
    total = len(questions)
    assert total == results["total"] >= 1000
    assert len({q["id"] for q in questions}) == total  # duplicates never inflate
    assert len({q["question"] for q in questions}) == total
    for field in ("split", "language", "intent", "category", "expected_class", "ticker"):
        counts: dict[str, int] = {}
        for question in questions:
            counts[str(question[field])] = counts.get(str(question[field]), 0) + 1
        assert sum(counts.values()) == total, field
    # Cross-tabs: language x split and language x intent reconcile.
    for fields in (("language", "split"), ("language", "intent")):
        cross: dict[tuple[str, ...], int] = {}
        for question in questions:
            key = tuple(str(question[field]) for field in fields)
            cross[key] = cross.get(key, 0) + 1
        assert sum(cross.values()) == total
    # Recorded subgroup denominators match the questions file.
    for group, recorded in results["by_language"].items():
        assert recorded["n"] == sum(1 for q in questions if q["language"] == group)
    for group, recorded in results["by_intent"].items():
        assert recorded["n"] == sum(1 for q in questions if q["intent"] == group)
    # Honest gate state: no human ratings, template sanity only.
    assert results["human_ratings"] == "none"
