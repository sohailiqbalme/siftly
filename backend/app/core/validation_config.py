# core — FR-3 validation thresholds from config/validation.yaml (AUD-029).
"""Single source of truth for the provisional validation constants that
used to live in code (400 stale days, 1000x scale factor, VAL-015 floor,
VAL-012 rounding tolerance). Invalid config raises ValueError naming the
key — a malformed threshold must never silently fall back to a guess.
"""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.core.config import load_domain_config

_KNOWN_KEYS = frozenset(
    {
        "version",
        "stale_annual_days",
        "scale_factor_threshold",
        "val_015_baseline_floor",
        "val_012_rounding_tolerance",
    }
)


@dataclass(frozen=True)
class ValidationThresholds:
    """Parsed config/validation.yaml (provisional, supervisor-owned)."""

    version: str
    stale_annual_days: int
    scale_factor_threshold: Decimal
    val_015_baseline_floor: Decimal
    val_012_rounding_tolerance: Decimal


def _decimal(raw: dict[str, Any], key: str) -> Decimal:
    value = raw.get(key)
    if isinstance(value, bool) or value is None:
        raise ValueError(f"validation.yaml {key} must be a positive number, got {value!r}")
    try:
        parsed = Decimal(str(value).strip())
    except InvalidOperation as exc:
        raise ValueError(f"validation.yaml {key} is not a number: {value!r}") from exc
    if not parsed.is_finite() or parsed <= 0:
        raise ValueError(f"validation.yaml {key} must be positive and finite, got {value!r}")
    return parsed


def parse_validation_thresholds(raw: dict[str, Any]) -> ValidationThresholds:
    """Validate a parsed validation.yaml mapping (pure)."""
    unknown = set(raw) - _KNOWN_KEYS
    if unknown:
        raise ValueError(f"Unknown key(s) in validation.yaml: {sorted(unknown)}")
    version = raw.get("version")
    if not isinstance(version, str) or not version.strip():
        raise ValueError("validation.yaml version must be non-empty text")
    stale = raw.get("stale_annual_days")
    if isinstance(stale, bool) or not isinstance(stale, int) or not 1 <= stale <= 3650:
        raise ValueError(
            f"validation.yaml stale_annual_days must be a whole number of days, got {stale!r}"
        )
    return ValidationThresholds(
        version=version.strip(),
        stale_annual_days=stale,
        scale_factor_threshold=_decimal(raw, "scale_factor_threshold"),
        val_015_baseline_floor=_decimal(raw, "val_015_baseline_floor"),
        val_012_rounding_tolerance=_decimal(raw, "val_012_rounding_tolerance"),
    )


@lru_cache(maxsize=1)
def validation_thresholds(config_dir: Path | None = None) -> ValidationThresholds:
    """Load validation thresholds from config (cached per process)."""
    return parse_validation_thresholds(load_domain_config("validation.yaml", config_dir=config_dir))
