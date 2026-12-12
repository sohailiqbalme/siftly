"""Typed view of the `llm` section of config/providers.yaml (rule 10).

Model names, timeouts, and shadow prices live in config, never in code.
This module only parses that section into frozen dataclasses; a missing
or malformed value is a configuration error and raises `ValueError`
(the caller then uses the deterministic fallback, fail closed).
"""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

from app.core.config import load_domain_config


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
        return Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError(f"providers.yaml {where} must be a decimal number") from exc


def parse_llm_settings(raw_config: dict[str, Any]) -> LlmSettings:
    """Parse the whole providers.yaml mapping into `LlmSettings`."""
    llm = _mapping(raw_config.get("llm"), "llm")
    shadow = _mapping(llm.get("shadow_price_usd_per_1m_tokens"), "llm.shadow_price")
    breaker = _mapping(llm.get("circuit_breaker"), "llm.circuit_breaker")
    primary = str(llm.get("primary", ""))
    backup = str(llm.get("backup", ""))
    providers: dict[str, LlmProviderSettings] = {}
    for name in {primary, backup}:
        if not name:
            continue
        section = _mapping(llm.get(name), f"llm.{name}")
        prices = _mapping(shadow.get(name), f"llm.shadow_price.{name}")
        providers[name] = LlmProviderSettings(
            provider=name,
            model=str(section["model"]),
            base_url=str(section["base_url"]).rstrip("/"),
            timeout_seconds=float(section["timeout_seconds"]),
            shadow_input_usd_per_1m=_decimal(prices["input"], f"shadow {name} input"),
            shadow_output_usd_per_1m=_decimal(prices["output"], f"shadow {name} output"),
        )
    if not providers:
        raise ValueError("providers.yaml llm section names no provider")
    return LlmSettings(
        primary=primary,
        backup=backup,
        total_budget_seconds=float(llm["total_budget_seconds"]),
        max_output_tokens=int(llm["max_output_tokens"]),
        temperature=float(llm["temperature"]),
        circuit_failure_threshold=int(breaker["failure_threshold"]),
        circuit_cooldown_seconds=float(breaker["cooldown_seconds"]),
        shadow_price_version=str(shadow.get("version", "")),
        providers=providers,
    )


def load_llm_settings() -> LlmSettings:
    """Load and parse config/providers.yaml (cached by the config loader)."""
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
