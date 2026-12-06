"""API and contract invariants: versioned /api/v1 routes and no peer ranking fields."""

import pytest

from app.contracts.peers import PeerComparison, PeerMetricComparison, PeerValue
from app.main import app

pytestmark = pytest.mark.invariant

UNVERSIONED_SYSTEM_PATHS = {"/health"}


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
