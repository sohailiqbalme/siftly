# m5_peers — peer comparison policy from config/peers.yaml (FR-7/FR-8).
"""MIN_PEERS and the comparison version live in config, never in code
(AUD-029). The minimum is provisional (D22, TODO(supervisor)) and is
counted over ELIGIBLE peers after exclusions; it is never silently
reduced when a peer lacks data (AUD-022). Invalid config fails closed.
"""

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from app.core.config import load_domain_config

_VERSION_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")
_KNOWN_KEYS = frozenset(
    {
        "version",
        "min_peers",
        "min_peers_status",
        "require_known_sector",
        "separate_financial_sector",
        "max_auto_peers",
        "size_revenue_factor",
        "segment_overlap_min",
    }
)


@dataclass(frozen=True)
class PeerPolicy:
    """Parsed config/peers.yaml."""

    version: str
    min_peers: int
    require_known_sector: bool = True
    min_peers_status: str = "provisional_tbd"
    separate_financial_sector: bool = True
    max_auto_peers: int = 8
    size_revenue_factor: int = 10
    segment_overlap_min: Decimal = Decimal("0.5")


def parse_peer_policy(raw: dict[str, Any]) -> PeerPolicy:
    """Validate a parsed peers.yaml mapping; raise ValueError naming the key."""
    unknown = set(raw) - _KNOWN_KEYS
    if unknown:
        raise ValueError(f"Unknown key(s) in peers.yaml: {sorted(map(str, unknown))}")
    version = raw.get("version")
    if not isinstance(version, str) or not _VERSION_RE.match(version.strip()):
        raise ValueError(f"peers.yaml version must look like MAJOR.MINOR.PATCH, got {version!r}")
    min_peers = raw.get("min_peers")
    if isinstance(min_peers, bool) or not isinstance(min_peers, int) or not 1 <= min_peers <= 50:
        raise ValueError(f"peers.yaml min_peers must be a whole number 1-50, got {min_peers!r}")
    require_known = raw.get("require_known_sector", True)
    if not isinstance(require_known, bool):
        raise ValueError(
            f"peers.yaml require_known_sector must be true/false, got {require_known!r}"
        )
    separate_financial = raw.get("separate_financial_sector", True)
    if not isinstance(separate_financial, bool):
        raise ValueError(
            f"peers.yaml separate_financial_sector must be true/false, got {separate_financial!r}"
        )
    max_auto = raw.get("max_auto_peers", 8)
    if isinstance(max_auto, bool) or not isinstance(max_auto, int) or not 1 <= max_auto <= 50:
        raise ValueError(f"peers.yaml max_auto_peers must be a whole number 1-50, got {max_auto!r}")
    size_factor = raw.get("size_revenue_factor", 10)
    if (
        isinstance(size_factor, bool)
        or not isinstance(size_factor, int)
        or not 2 <= size_factor <= 1000
    ):
        raise ValueError(
            f"peers.yaml size_revenue_factor must be a whole number 2-1000, got {size_factor!r}"
        )
    segment_overlap_raw = raw.get("segment_overlap_min", "0.5")
    try:
        segment_overlap = Decimal(str(segment_overlap_raw))
    except InvalidOperation:
        segment_overlap = Decimal("-1")
    if not Decimal(0) < segment_overlap <= Decimal(1):
        raise ValueError(
            "peers.yaml segment_overlap_min must be a fraction in (0, 1], "
            f"got {segment_overlap_raw!r}"
        )
    status = raw.get("min_peers_status", "provisional_tbd")
    if not isinstance(status, str) or not status.strip():
        raise ValueError("peers.yaml min_peers_status must be non-empty text")
    return PeerPolicy(
        version=version.strip(),
        min_peers=min_peers,
        require_known_sector=require_known,
        min_peers_status=status.strip(),
        separate_financial_sector=separate_financial,
        max_auto_peers=max_auto,
        size_revenue_factor=size_factor,
        segment_overlap_min=segment_overlap,
    )


def load_peer_policy(config_dir: Path | None = None) -> PeerPolicy:
    """Load the peer policy from config/peers.yaml at run time."""
    return parse_peer_policy(load_domain_config("peers.yaml", config_dir=config_dir))
