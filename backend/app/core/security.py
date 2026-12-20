"""Security primitives: HTTP security headers, API key hashing, and rate-limit helper."""

import hashlib
import hmac
import json
import secrets
import threading
import time
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable, MutableMapping
from datetime import datetime
from email.utils import format_datetime
from typing import Any
from urllib.parse import urlparse

from app.core.config import rate_limit_from_config, settings
from app.core.errors import standard_error_for_code
from app.core.logging import new_request_id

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


class RateLimitExceededError(Exception):
    """Per-IP compute rate limit hit; mapped to the standard 429 shape in main."""

    def __init__(self) -> None:
        super().__init__("rate_limited")
        self.code = "rate_limited"
        self.status_code = 429


# Per-IP limiters for expensive compute endpoints, keyed by
# (config section, max_requests, window_seconds) like the M1 ingest/macro
# limiters. Note: domain config is cached per process
# (core/config.py), so a rate_limits.yaml change needs a restart.
_COMPUTE_RATE_LIMITERS: dict[tuple[str, int, float], SlidingWindowRateLimiter] = {}
_COMPUTE_LIMITERS_LOCK = threading.Lock()


def check_compute_rate_limit(
    section: str,
    client_ip: str,
    *,
    default_max_requests: int,
    default_window_seconds: float = 60.0,
) -> None:
    """Raise `RateLimitExceededError` (429) when this IP exceeds `section`'s limit.

    Limits live in config/rate_limits.yaml (provisional, TODO(supervisor));
    a missing or malformed section falls back to the caller's defaults,
    never to no limit. This is an abuse guard only — it adds no auth
    gate (login policy for these endpoints is a pending decision).
    """
    max_requests, window_seconds = rate_limit_from_config(
        section,
        default_max_requests=default_max_requests,
        default_window_seconds=default_window_seconds,
    )
    key = (section, max_requests, window_seconds)
    with _COMPUTE_LIMITERS_LOCK:
        limiter = _COMPUTE_RATE_LIMITERS.get(key)
        if limiter is None:
            limiter = SlidingWindowRateLimiter(
                max_requests=max_requests, window_seconds=window_seconds
            )
            _COMPUTE_RATE_LIMITERS[key] = limiter
    if not limiter.allow(f"{section}:{client_ip}"):
        raise RateLimitExceededError()


def reset_compute_rate_limiters() -> None:
    """Drop cached compute rate limiters (tests / config reload)."""
    with _COMPUTE_LIMITERS_LOCK:
        _COMPUTE_RATE_LIMITERS.clear()


def request_client_ip(client_host: str | None) -> str:
    """Rate-limit key for a request's direct peer ("unknown" when absent).

    Forwarded headers are not read here; behind the Compose proxy,
    uvicorn's --proxy-headers already rewrites the peer to the real
    client, and a direct caller's X-Forwarded-For is never trusted.
    """
    return client_host if client_host else "unknown"


_STATE_CHANGING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def is_cross_site_cookie_request(
    *,
    method: str,
    origin: str | None,
    host: str | None,
    has_session_cookie: bool,
    allowed_origin: str | None = None,
) -> bool:
    """True when a state-changing cookie-auth request carries a foreign Origin.

    CSRF guard (FR-23): a browser always sends Origin on cross-site
    POSTs, so an Origin whose host does not match the Host header (and
    is not the configured frontend origin, which reaches the API
    through its dev proxy) is rejected. No Origin means a non-browser
    client, which cannot be CSRF'd, and is allowed. Requests without
    the session cookie are not cookie-authenticated and are untouched.
    """
    if method.upper() not in _STATE_CHANGING_METHODS or not has_session_cookie:
        return False
    if origin is None or not origin.strip():
        return False
    parsed = urlparse(origin.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return True  # e.g. Origin: null (sandboxed frame) — never trusted
    if allowed_origin and origin.strip().rstrip("/") == allowed_origin.rstrip("/"):
        return False
    if not host:
        return True
    return parsed.netloc.lower() != host.strip().lower()


# Voice endpoints carry base64 audio in JSON (schema cap ~7 MB, D75), so
# they use the higher configured voice body cap instead of the global one.
_VOICE_BODY_PATHS = (
    "/api/v1/assistant/transcribe",
    "/api/v1/assistant/companies/",  # .../{company_id}/voice, checked below
)


def _is_voice_body_path(path: str) -> bool:
    """True for the two base64-audio voice endpoints."""
    if path == _VOICE_BODY_PATHS[0]:
        return True
    return path.startswith(_VOICE_BODY_PATHS[1]) and path.endswith("/voice")


Scope = MutableMapping[str, Any]
Message = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]
AsgiApp = Callable[[Scope, Receive, Send], Awaitable[None]]


class RequestBodyLimitMiddleware:
    """Reject request bodies over the configured cap with the standard 413 shape.

    Pure ASGI so chunked bodies (no Content-Length) are counted too:
    the body is buffered up to the cap and replayed to the app, so an
    oversized body never reaches a route handler or the JSON parser.
    """

    def __init__(self, app: AsgiApp, *, max_bytes: int, voice_max_bytes: int) -> None:
        self._app = app
        self._max_bytes = max_bytes
        self._voice_max_bytes = voice_max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope.get("type") != "http":
            await self._app(scope, receive, send)
            return
        limit = (
            self._voice_max_bytes
            if _is_voice_body_path(str(scope.get("path", "")))
            else self._max_bytes
        )
        headers = {
            key.decode("latin-1").lower(): value.decode("latin-1")
            for key, value in scope.get("headers", [])
        }
        declared = headers.get("content-length")
        if declared is not None:
            try:
                if int(declared) > limit:
                    await self._reject(send)
                    return
            except ValueError:
                pass  # malformed length: the byte count below still guards
        buffered: list[Message] = []
        total = 0
        while True:
            message = await receive()
            if message.get("type") == "http.disconnect":
                return
            if message.get("type") != "http.request":
                buffered.append(message)
                continue
            total += len(message.get("body", b""))
            if total > limit:
                await self._reject(send)
                return
            buffered.append(message)
            if not message.get("more_body", False):
                break
        replay = iter(buffered)

        async def replay_receive() -> Message:
            try:
                return next(replay)
            except StopIteration:
                # Body fully replayed; later messages (disconnect) come
                # from the real transport unchanged.
                return await receive()

        await self._app(scope, replay_receive, send)

    async def _reject(self, send: Send) -> None:
        rid = new_request_id()
        body = standard_error_for_code("payload_too_large", request_id=rid).model_dump_json()
        payload = body.encode("utf-8")
        response_headers = [
            (b"content-type", b"application/json"),
            (b"content-length", str(len(payload)).encode("latin-1")),
            (b"x-request-id", rid.encode("latin-1")),
        ]
        response_headers.extend(
            (name.lower().encode("latin-1"), value.encode("latin-1"))
            for name, value in build_security_headers().items()
        )
        await send({"type": "http.response.start", "status": 413, "headers": response_headers})
        await send({"type": "http.response.body", "body": payload})
