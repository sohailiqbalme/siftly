"""Security primitives: HTTP security headers, API key hashing, and rate-limit helper."""

import hashlib
import hmac
import secrets
import threading
import time
from collections import defaultdict, deque


def build_security_headers() -> dict[str, str]:
    """Baseline HTTP security headers for API responses (FR-23.2)."""
    return {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Cache-Control": "no-store",
    }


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
    """Thread-safe in-memory sliding-window rate limiter primitive (FR-23.7).

    Note: Password hashing library choice (Argon2 vs bcrypt) is tracked as TODO(team) in M11.
    """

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
            bucket = self._events[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self._max_requests:
                return False
            bucket.append(timestamp)
            return True
