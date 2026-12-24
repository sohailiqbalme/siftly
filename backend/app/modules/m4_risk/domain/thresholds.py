# m4_risk — risk-rule thresholds from config/risk_rules.yaml (FR-6).
"""Thresholds live only in config, never in code. The shipped
RULE-001–RULE-005 values are project-defined screening parameters
decided internally under D103 (docs/decisions/D103_RISK_THRESHOLDS.md),
not regulatory or universal standards; no threshold number is invented
here. A null/absent threshold is the explicit ``not_configured`` state.

RM-07 hardening: each threshold carries unit + source, each rule carries
enabled + sector applicability, and values are range-checked (a negative
minimum ratio or a margin threshold of 50 — a percent written where a
ratio belongs — is a config error, not a silently useless rule).
Test-only threshold sets are labelled through ``source`` so evidence
never presents a test number as a configured project threshold.
"""

import re
from dataclasses import dataclass, field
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

# Allowed range per threshold field: (low, high, unit). Margin thresholds
# are ratios, so [-1, 1] catches a percent (50) written by mistake.
_THRESHOLD_RANGES: dict[str, tuple[Decimal, Decimal, str]] = {
    "min_current_ratio": (Decimal("0"), Decimal("100"), "x"),
    "min_quick_ratio": (Decimal("0"), Decimal("100"), "x"),
    "min_net_margin": (Decimal("-1"), Decimal("1"), "ratio"),
    "max_debt_to_equity": (Decimal("0"), Decimal("1000"), "x"),
    "min_interest_coverage": (Decimal("0"), Decimal("1000"), "x"),
    "min_fcf_margin": (Decimal("-1"), Decimal("1"), "ratio"),
}

_VERSION_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")
_KNOWN_TOP_LEVEL_KEYS = frozenset(
    {"threshold_version", "threshold_source", "rules", "filing_event_observation"}
)
_KNOWN_ENTRY_KEYS = frozenset(
    {"id", "name", "thresholds", "status", "enabled", "applicable_sectors"}
)
_KNOWN_THRESHOLD_KEYS = frozenset({"value", "unit", "source"})


@dataclass(frozen=True)
class ThresholdSet:
    """One parsed copy of config/risk_rules.yaml (FR-6).

    A threshold is None only when config leaves it null (the shipped
    config sets all seven, D103). ``source`` labels where the set came
    from: the config file,
    or ``test_only`` for sets constructed in tests.
    """

    version: str
    min_current_ratio: Decimal | None = None
    min_quick_ratio: Decimal | None = None
    min_net_margin: Decimal | None = None
    max_debt_to_equity: Decimal | None = None
    min_interest_coverage: Decimal | None = None
    min_fcf_margin: Decimal | None = None
    consecutive_declining_periods: int | None = None
    source: str = "config/risk_rules.yaml"
    rule_enabled: dict[str, bool] = field(default_factory=dict)
    rule_sectors: dict[str, tuple[str, ...]] = field(default_factory=dict)
    threshold_sources: dict[str, str] = field(default_factory=dict)
    rule_status: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Refuse a malformed set however it was built, not only via YAML."""
        if not isinstance(self.version, str) or not _VERSION_RE.match(self.version.strip()):
            raise ValueError(
                "threshold_version must look like MAJOR.MINOR.PATCH with an "
                f"optional label (e.g. 0.1.0-provisional), got {self.version!r}"
            )
        for field_name, (low, high, unit) in _THRESHOLD_RANGES.items():
            value = getattr(self, field_name)
            if value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, Decimal):
                raise ValueError(f"Threshold {field_name} must be a Decimal, got {value!r}")
            if not value.is_finite():
                raise ValueError(f"Threshold {field_name} must be finite, got {value!r}")
            if value < low or value > high:
                raise ValueError(
                    f"Threshold {field_name}={value} {unit} is outside the allowed "
                    f"range [{low}, {high}] {unit}; margin thresholds are ratios "
                    "(0.05), not percents (5)"
                )
        periods = self.consecutive_declining_periods
        if periods is not None and (
            isinstance(periods, bool) or not isinstance(periods, int) or not 1 <= periods <= 40
        ):
            raise ValueError(
                "Threshold consecutive_declining_periods must be a whole "
                f"number between 1 and 40, got {periods!r}"
            )
        for rule_id in self.rule_enabled:
            if rule_id not in RULE_IDS:
                raise ValueError(f"Unknown rule id in threshold set: {rule_id!r}")
        for rule_id, sectors in self.rule_sectors.items():
            if rule_id not in RULE_IDS:
                raise ValueError(f"Unknown rule id in threshold set: {rule_id!r}")
            if not sectors or not all(isinstance(s, str) and s.strip() for s in sectors):
                raise ValueError(f"Rule {rule_id} applicable_sectors must name sectors or '*'")

    def is_enabled(self, rule_id: str) -> bool:
        """True unless config explicitly disables the rule."""
        return self.rule_enabled.get(rule_id, True)

    def applies_to_sector(self, rule_id: str, sector: str) -> bool:
        """True when the rule applies to `sector` ('*' means every sector)."""
        sectors = self.rule_sectors.get(rule_id, ("*",))
        return "*" in sectors or sector in sectors


def _parse_decimal(value: Any, *, rule_id: str, key: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Decimal)):
        raise ValueError(f"Threshold {key} for {rule_id} must be a number, got {value!r}")
    try:
        parsed = Decimal(str(value).strip())
    except InvalidOperation as exc:
        raise ValueError(
            f"Threshold {key} for {rule_id} is not a number: {value!r}. "
            "Write a plain number, or null to leave the leg not_configured."
        ) from exc
    if not parsed.is_finite():
        raise ValueError(f"Threshold {key} for {rule_id} must be a finite number, got {value!r}")
    return parsed


def _parse_period_count(value: Any, *, rule_id: str, key: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"Threshold {key} for {rule_id} must be a whole number, got {value!r}")
    if not 1 <= value <= 40:
        raise ValueError(
            f"Threshold {key} for {rule_id} must be at least 1 and at most 40, got {value}"
        )
    return value


def _threshold_value_and_source(
    raw_value: Any, *, rule_id: str, key: str
) -> tuple[Any, str | None]:
    """Accept a scalar or a {value, unit, source} mapping; validate metadata."""
    if isinstance(raw_value, dict):
        unknown = set(raw_value) - _KNOWN_THRESHOLD_KEYS
        if unknown:
            raise ValueError(f"Unknown key(s) for threshold {key} of {rule_id}: {sorted(unknown)}")
        if "value" not in raw_value:
            raise ValueError(f"Threshold {key} for {rule_id} mapping must carry a value")
        unit = raw_value.get("unit")
        expected_unit = (
            "periods" if key == "consecutive_declining_periods" else _THRESHOLD_RANGES[key][2]
        )
        if unit is not None and str(unit).strip() != expected_unit:
            raise ValueError(
                f"Threshold {key} for {rule_id} unit must be {expected_unit!r}, got {unit!r}"
            )
        source = raw_value.get("source")
        if source is not None and (not isinstance(source, str) or not source.strip()):
            raise ValueError(f"Threshold {key} for {rule_id} source must be non-empty text")
        return raw_value["value"], (source.strip() if isinstance(source, str) else None)
    return raw_value, None


def parse_thresholds(raw: dict[str, Any]) -> ThresholdSet:
    """Turn a parsed risk_rules.yaml mapping into a ThresholdSet (pure).

    Raises ValueError naming the offending rule/key/value on unknown
    keys, malformed version, unknown/duplicate rule, bad types, wrong
    units or out-of-range values. A missing/null threshold key is the
    not_configured state (D103): that leg never fires. No threshold
    number is ever invented here.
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
            f"MAJOR.MINOR.PATCH with an optional label, got {version!r}. "
            "Bump it on every threshold change."
        )
    version = version.strip()
    source = raw.get("threshold_source", "config/risk_rules.yaml")
    if not isinstance(source, str) or not source.strip():
        raise ValueError("risk_rules.yaml threshold_source must be non-empty text")
    entries = raw.get("rules")
    if not isinstance(entries, list):
        raise ValueError("risk_rules.yaml must carry a 'rules' list")
    seen: set[str] = set()
    values: dict[str, Decimal | int | None] = {}
    rule_enabled: dict[str, bool] = {}
    rule_sectors: dict[str, tuple[str, ...]] = {}
    threshold_sources: dict[str, str] = {}
    rule_status: dict[str, str] = {}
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
        if isinstance(entry.get("status"), str):
            rule_status[rule_id] = entry["status"].strip()
        enabled = entry.get("enabled", True)
        if not isinstance(enabled, bool):
            raise ValueError(f"Rule {rule_id} enabled must be true or false, got {enabled!r}")
        rule_enabled[rule_id] = enabled
        sectors = entry.get("applicable_sectors", ["*"])
        if (
            not isinstance(sectors, list)
            or not sectors
            or not all(isinstance(s, str) and s.strip() for s in sectors)
        ):
            raise ValueError(
                f"Rule {rule_id} applicable_sectors must be a non-empty list of sector names"
            )
        rule_sectors[rule_id] = tuple(s.strip() for s in sectors)
        thresholds = entry.get("thresholds")
        if not isinstance(thresholds, dict):
            raise ValueError(f"Rule {rule_id} in risk_rules.yaml must carry a thresholds mapping")
        unknown_keys = set(thresholds) - set(_THRESHOLD_KEYS[rule_id])
        if unknown_keys:
            raise ValueError(f"Unknown threshold key(s) for {rule_id}: {sorted(unknown_keys)}")
        for key, field_name in _THRESHOLD_KEYS[rule_id].items():
            raw_value, threshold_source = _threshold_value_and_source(
                thresholds.get(key), rule_id=rule_id, key=key
            )
            if threshold_source is not None:
                threshold_sources[field_name] = threshold_source
            if raw_value is None:
                values[field_name] = None
            elif field_name == "consecutive_declining_periods":
                values[field_name] = _parse_period_count(raw_value, rule_id=rule_id, key=key)
            else:
                values[field_name] = _parse_decimal(raw_value, rule_id=rule_id, key=key)
    missing = set(RULE_IDS) - seen
    if missing:
        raise ValueError(f"risk_rules.yaml is missing rule(s): {sorted(missing)}")

    def _decimal_field(field_name: str) -> Decimal | None:
        value = values.get(field_name)
        if value is None or isinstance(value, Decimal):
            return value
        raise ValueError(f"Internal threshold parse error for {field_name}: {value!r}")

    def _count_field(field_name: str) -> int | None:
        value = values.get(field_name)
        if value is None or isinstance(value, int):
            return value
        raise ValueError(f"Internal threshold parse error for {field_name}: {value!r}")

    return ThresholdSet(
        version=version,
        min_current_ratio=_decimal_field("min_current_ratio"),
        min_quick_ratio=_decimal_field("min_quick_ratio"),
        min_net_margin=_decimal_field("min_net_margin"),
        max_debt_to_equity=_decimal_field("max_debt_to_equity"),
        min_interest_coverage=_decimal_field("min_interest_coverage"),
        min_fcf_margin=_decimal_field("min_fcf_margin"),
        consecutive_declining_periods=_count_field("consecutive_declining_periods"),
        source=source.strip(),
        rule_enabled=rule_enabled,
        rule_sectors=rule_sectors,
        threshold_sources=threshold_sources,
        rule_status=rule_status,
    )


def load_thresholds(config_dir: Path | None = None) -> ThresholdSet:
    """Load the threshold set from config/risk_rules.yaml at run time (FR-6)."""
    return parse_thresholds(load_domain_config("risk_rules.yaml", config_dir=config_dir))
