# m1_acquisition — classification label/code -> canonical sector (AUD-006).
"""Map a provider classification (SEC SIC today; a PSX sector label when
that adapter exists) to one canonical sector from
``config/sic_sectors.yaml``.

Fail-closed contract: an unmapped, missing or malformed classification
is the explicit ``Unknown`` sector, never the raw granular label. Sector
exclusions (MET-025 excludes Financials) and exact-match peer suggestion
can therefore trust the stored sector. Invalid config (unknown canonical
sector, overlapping ranges, malformed entries) raises ValueError at load
instead of silently misclassifying companies.
"""

from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from app.core.config import load_domain_config

UNKNOWN_SECTOR = "Unknown"


@dataclass(frozen=True)
class SectorClassification:
    """One classification outcome: canonical sector plus how it was reached."""

    sector: str
    # "code" | "code_range" | "description" | "unknown"
    source: str
    classification_system: str


@dataclass(frozen=True)
class _ClassificationSystem:
    code_mappings: dict[str, str]
    code_ranges: tuple[tuple[int, int, str], ...]
    description_mappings: dict[str, str]


@dataclass(frozen=True)
class _SectorConfig:
    canonical_sectors: frozenset[str]
    unknown_sector: str
    systems: dict[str, _ClassificationSystem]


def _require_mapping(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"sic_sectors.yaml {label} must be a YAML mapping")
    return value


def _sector(value: Any, canonical: frozenset[str], label: str) -> str:
    sector = str(value).strip()
    if sector not in canonical:
        raise ValueError(
            f"sic_sectors.yaml {label} maps to {sector!r}, which is not a "
            f"canonical sector {sorted(canonical)}"
        )
    return sector


def parse_sector_config(raw: dict[str, Any]) -> _SectorConfig:
    """Validate a parsed sic_sectors.yaml mapping (pure; raises on bad config)."""
    unknown_top = set(raw) - {"version", "canonical_sectors", "unknown_sector", "classifications"}
    if unknown_top:
        raise ValueError(f"Unknown top-level key(s) in sic_sectors.yaml: {sorted(unknown_top)}")
    canonical_raw = raw.get("canonical_sectors")
    if (
        not isinstance(canonical_raw, list)
        or not canonical_raw
        or not all(isinstance(item, str) and item.strip() for item in canonical_raw)
    ):
        raise ValueError("sic_sectors.yaml canonical_sectors must be a non-empty list of names")
    canonical = frozenset(item.strip() for item in canonical_raw)
    if len(canonical) != len(canonical_raw):
        raise ValueError("sic_sectors.yaml canonical_sectors contains duplicates")
    unknown_sector = str(raw.get("unknown_sector", UNKNOWN_SECTOR)).strip()
    if unknown_sector not in canonical:
        raise ValueError("sic_sectors.yaml unknown_sector must be a canonical sector")
    systems: dict[str, _ClassificationSystem] = {}
    for system_name, block in _require_mapping(
        raw.get("classifications", {}), "classifications"
    ).items():
        block = _require_mapping(block, f"classifications.{system_name}")
        unknown_keys = set(block) - {"code_mappings", "code_ranges", "description_mappings"}
        if unknown_keys:
            raise ValueError(
                f"Unknown key(s) for classification {system_name}: {sorted(unknown_keys)}"
            )
        code_mappings = {
            str(code).strip(): _sector(sector, canonical, f"{system_name} code {code}")
            for code, sector in _require_mapping(
                block.get("code_mappings", {}), f"{system_name}.code_mappings"
            ).items()
        }
        for code in code_mappings:
            if not code.isdigit():
                raise ValueError(f"sic_sectors.yaml {system_name} code {code!r} is not numeric")
        ranges: list[tuple[int, int, str]] = []
        raw_ranges = block.get("code_ranges", [])
        if not isinstance(raw_ranges, list):
            raise ValueError(f"sic_sectors.yaml {system_name}.code_ranges must be a list")
        for entry in raw_ranges:
            entry = _require_mapping(entry, f"{system_name}.code_ranges entry")
            low, high = entry.get("min"), entry.get("max")
            if (
                isinstance(low, bool)
                or isinstance(high, bool)
                or not isinstance(low, int)
                or not isinstance(high, int)
                or low > high
            ):
                raise ValueError(f"sic_sectors.yaml {system_name} range {entry!r} is malformed")
            ranges.append(
                (low, high, _sector(entry.get("sector"), canonical, f"{system_name} range"))
            )
        ordered = sorted(ranges)
        for (_, prev_high, _), (low, _, _) in zip(ordered, ordered[1:]):
            if low <= prev_high:
                raise ValueError(f"sic_sectors.yaml {system_name} code ranges overlap")
        description_mappings = {
            str(label).strip(): _sector(sector, canonical, f"{system_name} label {label!r}")
            for label, sector in _require_mapping(
                block.get("description_mappings", {}), f"{system_name}.description_mappings"
            ).items()
            if str(label).strip()
        }
        systems[str(system_name)] = _ClassificationSystem(
            code_mappings=code_mappings,
            code_ranges=tuple(ranges),
            description_mappings=description_mappings,
        )
    return _SectorConfig(
        canonical_sectors=canonical, unknown_sector=unknown_sector, systems=systems
    )


@lru_cache(maxsize=1)
def _sector_config() -> _SectorConfig:
    return parse_sector_config(load_domain_config("sic_sectors.yaml"))


def classify_sector(
    classification_system: str,
    *,
    code: str | None = None,
    description: str | None = None,
    config: _SectorConfig | None = None,
) -> SectorClassification:
    """Classify one company; unmapped input is explicit Unknown, never a guess.

    Exact code wins over a code range, which wins over the description
    label (codes survive description-wording changes). A classification
    system with no config block is Unknown, so a future market adapter
    cannot silently inherit SEC SIC meanings.
    """
    cfg = config if config is not None else _sector_config()
    system = cfg.systems.get(classification_system)
    if system is not None:
        clean_code = (code or "").strip()
        if clean_code.isdigit():
            exact = system.code_mappings.get(clean_code)
            if exact is not None:
                return SectorClassification(exact, "code", classification_system)
            numeric = int(clean_code)
            for low, high, sector in system.code_ranges:
                if low <= numeric <= high:
                    return SectorClassification(sector, "code_range", classification_system)
        label = (description or "").strip()
        mapped = system.description_mappings.get(label)
        if mapped is not None:
            return SectorClassification(mapped, "description", classification_system)
    return SectorClassification(cfg.unknown_sector, "unknown", classification_system)


def canonical_sectors() -> frozenset[str]:
    """The canonical sector vocabulary from config."""
    return _sector_config().canonical_sectors
