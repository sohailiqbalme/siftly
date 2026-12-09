"""Security primitives: HTTP security headers, API key hashing, and rate-limit helper."""

import hashlib
import hmac
import secrets
import threading
import time
from collections import defaultdict, deque

from app.core.config import settings

# Upper bound on tracked rate-limit keys; above this, expired keys are pruned.
_MAX_TRACKED_KEYS = 1000


def build_security_headers() -> dict[str, str]:
    """Baseline HTTP security headers for API responses (FR-23.2).

    HSTS is sent only when secure cookies are enabled (production over HTTPS);
    the Content-Security-Policy is restrictive because this is a JSON-only API.
    """
    headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Cache-Control": "no-store",
        "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
    }
    if settings.auth_cookie_secure:
        headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains; preload"
    return headers


def generate_api_key(prefix: str = "sft") -> str:
    """Generate a high-entropy API key for per-user access (FR-22.4)."""
    return f"{prefix}_{secrets.token_urlsafe(32)}"


def hash_api_key(raw_key: str) -> str:
    """Return SHA-256 hex digest of an API key. Raw keys are never stored or logged."""
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def verify_api_key(raw_key: str, expected_hash: str) -> bool:
    """Constant-time comparison between a raw API key and its stored SHA-256 hash."""
    candidate = hash_api_key(raw_key)
    return hmac.compare_digest(candidate, expected_hash)


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter primitive (FR-23.7)."""

    def __init__(self, max_requests: int, window_seconds: float) -> None:
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, now: float | None = None) -> bool:
        """Return True if key is within rate limit, False if throttled."""
        timestamp = now if now is not None else time.monotonic()
        cutoff = timestamp - self._window_seconds
        with self._lock:
            self._prune_expired_keys(cutoff)
            bucket = self._events[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self._max_requests:
                return False
            bucket.append(timestamp)
            return True

    def _prune_expired_keys(self, cutoff: float) -> None:
        """Drop tracked keys whose events have all expired (P5 review fix).

        Runs only once the tracked-key count passes a bound, so the common
        path stays O(1); the sweep itself is bounded by that same count.
        """
        if len(self._events) <= _MAX_TRACKED_KEYS:
            return
        for key in list(self._events):
            bucket = self._events[key]
            if not bucket or bucket[-1] <= cutoff:
                del self._events[key]
