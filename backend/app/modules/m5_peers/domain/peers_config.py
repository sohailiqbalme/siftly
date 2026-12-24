# m5_peers — peer comparison policy from config/peers.yaml (FR-7/FR-8).
"""MIN_PEERS and the comparison version live in config, never in code
(AUD-029). The minimum is provisional (D22, TODO(supervisor)) and is
counted over ELIGIBLE peers after exclusions; it is never silently
reduced when a peer lacks data (AUD-022). Invalid config fails closed.
"""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.core.config import load_domain_config

_VERSION_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")
_KNOWN_KEYS = frozenset({"version", "min_peers", "min_peers_status", "require_known_sector"})


@dataclass(frozen=True)
class PeerPolicy:
    """Parsed config/peers.yaml."""

    version: str
    min_peers: int
    require_known_sector: bool = True
    min_peers_status: str = "provisional_tbd"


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
    status = raw.get("min_peers_status", "provisional_tbd")
    if not isinstance(status, str) or not status.strip():
        raise ValueError("peers.yaml min_peers_status must be non-empty text")
    return PeerPolicy(
        version=version.strip(),
        min_peers=min_peers,
        require_known_sector=require_known,
        min_peers_status=status.strip(),
    )


def load_peer_policy(config_dir: Path | None = None) -> PeerPolicy:
    """Load the peer policy from config/peers.yaml at run time."""
    return parse_peer_policy(load_domain_config("peers.yaml", config_dir=config_dir))
