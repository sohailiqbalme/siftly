# m4_risk — risk-rule thresholds from config/risk_rules.yaml (FR-6).
"""Thresholds live only in config, never in code. Every threshold for
RULE-001–RULE-005 is null until the supervisor confirms a number
(TODO(supervisor)); no threshold number is invented here."""

import re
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


# threshold_version shape: MAJOR.MINOR.PATCH with an optional
# pre-release label, e.g. "0.1.0-provisional". Every threshold change
# must bump it, so a finding's recorded version always names the exact
# config it was judged against.
_VERSION_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")

# Keys the config file may carry. Anything else is a typo and an
# error, never silently ignored. filing_event_observation is the
# OBS-001 block, parsed by its own module, not a risk threshold.
_KNOWN_TOP_LEVEL_KEYS = frozenset({"threshold_version", "rules", "filing_event_observation"})
_KNOWN_ENTRY_KEYS = frozenset({"id", "name", "thresholds", "status"})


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

    def __post_init__(self) -> None:
        """Refuse a malformed set however it was built, not only via YAML.

        A NaN/Infinity threshold would make every rule comparison
        raise instead of reporting not-evaluated, so it is rejected
        here with the field named. Null stays valid: it means the
        supervisor has not set that threshold yet.
        """
        if not isinstance(self.version, str) or not _VERSION_RE.match(self.version.strip()):
            raise ValueError(
                "threshold_version must look like MAJOR.MINOR.PATCH with an "
                f"optional label (e.g. 0.1.0-provisional), got {self.version!r}"
            )
        for field in (
            "min_current_ratio",
            "min_quick_ratio",
            "min_net_margin",
            "max_debt_to_equity",
            "min_interest_coverage",
            "min_fcf_margin",
        ):
            value = getattr(self, field)
            if value is not None and not value.is_finite():
                raise ValueError(f"Threshold {field} must be a finite number, got {value!r}")
        periods = self.consecutive_declining_periods
        if periods is not None and (
            isinstance(periods, bool) or not isinstance(periods, int) or periods < 1
        ):
            raise ValueError(
                f"Threshold consecutive_declining_periods must be a whole "
                f"number of at least 1, got {periods!r}"
            )


def _parse_decimal(value: Any, *, rule_id: str, key: str) -> Decimal:
    """Parse one threshold value as Decimal or raise naming the bad value."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Decimal)):
        raise ValueError(f"Threshold {key} for {rule_id} must be a number, got {value!r}")
    try:
        parsed = Decimal(str(value).strip())
    except InvalidOperation as exc:
        raise ValueError(
            f"Threshold {key} for {rule_id} is not a number: {value!r}. "
            f"Write a plain number, or null while the supervisor has not set it."
        ) from exc
    if not parsed.is_finite():
        raise ValueError(
            f"Threshold {key} for {rule_id} must be a finite number, got {value!r}. "
            f"Write a plain number, or null while the supervisor has not set it."
        )
    return parsed


def _parse_period_count(value: Any, *, rule_id: str, key: str) -> int:
    """Parse the RULE-005 period count: a whole number of at least 1."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"Threshold {key} for {rule_id} must be a whole number, got {value!r}")
    if value < 1:
        raise ValueError(f"Threshold {key} for {rule_id} must be at least 1, got {value}")
    return value


def parse_thresholds(raw: dict[str, Any]) -> ThresholdSet:
    """Turn a parsed risk_rules.yaml mapping into a ThresholdSet (pure).

    Raises ValueError, naming the offending rule/key/value, on an
    unknown top-level or entry key, a malformed threshold_version, an
    unknown or duplicate rule id, an unknown threshold key, or a
    non-numeric/non-finite threshold value. A missing threshold key
    means null: not set yet, so that leg reports not-evaluated and
    never fires. No threshold number is ever invented here.
    """
    unknown_top = set(raw) - _KNOWN_TOP_LEVEL_KEYS
    if unknown_top:
        raise ValueError(
            f"Unknown top-level key(s) in risk_rules.yaml: {sorted(map(str, unknown_top))}. "
            f"Allowed keys: {sorted(_KNOWN_TOP_LEVEL_KEYS)}"
        )
    version = raw.get("threshold_version")
    if not isinstance(version, str) or not _VERSION_RE.match(version.strip()):
        raise ValueError(
            "risk_rules.yaml threshold_version must look like "
            "MAJOR.MINOR.PATCH with an optional label "
            f"(e.g. 0.1.0-provisional), got {version!r}. "
            "Bump it on every threshold change."
        )
    version = version.strip()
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
        unknown_entry_keys = set(entry) - _KNOWN_ENTRY_KEYS
        if unknown_entry_keys:
            raise ValueError(
                f"Unknown key(s) for {rule_id} in risk_rules.yaml: "
                f"{sorted(map(str, unknown_entry_keys))}. "
                f"Allowed keys: {sorted(_KNOWN_ENTRY_KEYS)}"
            )
        for text_key in ("name", "status"):
            text_value = entry.get(text_key)
            if text_value is not None and (
                not isinstance(text_value, str) or not text_value.strip()
            ):
                raise ValueError(
                    f"Rule {rule_id} {text_key} in risk_rules.yaml must be "
                    f"non-empty text, got {text_value!r}"
                )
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
