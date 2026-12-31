"""One JSON POST to an LLM provider, with honest failure categories.

Timeout, network error, any non-200 status (429 rate limit, 5xx, or a
configuration error such as 401/404), and a non-JSON body all become
`LlmProviderError` so the caller can fail over. The API key travels in
a header only — never in the URL — and neither the key nor the response
body is copied into the error or any log.
"""

from typing import Any

import httpx

from app.core.security_guards import outbound_host, validate_outbound_url
from app.modules.m7_explain_verify.adapters.llm_adapter import LlmProviderError


def post_provider_json(
    client: httpx.Client,
    *,
    provider: str,
    url: str,
    headers: dict[str, str],
    payload: dict[str, Any],
    timeout_seconds: float,
    allowed_hosts: frozenset[str] | None = None,
    allow_loopback_http: bool = False,
) -> dict[str, Any]:
    """POST `payload` as JSON and return the decoded JSON object.

    SSRF pin (P10-009): the URL is validated against the provider's
    pinned hosts before any request; a blocked URL is a provider
    failure (failover/fallback), never a fetch.
    """
    allowed = allowed_hosts
    if allowed is None:
        host = outbound_host(url)
        allowed = frozenset({host}) if host else frozenset()
    try:
        url = validate_outbound_url(
            url, allowed_hosts=allowed, allow_loopback_http=allow_loopback_http
        )
    except ValueError:
        raise LlmProviderError(provider, "blocked_url") from None
    try:
        response = client.post(url, json=payload, headers=headers, timeout=timeout_seconds)
    except httpx.TimeoutException as exc:
        raise LlmProviderError(provider, "timeout") from exc
    except httpx.HTTPError as exc:
        raise LlmProviderError(provider, "network_error") from exc
    if response.status_code != 200:
        raise LlmProviderError(
            provider, f"http_{response.status_code}", status_code=response.status_code
        )
    try:
        decoded = response.json()
    except ValueError as exc:
        raise LlmProviderError(provider, "invalid_json") from exc
    if not isinstance(decoded, dict):
        raise LlmProviderError(provider, "invalid_json")
    return decoded
