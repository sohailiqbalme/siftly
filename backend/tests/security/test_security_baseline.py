"""Security baseline tests: API key hashing, rate limiter, and OWASP HTTP headers."""

import pytest
from fastapi.testclient import TestClient

from app.core.security import (
    SlidingWindowRateLimiter,
    generate_api_key,
    hash_api_key,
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
