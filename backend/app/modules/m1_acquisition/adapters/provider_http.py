"""Paced, retrying HTTP transport shared by the free-provider adapters (FR-24.3).

One job: make an outside GET/POST with a timeout (set on the httpx client),
provider pacing (minimum interval between calls, from config/providers.yaml),
and a bounded retry-with-pause on transport errors, HTTP 429, and 5xx.

Errors are raised as ProviderFetchError with a safe message only. The
original httpx exception is never chained: its text can contain the request
URL, and some providers (Twelve Data, BEA, BLS v2) take the API key as a
request parameter by their own design — that key must never reach logs,
quality flags, or error responses.
"""

import threading
import time
from collections.abc import Callable, Mapping

import httpx

from app.core.http_client import build_http_client
from app.modules.m1_acquisition.domain.errors import ProviderFetchError

# A Retry-After longer than this is not waited out inside a request; the
# caller fails closed instead (the next scheduled refresh will succeed).
MAX_RETRY_PAUSE_SECONDS = 30.0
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
        http_client: httpx.Client | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self._provider = provider
        self._max_retries = max(0, max_retries)
        self._min_interval = max(0.0, min_interval_seconds)
        # Retry pause: at least a second, and never faster than the pacing
        # interval the provider's free tier allows.
        self._retry_pause = max(1.0, self._min_interval)
        self._sleep = sleep_fn
        self._clock = clock_fn
        self._lock = threading.Lock()
        self._last_request_at: float | None = None
        self._owns_client = http_client is None
        self._client = (
            http_client
            if http_client is not None
            else build_http_client(
                headers={"Accept": "application/json"},
                timeout_seconds=timeout_seconds,
            )
        )

    def close(self) -> None:
        """Close the underlying httpx client if owned by this wrapper."""
        if self._owns_client:
            self._client.close()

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
        """Pause before the next attempt, or None when waiting is not allowed."""
        if response is not None:
            raw = response.headers.get("Retry-After")
            if raw is not None:
                try:
                    delay = float(raw.strip())
                except ValueError:
                    delay = -1.0
                if delay > MAX_RETRY_PAUSE_SECONDS:
                    return None
                if delay >= 0:
                    return max(delay, self._retry_pause)
        return self._retry_pause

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
        ProviderFetchError only when no response could be obtained at all.
        """
        attempt = 0
        while True:
            self._pace()
            try:
                response = self._client.request(
                    method,
                    url,
                    params=dict(params) if params is not None else None,
                    headers=dict(headers) if headers is not None else None,
                    json=dict(json_body) if json_body is not None else None,
                )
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
