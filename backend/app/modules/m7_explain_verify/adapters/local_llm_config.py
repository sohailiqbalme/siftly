"""Typed view of the `local` section of config/llm.yaml (rule 10).

The optional local LLM (any OpenAI-compatible server the user runs
themselves — for example Ollama, llama.cpp, or LM Studio) is configured
here, not in config/providers.yaml: its URL, model name, timeouts, and
token limit live in config/llm.yaml so enabling it never edits the
Gemini/Groq free-tier settings. Selection still happens in
config/providers.yaml (`llm.primary` / `llm.backup` may name `local`);
this module only parses and validates the local section.

Locality is the safety rule. By default the base URL must be loopback
(`localhost`, a `*.localhost` name, or a loopback IP such as
127.0.0.1 / ::1), so verified evidence and the user's question never
leave the machine. Any other host — a LAN address included — is a
configuration error unless `allow_non_local: true` is set explicitly
in config, and even then the URL must use HTTPS so evidence is never
sent in plain text. Hostnames other than localhost are never resolved
to check locality: a name that resolves locally today could resolve
elsewhere tomorrow, so use 127.0.0.1 for a local server. Credentials,
query strings, and fragments in the URL are rejected; an optional API
key lives in .env only (`LOCAL_SERVER_API_KEY`) and travels in a header.

Malformed values raise `ValueError` — bad config fails closed and the
caller uses the deterministic fallback, exactly like the Gemini/Groq
config in provider_config.py.
"""

import ipaddress
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

from app.core.config import load_domain_config


@dataclass(frozen=True)
class LocalLlmSettings:
    """One local server's endpoint, model, limits, and locality flags."""

    enabled: bool
    base_url: str
    model: str
    timeout_seconds: float
    total_budget_seconds: float
    max_output_tokens: int
    temperature: float
    max_concurrent_calls: int = 1
    allow_non_local: bool = False
    request_json_object: bool = True


def is_loopback_host(hostname: str) -> bool:
    """True only for localhost names and loopback IP literals.

    No DNS lookup is done: any other hostname is treated as non-local
    even if it would resolve to this machine.
    """
    host = hostname.strip().lower().rstrip(".")
    if host == "localhost" or host.endswith(".localhost"):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def validate_local_base_url(base_url: str, *, allow_non_local: bool) -> str:
    """Return the normalised base URL, or raise a config error.

    Loopback URLs may use HTTP (the traffic never leaves the machine).
    A non-loopback URL needs the explicit `allow_non_local` config
    flag and HTTPS; without the flag it is rejected before any request
    is built, so evidence can never be sent to a remote host by a
    mistyped config.
    """
    if not isinstance(base_url, str) or not base_url.strip():
        raise ValueError("llm.yaml local.base_url must be a non-empty string")
    candidate = base_url.strip()
    parsed = urlparse(candidate)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("llm.yaml local.base_url must be an absolute http(s) URL")
    if parsed.username or parsed.password:
        raise ValueError("llm.yaml local.base_url must not contain credentials")
    if parsed.query or parsed.fragment:
        raise ValueError("llm.yaml local.base_url must not contain a query or fragment")
    try:
        # Accessing .port raises ValueError for an out-of-range port.
        _ = parsed.port
    except ValueError as exc:
        raise ValueError("llm.yaml local.base_url has an invalid port") from exc
    if not is_loopback_host(parsed.hostname):
        if not allow_non_local:
            raise ValueError(
                "llm.yaml local.base_url is not a loopback address; "
                "refusing to send evidence to a non-local host "
                "(set local.allow_non_local: true only if you mean it)"
            )
        if parsed.scheme != "https":
            raise ValueError("llm.yaml local.base_url must use https when allow_non_local is true")
    return candidate.rstrip("/")


def _bool(value: Any, where: str, default: bool | None = None) -> bool:
    if value is None and default is not None:
        return default
    if not isinstance(value, bool):
        raise ValueError(f"llm.yaml {where} must be true or false")
    return value


def _positive_float(value: Any, where: str) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"llm.yaml {where} must be a number") from exc
    if parsed != parsed or parsed in (float("inf"), float("-inf")) or parsed <= 0:
        raise ValueError(f"llm.yaml {where} must be positive")
    return parsed


def _positive_int(value: Any, where: str, default: int | None = None) -> int:
    if value is None and default is not None:
        return default
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"llm.yaml {where} must be a positive integer")
    return value


def parse_local_llm_settings(raw_config: dict[str, Any]) -> LocalLlmSettings | None:
    """Parse the `local` section of an llm.yaml mapping.

    Returns None when the file has no `local` section at all (the
    local provider is simply not configured). A present but malformed
    section raises `ValueError`. A disabled section may leave the
    model blank; an enabled one must name a model.
    """
    section = raw_config.get("local")
    if section is None:
        return None
    if not isinstance(section, dict):
        raise ValueError("llm.yaml local section must be a mapping")
    enabled = _bool(section.get("enabled"), "local.enabled")
    allow_non_local = _bool(section.get("allow_non_local"), "local.allow_non_local", False)
    model = section.get("model")
    if not isinstance(model, str):
        raise ValueError("llm.yaml local.model must be a string")
    model = model.strip()
    if enabled and not model:
        raise ValueError("llm.yaml local.model must name a model when local is enabled")
    timeout = _positive_float(section.get("timeout_seconds"), "local.timeout_seconds")
    total_budget = _positive_float(
        section.get("total_budget_seconds"), "local.total_budget_seconds"
    )
    if total_budget < timeout:
        raise ValueError("llm.yaml local.total_budget_seconds must be >= local.timeout_seconds")
    raw_temperature = section.get("temperature")
    if isinstance(raw_temperature, bool) or raw_temperature is None:
        raise ValueError("llm.yaml local.temperature must be a number")
    try:
        temperature = float(str(raw_temperature))
    except ValueError as exc:
        raise ValueError("llm.yaml local.temperature must be a number") from exc
    if temperature != temperature or temperature < 0 or temperature > 2:
        raise ValueError("llm.yaml local.temperature must be between 0 and 2")
    raw_base_url = section.get("base_url")
    return LocalLlmSettings(
        enabled=enabled,
        base_url=validate_local_base_url(
            raw_base_url if isinstance(raw_base_url, str) else "",
            allow_non_local=allow_non_local,
        ),
        model=model,
        timeout_seconds=timeout,
        total_budget_seconds=total_budget,
        max_output_tokens=_positive_int(
            section.get("max_output_tokens"), "local.max_output_tokens"
        ),
        temperature=temperature,
        max_concurrent_calls=_positive_int(
            section.get("max_concurrent_calls"), "local.max_concurrent_calls", 1
        ),
        allow_non_local=allow_non_local,
        request_json_object=_bool(
            section.get("request_json_object"), "local.request_json_object", True
        ),
    )


def load_local_llm_settings() -> LocalLlmSettings | None:
    """Load and parse config/llm.yaml (cached by the config loader)."""
    return parse_local_llm_settings(load_domain_config("llm.yaml"))
