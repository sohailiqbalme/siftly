"""Unit tests for M11 password hashing, token helpers, and rate limiter."""

from datetime import UTC, datetime

import pytest

from app.modules.m11_accounts.domain.password_hasher import (
    hash_password,
    validate_password_policy,
    verify_password,
)
from app.modules.m11_accounts.domain.rate_limiter import AuthLimitsConfig, AuthRateLimiter
from app.modules.m11_accounts.domain.token_service import (
    compute_expiry,
    ensure_utc,
    generate_opaque_token,
    hash_token,
)

pytestmark = pytest.mark.unit


def test_argon2id_hashing_and_verification() -> None:
    """Passwords hash with Argon2id and verify cleanly without storing plaintext."""
    digest = hash_password("SecurePass123")
    assert digest.startswith("$argon2id$")
    assert "SecurePass123" not in digest
    assert verify_password("SecurePass123", digest) is True
    assert verify_password("WrongPass123", digest) is False


def test_password_policy_requires_minimum_8_characters() -> None:
    """Provisional policy rejects passwords under 8 chars and accepts 8+ chars."""
    assert validate_password_policy("short7") is False
    assert validate_password_policy("eight888") is True


def test_token_generation_hashing_and_expiry() -> None:
    """Opaque tokens hash deterministically and never equal raw tokens."""
    raw = generate_opaque_token()
    hashed = hash_token(raw)
    assert raw != hashed
    assert len(hashed) == 64

    naive = datetime(2026, 12, 6, 12, 0, 0)
    aware = ensure_utc(naive)
    assert aware.tzinfo == UTC
    exp = compute_expiry(30, now=aware)
    assert int((exp - aware).total_seconds()) == 1800


def test_auth_rate_limiter_separates_login_and_reset_buckets() -> None:
    """Rate limiter enforces provisional login and reset thresholds."""
    limits = AuthLimitsConfig(
        login_max_requests=2,
        login_window_seconds=900.0,
        lockout_max_failed_attempts=5,
        lockout_minutes=15,
        reset_max_requests=1,
        reset_window_seconds=3600.0,
    )
    limiter = AuthRateLimiter(limits)
    assert limiter.allow_login("1.2.3.4", "a@example.com") is True
    assert limiter.allow_login("1.2.3.4", "a@example.com") is True
    assert limiter.allow_login("1.2.3.4", "a@example.com") is False
    assert limiter.allow_reset_request("a@example.com") is True
    assert limiter.allow_reset_request("a@example.com") is False
