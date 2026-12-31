"""Paced, retrying HTTP transport shared by the free-provider adapters (FR-24.3).

One job: make an outside GET/POST with a timeout (set on the httpx client),
provider pacing (minimum interval between calls, from config/providers.yaml),
a daily call-quota guard, a response-size cap, and a bounded retry-with-pause
on transport errors, HTTP 429, and 5xx.

Errors are raised as ProviderFetchError with a safe message only. The
original httpx exception is never chained: its text can contain the request
URL, and some providers (Twelve Data, BEA, BLS v2) take the API key as a
request parameter by their own design — that key must never reach logs,
quality flags, or error responses.
"""

import threading
import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin

import httpx

from app.core.http_client import build_http_client
from app.core.security_guards import outbound_host, validate_outbound_url
from app.modules.m1_acquisition.domain.errors import ProviderFetchError

# A Retry-After longer than this is not waited out inside a request; the
# caller fails closed instead (the next scheduled refresh will succeed).
MAX_RETRY_PAUSE_SECONDS = 30.0
# Fallback response cap when config does not state one (config wins).
DEFAULT_MAX_RESPONSE_BYTES = 5 * 1024 * 1024
_PACE_EPSILON_SECONDS = 1e-9


class ProviderHttpClient:
    """Paced retrying wrapper around an httpx client for one provider."""

    def __init__(
        self,
        provider: str,
        *,
        timeout_seconds: float = 10.0,
        max_retries: int = 1,
        min_interval_seconds: float = 0.0,
        max_response_bytes: int = DEFAULT_MAX_RESPONSE_BYTES,
        daily_call_quota: int | None = None,
        allowed_hosts: frozenset[str] | None = None,
        http_client: httpx.Client | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock_fn: Callable[[], float] = time.monotonic,
        now_fn: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._provider = provider
        # SSRF pin (P10-009): every adapter names its provider hosts in
        # code; a request or redirect anywhere else is blocked before
        # quota is claimed. None keeps the generic https/public guard
        # for direct test construction only.
        self._allowed_hosts = allowed_hosts
        self._max_retries = max(0, max_retries)
        self._min_interval = max(0.0, min_interval_seconds)
        self._max_response_bytes = max(1, max_response_bytes)
        self._daily_call_quota = (
            daily_call_quota if daily_call_quota and daily_call_quota > 0 else None
        )
        # Retry pause: at least a second, and never faster than the pacing
        # interval the provider's free tier allows.
        self._retry_pause = max(1.0, self._min_interval)
        self._sleep = sleep_fn
        self._clock = clock_fn
        self._now = now_fn
        self._lock = threading.Lock()
        self._last_request_at: float | None = None
        self._quota_day: object = None
        self._quota_used = 0
        self._closed = False
        self._owns_client = http_client is None
        self._client = (
            http_client
            if http_client is not None
            else build_http_client(
                headers={"Accept": "application/json"},
                timeout_seconds=timeout_seconds,
            )
        )

    def _guard_url(self, url: str, *, kind: str = "blocked_url") -> str:
        """Validate one outbound URL against the pinned hosts (SSRF)."""
        allowed = self._allowed_hosts
        if allowed is None:
            host = outbound_host(url)
            allowed = frozenset({host}) if host else frozenset()
        try:
            return validate_outbound_url(url, allowed_hosts=allowed)
        except ValueError:
            raise ProviderFetchError(
                self._provider, "outbound URL blocked by the SSRF guard", kind=kind
            ) from None

    def close(self) -> None:
        """Close the underlying httpx client if owned. Safe to call twice."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
        if self._owns_client:
            self._client.close()

    @property
    def calls_used_today(self) -> int:
        """Provider calls made in the current UTC day (quota accounting)."""
        with self._lock:
            return self._quota_used if self._quota_day == self._now().date() else 0

    def _claim_quota(self) -> None:
        """Count one provider call against the daily quota, or fail closed."""
        if self._daily_call_quota is None:
            return
        today = self._now().date()
        with self._lock:
            if self._quota_day != today:
                self._quota_day = today
                self._quota_used = 0
            if self._quota_used >= self._daily_call_quota:
                raise ProviderFetchError(
                    self._provider,
                    "daily provider call quota reached; try again tomorrow",
                    kind="quota_exhausted",
                )
            self._quota_used += 1

    def _pace(self) -> None:
        """Wait until min_interval has passed since the previous call.

        Same pattern as SecEdgarClient: the lock is released while sleeping
        and the timestamp re-checked after waking; a clock that does not
        advance across a sleep exits instead of spinning forever.
        """
        if self._min_interval <= 0:
            return
        while True:
            with self._lock:
                now = self._clock()
                if self._last_request_at is None:
                    self._last_request_at = now
                    return
                remaining = self._min_interval - (now - self._last_request_at)
                if remaining <= _PACE_EPSILON_SECONDS:
                    self._last_request_at = now
                    return
            self._sleep(remaining)
            if self._clock() <= now:
                with self._lock:
                    self._last_request_at = self._clock()
                return

    def _retry_delay(self, response: httpx.Response | None) -> float | None:
        """Pause before the next attempt, or None when waiting is not allowed.

        Retry-After may be delta-seconds or an HTTP-date; both are honoured,
        and a wait longer than MAX_RETRY_PAUSE_SECONDS fails closed instead.
        """
        if response is not None:
            raw = response.headers.get("Retry-After")
            if raw is not None:
                delay: float | None = None
                try:
                    delay = float(raw.strip())
                except ValueError:
                    delay = None
                if delay is None:
                    try:
                        when = parsedate_to_datetime(raw.strip())
                    except (TypeError, ValueError):
                        when = None
                    if when is not None:
                        if when.tzinfo is None:
                            when = when.replace(tzinfo=UTC)
                        delay = (when - self._now()).total_seconds()
                if delay is not None:
                    if delay > MAX_RETRY_PAUSE_SECONDS:
                        return None
                    if delay >= 0:
                        return max(delay, self._retry_pause)
        return self._retry_pause

    def _send_once(
        self,
        method: str,
        url: str,
        *,
        params: Mapping[str, str] | None,
        headers: Mapping[str, str] | None,
        json_body: Mapping[str, object] | None,
    ) -> httpx.Response:
        """One streamed request; body read is capped at max_response_bytes."""
        with self._client.stream(
            method,
            url,
            params=dict(params) if params is not None else None,
            headers=dict(headers) if headers is not None else None,
            json=dict(json_body) if json_body is not None else None,
        ) as streamed:
            chunks: list[bytes] = []
            total = 0
            for chunk in streamed.iter_bytes():
                total += len(chunk)
                if total > self._max_response_bytes:
                    raise ProviderFetchError(
                        self._provider,
                        "provider response exceeded the size cap",
                        kind="oversized_response",
                    )
                chunks.append(chunk)
            # iter_bytes() yields decoded bytes, so drop content-encoding and
            # content-length before constructing Response; otherwise httpx
            # attempts to decompress already-decoded content and fails.
            if 300 <= streamed.status_code < 400:
                location = streamed.headers.get("location")
                if location:
                    # Redirects are never followed by this client
                    # (follow_redirects=False); a redirect pointing
                    # off the pinned hosts is blocked outright so no
                    # caller can be steered to an internal address.
                    self._guard_url(urljoin(url, location), kind="blocked_redirect")
            headers = httpx.Headers(streamed.headers)
            headers.pop("content-encoding", None)
            headers.pop("content-length", None)
            return httpx.Response(
                status_code=streamed.status_code,
                headers=headers,
                content=b"".join(chunks),
                request=streamed.request,
            )

    def request(
        self,
        method: str,
        url: str,
        *,
        params: Mapping[str, str] | None = None,
        headers: Mapping[str, str] | None = None,
        json_body: Mapping[str, object] | None = None,
    ) -> httpx.Response:
        """Perform one paced request with bounded retries.

        Returns the final response (including 4xx/5xx after retries) so the
        adapter can inspect provider error payloads. Raises
        ProviderFetchError only when no response could be obtained at all,
        the daily quota is exhausted, or the response exceeds the size cap.
        """
        url = self._guard_url(url)
        attempt = 0
        while True:
            self._claim_quota()
            self._pace()
            try:
                response = self._send_once(
                    method, url, params=params, headers=headers, json_body=json_body
                )
            except ProviderFetchError:
                raise
            except httpx.HTTPError:
                # Do not raise here: the httpx error text can contain the
                # request URL (with an API key parameter), and Python would
                # keep it as __context__. Record and raise after the block.
                response = None
            if response is None:
                if attempt >= self._max_retries:
                    raise ProviderFetchError(self._provider, "request failed (network or timeout)")
                attempt += 1
                self._sleep(self._retry_pause)
                continue
            retryable = response.status_code == 429 or response.status_code >= 500
            if not retryable or attempt >= self._max_retries:
                return response
            delay = self._retry_delay(response)
            if delay is None:
                return response
            attempt += 1
            self._sleep(delay)

    def get(
        self,
        url: str,
        *,
        params: Mapping[str, str] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> httpx.Response:
        """Paced GET with bounded retries (see request())."""
        return self.request("GET", url, params=params, headers=headers)

    def post_json(self, url: str, json_body: Mapping[str, object]) -> httpx.Response:
        """Paced JSON POST with bounded retries (see request())."""
        return self.request("POST", url, json_body=json_body)
