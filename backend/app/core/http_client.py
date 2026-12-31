"""Shared outbound HTTP client with timeouts and bounded retries (FR-24.3)."""

import time
from collections.abc import Mapping
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import httpx

from app.core.security_guards import outbound_host, validate_outbound_url

DEFAULT_TIMEOUT_SECONDS = 10.0
DEFAULT_MAX_RETRIES = 2
DEFAULT_BACKOFF_SECONDS = 0.5
MAX_RETRY_AFTER_SECONDS = 60.0


def build_http_client(
    headers: Mapping[str, str] | None = None,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> httpx.Client:
    """Create a configured httpx client with explicit timeout.

    trust_env=False: the client must not read proxy settings from the
    environment. A NO_PROXY holding bracketed IPv6 entries (e.g. [::1])
    makes a bare httpx.Client() raise InvalidURL at construction, and
    the SEC/local calls this client makes go direct, never through a
    proxy — so no proxy behaviour is lost by ignoring the environment.
    """
    return httpx.Client(
        headers=dict(headers) if headers is not None else None,
        timeout=httpx.Timeout(timeout_seconds),
        follow_redirects=False,
        trust_env=False,
    )


def _parse_retry_after(raw: str) -> float | None:
    """Parse a Retry-After header (delay seconds or HTTP date) into seconds, or None."""
    try:
        return float(raw.strip())
    except ValueError:
        pass
    try:
        retry_at = parsedate_to_datetime(raw.strip())
    except (TypeError, ValueError):
        return None
    # HTTP dates are GMT; a naive parsed date is read as UTC, never local.
    if retry_at.tzinfo is None:
        retry_at = retry_at.replace(tzinfo=UTC)
    return (retry_at - datetime.now(UTC)).total_seconds()


def _retry_after_delay(
    response: httpx.Response,
    attempt: int,
    backoff_seconds: float,
) -> float:
    """Return the pause before retrying a 429, honouring Retry-After when usable.

    Retry-After may be a delay in seconds or an HTTP date. Anything unusable or
    larger than MAX_RETRY_AFTER_SECONDS falls back to the bounded exponential
    backoff, so a retry never waits unboundedly.
    """
    raw = response.headers.get("Retry-After")
    if raw is not None:
        delay = _parse_retry_after(raw)
        if delay is not None and delay >= 0:
            return min(delay, MAX_RETRY_AFTER_SECONDS)
    return backoff_seconds * (2.0**attempt)


def get_with_retry(
    client: httpx.Client,
    url: str,
    params: Mapping[str, str] | None = None,
    max_retries: int = DEFAULT_MAX_RETRIES,
    backoff_seconds: float = DEFAULT_BACKOFF_SECONDS,
    allowed_hosts: frozenset[str] | None = None,
) -> httpx.Response:
    """Perform a GET with bounded retries on network errors, 5xx, or 429 responses.

    The loop exits only through the fallback below: a final-attempt 5xx (or
    429) response is returned there, and an exhausted transport error is
    re-raised there, so the retry state is never silently dropped.
    """
    if max_retries < 0:
        raise ValueError("max_retries must be >= 0")
    # SSRF guard (P10-009) before any request; pinned hosts when the
    # caller names them, generic https/public otherwise.
    allowed = allowed_hosts
    if allowed is None:
        host = outbound_host(url)
        allowed = frozenset({host}) if host else frozenset()
    url = validate_outbound_url(url, allowed_hosts=allowed)
    last_error: Exception | None = None
    last_response: httpx.Response | None = None
    for attempt in range(max_retries + 1):
        try:
            response = client.get(url, params=params)
        except httpx.HTTPError as exc:
            last_error = exc
            last_response = None
            if attempt == max_retries:
                break
            time.sleep(backoff_seconds * (2**attempt))
            continue
        last_response = response
        last_error = None
        if response.status_code == 429 and attempt < max_retries:
            time.sleep(_retry_after_delay(response, attempt, backoff_seconds))
            continue
        if response.status_code < 500:
            return response
        if attempt == max_retries:
            break
        time.sleep(backoff_seconds * (2**attempt))

    if last_response is not None:
        return last_response
    if last_error is not None:
        raise last_error
    raise RuntimeError("Unreachable retry state")
