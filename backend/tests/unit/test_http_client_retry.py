"""Review Round 2 (D1) — M27: http_client 429 retry path (FR-24.3).

MockTransport only; no real network. `time.sleep` is patched to *record* the
delay instead of paying it: the Retry-After "120" case is capped at 60 s and
a real sleep would stall the suite for a minute per case. The delay value
(the logic under test) is asserted exactly; the sleep call itself is the
only thing not really waited on.
"""

import time
from email.utils import formatdate
from unittest.mock import patch

import httpx
import pytest

from app.core import http_client

pytestmark = pytest.mark.unit


def _transport(
    responses: list[httpx.Response],
) -> tuple[httpx.MockTransport, dict[str, int]]:
    """A MockTransport serving the given responses in order, counting hits."""
    calls = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        index = min(calls["count"], len(responses) - 1)
        calls["count"] += 1
        return responses[index]

    return httpx.MockTransport(handler), calls


def _response(status: int, retry_after: str | None = None) -> httpx.Response:
    headers = {"Retry-After": retry_after} if retry_after is not None else {}
    return httpx.Response(status, headers=headers)


def test_retry_after_120_seconds_is_capped_at_60() -> None:
    """M27: Retry-After '120' retries after the 60 s cap, then succeeds."""
    transport, calls = _transport([_response(429, "120"), _response(200)])
    client = httpx.Client(transport=transport)
    with patch.object(time, "sleep") as sleep:
        result = http_client.get_with_retry(client, "https://example.test/x")
    assert result.status_code == 200
    assert calls["count"] == 2
    sleep.assert_called_once_with(60.0)


def test_retry_after_http_date_is_capped_at_60() -> None:
    """M27: an HTTP-date Retry-After ~120 s out is also capped at 60 s."""
    http_date = formatdate(time.time() + 120, usegmt=True)
    transport, calls = _transport([_response(429, http_date), _response(200)])
    client = httpx.Client(transport=transport)
    with patch.object(time, "sleep") as sleep:
        result = http_client.get_with_retry(client, "https://example.test/x")
    assert result.status_code == 200
    assert calls["count"] == 2
    sleep.assert_called_once_with(60.0)


def test_retry_after_over_60_seconds_is_capped() -> None:
    """M27: Retry-After '90' (>60) retries after exactly the 60 s cap."""
    transport, calls = _transport([_response(429, "90"), _response(200)])
    client = httpx.Client(transport=transport)
    with patch.object(time, "sleep") as sleep:
        result = http_client.get_with_retry(client, "https://example.test/x")
    assert result.status_code == 200
    assert calls["count"] == 2
    sleep.assert_called_once_with(60.0)


def test_retry_after_under_cap_is_honoured() -> None:
    """M27: Retry-After '30' (under the cap) retries after 30 s."""
    transport, calls = _transport([_response(429, "30"), _response(200)])
    client = httpx.Client(transport=transport)
    with patch.object(time, "sleep") as sleep:
        result = http_client.get_with_retry(client, "https://example.test/x")
    assert result.status_code == 200
    assert calls["count"] == 2
    sleep.assert_called_once_with(30.0)


def test_garbage_retry_after_falls_back_to_exponential_backoff() -> None:
    """M27: an unusable Retry-After falls back to backoff * 2**attempt."""
    transport, calls = _transport([_response(429, "not-a-date"), _response(200)])
    client = httpx.Client(transport=transport)
    with patch.object(time, "sleep") as sleep:
        result = http_client.get_with_retry(client, "https://example.test/x", backoff_seconds=0.25)
    assert result.status_code == 200
    assert calls["count"] == 2
    sleep.assert_called_once_with(0.25)


def test_always_429_retries_max_times_then_returns_429() -> None:
    """M27: a persistent 429 is retried max_retries times, then returned."""
    transport, calls = _transport([_response(429)])
    client = httpx.Client(transport=transport)
    with patch.object(time, "sleep") as sleep:
        result = http_client.get_with_retry(
            client, "https://example.test/x", max_retries=2, backoff_seconds=0.25
        )
    assert result.status_code == 429
    assert calls["count"] == 3
    assert sleep.call_count == 2
    assert [call.args[0] for call in sleep.call_args_list] == [0.25, 0.5]


def test_persistent_500_returns_the_last_response() -> None:
    """m-P23: a persistent 5xx is retried max_retries times, then the last 500 is returned."""
    transport, calls = _transport([_response(500)])
    client = httpx.Client(transport=transport)
    with patch.object(time, "sleep") as sleep:
        result = http_client.get_with_retry(
            client, "https://example.test/x", max_retries=2, backoff_seconds=0.25
        )
    assert result.status_code == 500
    assert calls["count"] == 3
    assert sleep.call_count == 2
    assert [call.args[0] for call in sleep.call_args_list] == [0.25, 0.5]


def test_transport_error_after_retries_raises_the_last_error() -> None:
    """m-P23: an exhausted transport error re-raises the last error, not a fallback."""
    attempts = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        raise httpx.ConnectError("boom", request=request)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with patch.object(time, "sleep"):
        with pytest.raises(httpx.ConnectError, match="boom"):
            http_client.get_with_retry(
                client, "https://example.test/x", max_retries=2, backoff_seconds=0.25
            )
    assert attempts["count"] == 3


def test_parse_retry_after_forms() -> None:
    """M27: seconds parse as floats, garbage is None, a past date is negative."""
    assert http_client._parse_retry_after("120") == 120.0
    assert http_client._parse_retry_after("  5  ") == 5.0
    assert http_client._parse_retry_after("not-a-date") is None
    past_date = formatdate(time.time() - 60, usegmt=True)
    parsed = http_client._parse_retry_after(past_date)
    assert parsed is not None and parsed < 0


def test_retry_after_delay_ignores_negative_or_missing_values() -> None:
    """M27: a negative or missing Retry-After falls back to the backoff."""
    negative = _response(429, "-5")
    assert http_client._retry_after_delay(negative, 1, 0.5) == 1.0
    missing = _response(429)
    assert http_client._retry_after_delay(missing, 2, 0.5) == 2.0


def test_mixed_429_then_transport_error_raises_the_last_error() -> None:
    """m-P23: when the last attempt fails with a transport error, it is raised —
    an earlier 429 response must not be returned instead."""
    outcomes: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        outcomes.append("429" if not outcomes else "error")
        if len(outcomes) == 1:
            return httpx.Response(429)
        raise httpx.ConnectError("boom", request=request)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with patch.object(time, "sleep"):
        with pytest.raises(httpx.ConnectError, match="boom"):
            http_client.get_with_retry(
                client, "https://example.test/x", max_retries=2, backoff_seconds=0.25
            )
    assert outcomes == ["429", "error", "error"]


def test_mixed_transport_error_then_500_returns_the_last_response() -> None:
    """m-P23: when the last attempt returns a 5xx, it is returned — an earlier
    transport error must not be raised instead."""
    outcomes: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        outcomes.append("error" if not outcomes else "500")
        if len(outcomes) == 1:
            raise httpx.ConnectError("boom", request=request)
        return httpx.Response(500)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with patch.object(time, "sleep"):
        result = http_client.get_with_retry(
            client, "https://example.test/x", max_retries=2, backoff_seconds=0.25
        )
    assert result.status_code == 500
    assert outcomes == ["error", "500", "500"]


def test_build_http_client_ignores_polluted_proxy_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Round 2 (D1 M28 follow-up): build_http_client works when NO_PROXY
    holds bracketed IPv6 entries ([::1]).

    A bare httpx.Client() reads the proxy environment (trust_env=True)
    and raises InvalidURL on such entries — reproduced on this VM
    (``Invalid port: ':1]'``). The app's clients call SEC/local services
    directly, so build_http_client sets trust_env=False; this test pins
    that, with the polluted env present, and proves the bare client
    really does fail under it (so the test would catch a regression).

    The proxy itself is pinned to a plain HTTP proxy (BUG-10): inheriting
    the ambient environment made this test depend on the machine it ran
    on — under ALL_PROXY=socks5://... a bare client raises ImportError
    for the missing optional socksio package instead of InvalidURL, so
    the suite only passed where httpx[socks] happened to be installed.
    The app never uses a proxy, so socksio is not a dependency; the
    environment under test is set here, not inherited.
    """
    for name in ("http_proxy", "HTTP_PROXY", "https_proxy", "HTTPS_PROXY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ALL_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("all_proxy", "http://127.0.0.1:9")
    monkeypatch.setenv("NO_PROXY", "localhost,127.0.0.1,::1,[::1]")
    monkeypatch.setenv("no_proxy", "localhost,127.0.0.1,::1,[::1]")
    with pytest.raises(httpx.InvalidURL):
        httpx.Client()
    client = http_client.build_http_client()
    try:
        assert client.trust_env is False
    finally:
        client.close()


def test_build_http_client_ignores_socks_proxy_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """BUG-10 regression: a SOCKS proxy in the environment needs no socksio.

    httpx only supports SOCKS through the optional httpx[socks] extra
    (socksio), which this project does not declare: every production
    client is built by build_http_client with trust_env=False and calls
    its provider directly, so the ambient proxy is never read. Pin that
    constructing the production client under ALL_PROXY=socks5://...
    works with socksio absent, instead of adding the dependency.
    """
    for name in ("http_proxy", "HTTP_PROXY", "https_proxy", "HTTPS_PROXY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ALL_PROXY", "socks5://127.0.0.1:1080")
    monkeypatch.setenv("all_proxy", "socks5://127.0.0.1:1080")
    monkeypatch.delenv("NO_PROXY", raising=False)
    monkeypatch.delenv("no_proxy", raising=False)
    client = http_client.build_http_client()
    try:
        assert client.trust_env is False
    finally:
        client.close()
