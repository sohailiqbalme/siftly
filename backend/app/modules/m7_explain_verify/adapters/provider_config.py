"""Typed view of the `llm` section of config/providers.yaml (rule 10).

Model names, timeouts, and shadow prices live in config, never in code.
This module only parses that section into frozen dataclasses; a missing
or malformed value (empty model, non-HTTPS base URL, non-positive
timeout or budget, out-of-range temperature, negative shadow price) is
a configuration error and raises `ValueError` — malformed config fails
closed and the caller uses the deterministic fallback.

The optional `local` provider is the one exception to where settings
live: providers.yaml only selects it (`llm.primary` / `llm.backup` may
name `local`), while its URL, model, timeouts, and token limit come
from the `local` section of config/llm.yaml (local_llm_config.py),
with loopback-only locality enforced there. Naming `local` while it
is disabled or unconfigured in llm.yaml is a configuration error —
fail closed, never silently use a different provider. Its shadow
price is 0: the model runs on the user's own machine.

Shadow prices are dated estimates, not live prices: the config table
carries a version string (for example ``2026-12-12-estimate``) naming
when the paid-tier list prices were recorded. They exist only for
honest NFR-9 reporting of what free-tier tokens would have cost; the
free tiers actually cost 0. Recheck the providers' published paid
pricing and bump the version before relying on a shadow figure.
"""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

from app.core.config import load_domain_config
from app.core.security_guards import validate_outbound_url
from app.modules.m7_explain_verify.adapters.local_llm_config import (
    LocalLlmSettings,
    parse_local_llm_settings,
)


@dataclass(frozen=True)
class LlmProviderSettings:
    """One provider's model, endpoint, timeout, and shadow prices."""

    provider: str
    model: str
    base_url: str
    timeout_seconds: float
    shadow_input_usd_per_1m: Decimal
    shadow_output_usd_per_1m: Decimal


@dataclass(frozen=True)
class LlmSettings:
    """Shared LLM settings plus the per-provider settings by name."""

    primary: str
    backup: str
    total_budget_seconds: float
    max_output_tokens: int
    temperature: float
    circuit_failure_threshold: int
    circuit_cooldown_seconds: float
    shadow_price_version: str
    providers: dict[str, LlmProviderSettings]
    # Provisional free-tier guards from config (llm.daily_call_quota /
    # llm.max_concurrent_calls); defaults keep older config files valid.
    daily_call_quota: int = 500
    max_concurrent_calls: int = 4
    # Parsed config/llm.yaml `local` section, set only when providers.yaml
    # names `local` as primary or backup; None otherwise.
    local: LocalLlmSettings | None = None

    def provider(self, name: str) -> LlmProviderSettings:
        """Return one provider's settings or raise a config error."""
        try:
            return self.providers[name]
        except KeyError as exc:
            raise ValueError(f"providers.yaml llm section has no provider {name!r}") from exc


def _mapping(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"providers.yaml {where} must be a mapping")
    return value


def _decimal(value: Any, where: str) -> Decimal:
    try:
        parsed = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError(f"providers.yaml {where} must be a decimal number") from exc
    if not parsed.is_finite() or parsed < 0:
        raise ValueError(f"providers.yaml {where} must be a non-negative number")
    return parsed


def _positive_float(value: Any, where: str) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"providers.yaml {where} must be a number") from exc
    if parsed != parsed or parsed in (float("inf"), float("-inf")) or parsed <= 0:
        raise ValueError(f"providers.yaml {where} must be positive")
    return parsed


def _non_empty_str(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"providers.yaml {where} must be a non-empty string")
    return value.strip()


def _guard_int(value: Any, where: str, default: int, minimum: int) -> int:
    """A provisional guard number from config; absent = default, bad = error."""
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"providers.yaml {where} must be an integer >= {minimum}")
    return value


def parse_llm_settings(
    raw_config: dict[str, Any], local_raw_config: dict[str, Any] | None = None
) -> LlmSettings:
    """Parse the whole providers.yaml mapping into `LlmSettings`.

    `local_raw_config` is the parsed config/llm.yaml mapping, needed
    only when providers.yaml names `local`; when omitted it is loaded
    from disk in that case. Tests inject it so no file is read.
    """
    llm = _mapping(raw_config.get("llm"), "llm")
    shadow = _mapping(llm.get("shadow_price_usd_per_1m_tokens"), "llm.shadow_price")
    breaker = _mapping(llm.get("circuit_breaker"), "llm.circuit_breaker")
    primary = str(llm.get("primary", ""))
    backup = str(llm.get("backup", ""))
    local: LocalLlmSettings | None = None
    if "local" in {primary, backup}:
        local = parse_local_llm_settings(
            local_raw_config if local_raw_config is not None else load_domain_config("llm.yaml")
        )
        if local is None or not local.enabled:
            raise ValueError(
                "providers.yaml names local as an LLM provider but "
                "config/llm.yaml does not enable it (local.enabled)"
            )
    providers: dict[str, LlmProviderSettings] = {}
    for name in {primary, backup}:
        if not name:
            continue
        if name == "local" and local is not None:
            providers[name] = LlmProviderSettings(
                provider="local",
                model=local.model,
                base_url=local.base_url,
                timeout_seconds=local.timeout_seconds,
                shadow_input_usd_per_1m=Decimal("0"),
                shadow_output_usd_per_1m=Decimal("0"),
            )
            continue
        section = _mapping(llm.get(name), f"llm.{name}")
        prices = _mapping(shadow.get(name), f"llm.shadow_price.{name}")
        base_url = _non_empty_str(section["base_url"], f"llm.{name}.base_url")
        if not base_url.startswith("https://"):
            # Keys travel in headers to this URL; plain HTTP would leak
            # them, so a non-HTTPS endpoint is a config error.
            raise ValueError(f"providers.yaml llm.{name}.base_url must use https")
        # SSRF pin (P10-009): a config edit cannot point a named
        # provider (and its header key) at another host.
        _pinned_hosts = {
            "gemini": frozenset({"generativelanguage.googleapis.com"}),
            "groq": frozenset({"api.groq.com"}),
        }.get(name)
        if _pinned_hosts is not None:
            try:
                base_url = validate_outbound_url(base_url, allowed_hosts=_pinned_hosts)
            except ValueError:
                raise ValueError(
                    f"providers.yaml llm.{name}.base_url host is not the pinned provider host"
                ) from None
        providers[name] = LlmProviderSettings(
            provider=name,
            model=_non_empty_str(section["model"], f"llm.{name}.model"),
            base_url=base_url.rstrip("/"),
            timeout_seconds=_positive_float(
                section["timeout_seconds"], f"llm.{name}.timeout_seconds"
            ),
            shadow_input_usd_per_1m=_decimal(prices["input"], f"shadow {name} input"),
            shadow_output_usd_per_1m=_decimal(prices["output"], f"shadow {name} output"),
        )
    if not providers:
        raise ValueError("providers.yaml llm section names no provider")
    max_output_tokens = llm["max_output_tokens"]
    if (
        not isinstance(max_output_tokens, int)
        or isinstance(max_output_tokens, bool)
        or max_output_tokens <= 0
    ):
        raise ValueError("providers.yaml llm.max_output_tokens must be a positive integer")
    try:
        temperature = float(llm["temperature"])
    except (TypeError, ValueError) as exc:
        raise ValueError("providers.yaml llm.temperature must be a number") from exc
    if temperature != temperature or temperature < 0 or temperature > 2:
        raise ValueError("providers.yaml llm.temperature must be between 0 and 2")
    failure_threshold = breaker["failure_threshold"]
    if (
        not isinstance(failure_threshold, int)
        or isinstance(failure_threshold, bool)
        or failure_threshold < 1
    ):
        raise ValueError("providers.yaml llm.circuit_breaker.failure_threshold must be >= 1")
    cooldown = float(breaker["cooldown_seconds"])
    if cooldown != cooldown or cooldown < 0:
        raise ValueError("providers.yaml llm.circuit_breaker.cooldown_seconds must be >= 0")
    total_budget = _positive_float(llm["total_budget_seconds"], "llm.total_budget_seconds")
    if local is not None:
        # A local model on CPU can be far slower than the free tiers;
        # its own total budget from config/llm.yaml widens the shared
        # failover budget so the local attempt is not cut off by the
        # free-tier number. Without local, the budget is unchanged.
        total_budget = max(total_budget, local.total_budget_seconds)
    return LlmSettings(
        primary=primary,
        backup=backup,
        total_budget_seconds=total_budget,
        max_output_tokens=max_output_tokens,
        temperature=temperature,
        circuit_failure_threshold=failure_threshold,
        circuit_cooldown_seconds=cooldown,
        shadow_price_version=str(shadow.get("version", "")),
        daily_call_quota=_guard_int(llm.get("daily_call_quota"), "llm.daily_call_quota", 500, 0),
        max_concurrent_calls=_guard_int(
            llm.get("max_concurrent_calls"), "llm.max_concurrent_calls", 4, 1
        ),
        providers=providers,
        local=local,
    )


def load_llm_settings() -> LlmSettings:
    """Load and parse config/providers.yaml (cached by the config loader).

    config/llm.yaml is read only when providers.yaml names `local`, so
    a missing or malformed local section can never break Gemini/Groq.
    """
    try:
        return parse_llm_settings(load_domain_config("providers.yaml"))
    except KeyError as exc:
        raise ValueError(f"providers.yaml llm section is missing {exc}") from exc


def shadow_cost_usd(
    provider: LlmProviderSettings, input_tokens: int, output_tokens: int
) -> Decimal:
    """What the same tokens would cost on the paid tier (NFR-9 shadow).

    Exact Decimal arithmetic from the config price table (USD per 1M
    tokens). The free tiers actually cost 0; this is reporting only.
    """
    return (
        Decimal(input_tokens) * provider.shadow_input_usd_per_1m
        + Decimal(output_tokens) * provider.shadow_output_usd_per_1m
    ) / Decimal(1_000_000)
