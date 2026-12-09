"""Security baseline tests: API key hashing, rate limiter, and OWASP HTTP headers."""

import pytest
from fastapi.testclient import TestClient

from app.core.security import (
    SlidingWindowRateLimiter,
    cacheable_headers_for_body,
    generate_api_key,
    hash_api_key,
    is_immutable_read_path,
    matches_if_none_match,
    verify_api_key,
)
from app.main import app

pytestmark = pytest.mark.unit


def test_api_key_is_hashed_and_verifiable() -> None:
    """API keys are never stored in plaintext and verify in constant time (FR-22.4)."""
    raw_key = generate_api_key()
    hashed = hash_api_key(raw_key)
    assert raw_key != hashed
    assert verify_api_key(raw_key, hashed) is True
    assert verify_api_key(raw_key + "x", hashed) is False


def test_sliding_window_rate_limiter_enforces_limit_and_resets() -> None:
    """Rate limiter allows up to max_requests inside window, then allows after window expires."""
    limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=10.0)
    assert limiter.allow("user-1", now=0.0) is True
    assert limiter.allow("user-1", now=1.0) is True
    assert limiter.allow("user-1", now=2.0) is False
    assert limiter.allow("user-1", now=10.5) is True


def test_responses_include_security_headers() -> None:
    """Every HTTP response includes baseline OWASP security headers (FR-23.2)."""
    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["X-Frame-Options"] == "DENY"
    assert res.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert res.headers["Cache-Control"] == "no-store"


def test_immutable_read_path_matching() -> None:
    """m-P10: only stored-snapshot GET routes are immutable reads."""
    assert is_immutable_read_path("/api/v1/analysis/companies/sec:1") is True
    assert is_immutable_read_path("/api/v1/analysis/companies/sec:1/metrics/MET-005") is True
    assert is_immutable_read_path("/api/v1/risk/companies/sec:1") is True
    assert is_immutable_read_path("/api/v1/peers/companies/sec:1") is True
    assert is_immutable_read_path("/api/v1/validation/companies/sec:1/report") is True
    assert is_immutable_read_path("/api/v1/evidence/companies/sec:1") is True
    assert (
        is_immutable_read_path(
            "/api/v1/evidence/companies/sec:1/reports/r1/figures/metric:MET-005:2024-09-30"
        )
        is True
    )
    assert is_immutable_read_path("/api/v1/risk/companies/sec:1/rules/RULE-001") is False
    assert is_immutable_read_path("/api/v1/peers/companies/sec:1/suggestions") is False
    assert is_immutable_read_path("/health") is False


def test_cacheable_headers_for_body() -> None:
    """m-P10: ETag is a strong content hash; Last-Modified comes from the payload."""
    body = b'{"report_id": "r1", "created_at": "2026-12-06T10:00:00Z"}'
    headers = cacheable_headers_for_body(body)
    assert headers["Cache-Control"] == "public, max-age=0, must-revalidate"
    assert headers["ETag"].startswith('"') and headers["ETag"].endswith('"')
    assert headers["Last-Modified"] == "Sun, 06 Dec 2026 10:00:00 GMT"
    assert cacheable_headers_for_body(body)["ETag"] == headers["ETag"]
    assert cacheable_headers_for_body(b'{"report_id": "r2"}')["ETag"] != headers["ETag"]
    assert "Last-Modified" not in cacheable_headers_for_body(b'{"report_id": "r2"}')
    assert "Last-Modified" not in cacheable_headers_for_body(b"not json")


def test_matches_if_none_match() -> None:
    """m-P10: If-None-Match matches the ETag, a weak form, a list entry, or *."""
    etag = '"abc123"'
    assert matches_if_none_match('"abc123"', etag) is True
    assert matches_if_none_match('W/"abc123"', etag) is True
    assert matches_if_none_match('"other", "abc123"', etag) is True
    assert matches_if_none_match("*", etag) is True
    assert matches_if_none_match('"other"', etag) is False
    assert matches_if_none_match(None, etag) is False
    assert matches_if_none_match("", etag) is False
