"""API and contract invariants: versioned /api/v1 routes, finalized contracts, no ranking."""

import ast
from pathlib import Path

import pytest

from app.contracts.peers import PeerComparison, PeerMetricComparison, PeerValue
from app.main import app

pytestmark = pytest.mark.invariant

UNVERSIONED_SYSTEM_PATHS = {"/health"}
CONTRACTS_DIR = Path(__file__).resolve().parents[2] / "app" / "contracts"


def test_all_non_system_routes_are_versioned_under_api_v1() -> None:
    """Every module/service route exposed in OpenAPI lives under /api/v1/ (FR-22.3)."""
    paths = set(app.openapi()["paths"].keys())
    assert "/health" in paths
    assert "/api/v1/health" in paths
    unversioned = [
        path
        for path in sorted(paths)
        if path not in UNVERSIONED_SYSTEM_PATHS and not path.startswith("/api/v1/")
    ]
    assert not unversioned, f"Routes missing /api/v1/ prefix: {unversioned}"


def test_peer_contracts_never_expose_ranking_or_best_company() -> None:
    """Peer comparison contracts only support median/range, never ranking (FR-8)."""
    forbidden_fields = {"rank", "ranking", "best_company", "score_rank", "winner"}
    for model in (PeerValue, PeerMetricComparison, PeerComparison):
        overlap = forbidden_fields.intersection(model.model_fields.keys())
        assert not overlap, f"{model.__name__} exposes forbidden ranking fields: {overlap}"


def test_finalized_contracts_have_no_draft_marker_or_any_type() -> None:
    """All Step 1 + M11 contracts are finalized (no DRAFT) and avoid Any."""
    for py_file in sorted(CONTRACTS_DIR.glob("*.py")):
        text = py_file.read_text(encoding="utf-8")
        assert "DRAFT" not in text, f"Unexpected DRAFT marker in {py_file.name}"
        tree = ast.parse(text, filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id == "Any":
                raise AssertionError(f"Forbidden 'Any' type in {py_file.name}:{node.lineno}")
