"""Unit tests for core.errors and FastAPI request ID / error-handler behavior."""

import json
import logging

import pytest
from fastapi.testclient import TestClient

from app.core.errors import ErrorResponse, error_response, standard_error_for_code
from app.core.logging import JsonFormatter, request_id_var
from app.main import create_app

pytestmark = pytest.mark.unit


def test_error_response_includes_bilingual_fields() -> None:
    """ErrorResponse includes English, Urdu, error code, and request_id."""
    err = error_response(
        error="bad_input",
        message="Invalid ticker.",
        message_ur="ٹکر درست نہیں ہے۔",
        request_id="req-123",
    )
    assert isinstance(err, ErrorResponse)
    assert err.error == "bad_input"
    assert err.message == "Invalid ticker."
    assert err.message_ur == "ٹکر درست نہیں ہے۔"
    assert err.request_id == "req-123"


def test_standard_error_for_code_has_urdu_translation() -> None:
    """Standard error codes populate both English and Urdu messages."""
    err = standard_error_for_code("not_found", request_id="req-456")
    assert err.error == "not_found"
    assert err.message
    assert err.message_ur
    assert err.request_id == "req-456"


def test_request_id_matches_between_header_and_json_log() -> None:
    """The X-Request-Id response header equals the request_id logged during the request."""
    app = create_app()
    captured_logs: list[str] = []
    formatter = JsonFormatter()

    @app.get("/api/v1/test-log")
    def log_probe() -> dict[str, str]:
        record = logging.LogRecord(
            name="test.probe",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="probe",
            args=(),
            exc_info=None,
        )
        captured_logs.append(formatter.format(record))
        return {"rid": request_id_var.get()}

    client = TestClient(app)
    response = client.get("/api/v1/test-log")
    assert response.status_code == 200
    header_rid = response.headers["X-Request-Id"]
    assert header_rid != "-"
    assert response.json()["rid"] == header_rid
    log_entry = json.loads(captured_logs[0])
    assert log_entry["request_id"] == header_rid


def test_api_v1_health_returns_ok() -> None:
    """T39: GET /api/v1/health returns 200 with status + source booleans."""
    client = TestClient(create_app())
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["sources"]["edgar"] == {"configured": True}
    assert body["sources"]["macro"]["treasury"] is True
    assert body["sources"]["macro"]["bls"] is True


def test_404_returns_standard_bilingual_error_with_request_id() -> None:
    """Unknown routes return 404 in the standard bilingual ErrorResponse shape."""
    client = TestClient(create_app())
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert body["error"] == "not_found"
    assert body["message"]
    assert body["message_ur"]
    assert body["request_id"] == response.headers["X-Request-Id"]


def test_422_validation_error_returns_standard_bilingual_error() -> None:
    """Validation errors return 422 in the standard bilingual ErrorResponse shape."""
    app = create_app()

    @app.get("/api/v1/items/{item_id}")
    def read_item(item_id: int) -> dict[str, int]:
        return {"item_id": item_id}

    client = TestClient(app)
    response = client.get("/api/v1/items/not-an-int")
    assert response.status_code == 422
    body = response.json()
    assert body["error"] == "validation_error"
    assert body["message"]
    assert body["message_ur"]
    assert body["request_id"] == response.headers["X-Request-Id"]


def test_500_unhandled_error_hides_stack_trace_and_keeps_request_id() -> None:
    """Unhandled exceptions return 500 standard bilingual shape with no stack trace."""
    app = create_app()

    @app.get("/api/v1/boom")
    def boom() -> dict[str, str]:
        raise RuntimeError("secret-db-password-leak")

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/api/v1/boom")
    assert response.status_code == 500
    body = response.json()
    assert body["error"] == "internal_error"
    assert body["message"]
    assert body["message_ur"]
    assert "secret-db-password-leak" not in response.text
    assert "RuntimeError" not in response.text
    assert body["request_id"] == response.headers["X-Request-Id"]
