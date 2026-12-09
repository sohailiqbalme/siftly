"""Security primitives: HTTP security headers, API key hashing, and rate-limit helper."""

import hashlib
import hmac
import json
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import datetime
from email.utils import format_datetime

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


# GET routes whose 200 responses are immutable stored snapshots (reports,
# metrics, findings, comparisons, validation reports, figure evidence).
# Only these paths ever receive cacheable headers; every other response —
# auth, mutating, computed, and error responses — keeps `no-store`.
# "Latest" reads are included because each stored snapshot is immutable and
# the ETag below changes whenever a newer snapshot is persisted, so a client
# can never be served a stale snapshot as current: max-age=0 forces a
# revalidation on every use, and a 304 is answered only on an ETag match.
IMMUTABLE_READ_PATH_TEMPLATES: tuple[str, ...] = (
    "/api/v1/validation/companies/{company_id}/report",
    "/api/v1/analysis/companies/{company_id}",
    "/api/v1/analysis/companies/{company_id}/metrics/{metric_id}",
    "/api/v1/risk/companies/{company_id}",
    "/api/v1/peers/companies/{company_id}",
    "/api/v1/evidence/companies/{company_id}",
    "/api/v1/evidence/companies/{company_id}/reports/{report_id}/figures/{figure_id}",
)

CACHEABLE_CACHE_CONTROL = "public, max-age=0, must-revalidate"

# JSON keys that carry a stored timestamp in an immutable-read body.
_TIMESTAMP_KEYS = ("created_at", "validated_at", "timestamp")


def is_immutable_read_path(path: str) -> bool:
    """Return True when `path` matches an immutable stored-read route template."""
    parts = path.strip("/").split("/")
    for template in IMMUTABLE_READ_PATH_TEMPLATES:
        template_parts = template.strip("/").split("/")
        if len(template_parts) != len(parts):
            continue
        if all(
            template_part == part or (template_part.startswith("{") and template_part.endswith("}"))
            for template_part, part in zip(template_parts, parts, strict=True)
        ):
            return True
    return False


def _latest_timestamp_from_json(payload: object) -> datetime | None:
    """Return the newest stored timestamp found in a decoded JSON body, if any."""
    latest: datetime | None = None
    stack: list[object] = [payload]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            for key, value in node.items():
                if key in _TIMESTAMP_KEYS and isinstance(value, str):
                    try:
                        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                    except ValueError:
                        continue
                    if parsed.tzinfo is None:
                        continue
                    if latest is None or parsed > latest:
                        latest = parsed
                else:
                    stack.append(value)
        elif isinstance(node, list):
            stack.extend(node)
    return latest


def cacheable_headers_for_body(body: bytes) -> dict[str, str]:
    """Cacheable headers for one immutable stored-read response body.

    The ETag is a strong validator (SHA-256 of the exact bytes), so a client
    revalidating with If-None-Match gets a 304 only when the stored snapshot
    is byte-identical. Last-Modified comes from the newest stored timestamp
    in the body when the payload carries one, and is omitted otherwise.
    """
    headers = {
        "Cache-Control": CACHEABLE_CACHE_CONTROL,
        "ETag": '"' + hashlib.sha256(body).hexdigest() + '"',
    }
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return headers
    latest = _latest_timestamp_from_json(payload)
    if latest is not None:
        headers["Last-Modified"] = format_datetime(latest, usegmt=True)
    return headers


def matches_if_none_match(header_value: str | None, etag: str) -> bool:
    """Return True when an If-None-Match header matches `etag` (weak match allowed)."""
    if not header_value:
        return False
    wanted = etag.strip()
    for token in header_value.split(","):
        candidate = token.strip()
        if candidate.startswith("W/"):
            candidate = candidate[2:]
        if candidate == "*" or candidate == wanted:
            return True
    return False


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
