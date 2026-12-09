# m4_risk — risk-rule thresholds from config/risk_rules.yaml (FR-6).
"""Thresholds live only in config, never in code. Every threshold for
RULE-001–RULE-005 is null until the supervisor confirms a number
(TODO(supervisor)); no threshold number is invented here."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from app.core.config import load_domain_config

RULE_IDS: tuple[str, ...] = (
    "RULE-001",
    "RULE-002",
    "RULE-003",
    "RULE-004",
    "RULE-005",
    "RULE-006",
    "RULE-007",
    "RULE-008",
)

# Config key per rule id: threshold field name -> ThresholdSet attribute.
_THRESHOLD_KEYS: dict[str, dict[str, str]] = {
    "RULE-001": {
        "min_current_ratio": "min_current_ratio",
        "min_quick_ratio": "min_quick_ratio",
    },
    "RULE-002": {"min_net_margin": "min_net_margin"},
    "RULE-003": {
        "max_debt_to_equity": "max_debt_to_equity",
        "min_interest_coverage": "min_interest_coverage",
    },
    "RULE-004": {"min_fcf_margin": "min_fcf_margin"},
    "RULE-005": {"consecutive_declining_periods": "consecutive_declining_periods"},
    "RULE-006": {},
    "RULE-007": {},
    "RULE-008": {},
}


@dataclass(frozen=True)
class ThresholdSet:
    """One parsed copy of config/risk_rules.yaml (FR-6).

    Every threshold is None until the supervisor confirms a number
    (TODO(supervisor)). `consecutive_declining_periods` is a count of
    periods, not a money or ratio value, so it is an int, not a Decimal.
    """

    version: str
    min_current_ratio: Decimal | None = None
    min_quick_ratio: Decimal | None = None
    min_net_margin: Decimal | None = None
    max_debt_to_equity: Decimal | None = None
    min_interest_coverage: Decimal | None = None
    min_fcf_margin: Decimal | None = None
    consecutive_declining_periods: int | None = None


def _parse_decimal(value: Any, *, rule_id: str, key: str) -> Decimal:
    """Parse one threshold value as Decimal or raise naming the bad value."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Decimal)):
        raise ValueError(f"Threshold {key} for {rule_id} must be a number, got {value!r}")
    try:
        return Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError(f"Threshold {key} for {rule_id} is not a number: {value!r}") from exc


def _parse_period_count(value: Any, *, rule_id: str, key: str) -> int:
    """Parse the RULE-005 period count: a whole number of at least 1."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"Threshold {key} for {rule_id} must be a whole number, got {value!r}")
    if value < 1:
        raise ValueError(f"Threshold {key} for {rule_id} must be at least 1, got {value}")
    return value


def parse_thresholds(raw: dict[str, Any]) -> ThresholdSet:
    """Turn a parsed risk_rules.yaml mapping into a ThresholdSet (pure).

    Raises ValueError on an unknown rule id, an unknown threshold key, or a
    non-numeric threshold value. A missing threshold key means null.
    """
    version = raw.get("threshold_version")
    if not isinstance(version, str) or not version.strip():
        raise ValueError("risk_rules.yaml must carry a non-empty threshold_version")
    entries = raw.get("rules")
    if not isinstance(entries, list):
        raise ValueError("risk_rules.yaml must carry a 'rules' list")
    seen: set[str] = set()
    values: dict[str, Decimal | int | None] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError(f"Each rule entry in risk_rules.yaml must be a mapping, got {entry!r}")
        rule_id = entry.get("id")
        if not isinstance(rule_id, str) or rule_id not in _THRESHOLD_KEYS:
            raise ValueError(f"Unknown rule id in risk_rules.yaml: {rule_id!r}")
        if rule_id in seen:
            raise ValueError(f"Duplicate rule id in risk_rules.yaml: {rule_id}")
        seen.add(rule_id)
        thresholds = entry.get("thresholds")
        if not isinstance(thresholds, dict):
            raise ValueError(f"Rule {rule_id} in risk_rules.yaml must carry a thresholds mapping")
        for key, field in _THRESHOLD_KEYS[rule_id].items():
            raw_value = thresholds.get(key)
            if raw_value is None:
                values[field] = None
            elif field == "consecutive_declining_periods":
                values[field] = _parse_period_count(raw_value, rule_id=rule_id, key=key)
            else:
                values[field] = _parse_decimal(raw_value, rule_id=rule_id, key=key)
        unknown_keys = set(thresholds) - set(_THRESHOLD_KEYS[rule_id])
        if unknown_keys:
            raise ValueError(f"Unknown threshold key(s) for {rule_id}: {sorted(unknown_keys)}")
    missing = set(RULE_IDS) - seen
    if missing:
        raise ValueError(f"risk_rules.yaml is missing rule(s): {sorted(missing)}")

    def _decimal_field(field: str) -> Decimal | None:
        """Return one parsed Decimal threshold (None when unset)."""
        value = values.get(field)
        if value is None or isinstance(value, Decimal):
            return value
        raise ValueError(f"Internal threshold parse error for {field}: {value!r}")

    def _count_field(field: str) -> int | None:
        """Return the parsed RULE-005 period count (None when unset)."""
        value = values.get(field)
        if value is None or isinstance(value, int):
            return value
        raise ValueError(f"Internal threshold parse error for {field}: {value!r}")

    return ThresholdSet(
        version=version,
        min_current_ratio=_decimal_field("min_current_ratio"),
        min_quick_ratio=_decimal_field("min_quick_ratio"),
        min_net_margin=_decimal_field("min_net_margin"),
        max_debt_to_equity=_decimal_field("max_debt_to_equity"),
        min_interest_coverage=_decimal_field("min_interest_coverage"),
        min_fcf_margin=_decimal_field("min_fcf_margin"),
        consecutive_declining_periods=_count_field("consecutive_declining_periods"),
    )


def load_thresholds(config_dir: Path | None = None) -> ThresholdSet:
    """Load the threshold set from config/risk_rules.yaml at run time (FR-6)."""
    return parse_thresholds(load_domain_config("risk_rules.yaml", config_dir=config_dir))
