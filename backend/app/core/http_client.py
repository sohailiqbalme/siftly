"""Shared outbound HTTP client with timeouts and bounded retries (FR-24.3)."""

import time
from collections.abc import Mapping

import httpx

DEFAULT_TIMEOUT_SECONDS = 10.0
DEFAULT_MAX_RETRIES = 2
DEFAULT_BACKOFF_SECONDS = 0.5


def build_http_client(
    headers: Mapping[str, str] | None = None,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> httpx.Client:
    """Create a configured httpx client with explicit timeout."""
    return httpx.Client(
        headers=dict(headers) if headers is not None else None,
        timeout=httpx.Timeout(timeout_seconds),
        follow_redirects=False,
    )


def get_with_retry(
    client: httpx.Client,
    url: str,
    params: Mapping[str, str] | None = None,
    max_retries: int = DEFAULT_MAX_RETRIES,
    backoff_seconds: float = DEFAULT_BACKOFF_SECONDS,
) -> httpx.Response:
    """Perform a GET request with bounded retries on network errors or 5xx responses."""
    last_error: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            response = client.get(url, params=params)
            if response.status_code < 500 or attempt == max_retries:
                return response
        except httpx.HTTPError as exc:
            last_error = exc
            if attempt == max_retries:
                raise
        time.sleep(backoff_seconds * (2**attempt))

    if last_error is not None:
        raise last_error
    raise RuntimeError("Unreachable retry state")
