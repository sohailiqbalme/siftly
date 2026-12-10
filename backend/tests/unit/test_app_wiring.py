"""Review Round 2 (D1) — m-T21 HSTS header branch and m-T22 request-id fallback.

HTTP-level tests through the real FastAPI app (TestClient, in-process).
"""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import _resolve_request_id, create_app

pytestmark = pytest.mark.unit


def test_hsts_header_sent_when_secure_cookies_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """m-T21: auth_cookie_secure=True adds Strict-Transport-Security."""
    monkeypatch.setattr(settings, "auth_cookie_secure", True)
    with TestClient(create_app()) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert (
        response.headers["Strict-Transport-Security"]
        == "max-age=63072000; includeSubDomains; preload"
    )


def test_hsts_header_absent_when_secure_cookies_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """m-T21: auth_cookie_secure=False sends no HSTS header (plain-HTTP dev)."""
    monkeypatch.setattr(settings, "auth_cookie_secure", False)
    with TestClient(create_app()) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert "strict-transport-security" not in response.headers


def test_response_carries_a_generated_request_id() -> None:
    """m-T22: every response carries a non-empty X-Request-Id header."""
    with TestClient(create_app()) as client:
        response = client.get("/health")
    assert response.status_code == 200
    request_id = response.headers.get("X-Request-Id", "")
    assert request_id != ""
    assert request_id != "-"


def test_docs_disabled_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    """Security NIT: docs_url/redoc_url are disabled when app_env=production.

    m-P3-33: /openapi.json is disabled in production too — the generated
    backend/openapi.json file (FR-22) still covers the schema.
    """
    monkeypatch.setattr(settings, "app_env", "production")
    with TestClient(create_app()) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/redoc").status_code == 404
        assert client.get("/openapi.json").status_code == 404


def test_docs_enabled_in_development() -> None:
    """Security NIT: interactive docs stay available outside production."""
    with TestClient(create_app()) as client:
        assert client.get("/docs").status_code == 200
        assert client.get("/openapi.json").status_code == 200


def test_resolve_request_id_falls_back_to_a_new_id() -> None:
    """m-T22: with no id in request state or context, a new id is generated."""
    request = SimpleNamespace(state=SimpleNamespace())
    resolved = _resolve_request_id(request)  # type: ignore[arg-type]
    assert isinstance(resolved, str)
    assert resolved != ""
    assert resolved != "-"


def test_resolve_request_id_prefers_the_state_id() -> None:
    """m-T22: an id already in request state is returned unchanged."""
    request = SimpleNamespace(state=SimpleNamespace(request_id="req-123"))
    assert _resolve_request_id(request) == "req-123"  # type: ignore[arg-type]
