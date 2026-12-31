"""Surface inventory stays honest: every P03 row, status and path exists."""

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.invariant

REPO_ROOT = Path(__file__).resolve().parents[3]
INVENTORY = REPO_ROOT / "docs/evidence/surface-inventory.md"


def test_every_surface_row_present_with_known_status_and_real_paths() -> None:
    text = INVENTORY.read_text(encoding="utf-8")
    rows = re.findall(r"^\| (P03-\d{3}) \| ([^|]+) \| (\w+) \|", text, re.MULTILINE)
    assert [row[0] for row in rows] == [f"P03-{i:03d}" for i in range(1, 26)]
    assert {row[2] for row in rows} <= {
        "wired",
        "not_available",
        "interface_only",
        "missing",
    }
    for path in re.findall(r"`((?:frontend|mobile|backend|config|docs)/[^`]+)`", text):
        assert (REPO_ROOT / path).exists(), f"inventory cites missing path: {path}"
