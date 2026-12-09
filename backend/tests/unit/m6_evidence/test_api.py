"""Unit tests for the M6 API facade error mapping (FR-9, FR-22, M6-08, M6-09)."""

from unittest.mock import MagicMock, patch

import pytest

from app.modules.m2_validation.api import ValidationDomainError
from app.modules.m3_analysis.api import AnalysisDomainError
from app.modules.m4_risk.api import RiskDomainError
from app.modules.m5_peers.api import PeerDomainError
from app.modules.m6_evidence import api as m6_api
from app.modules.m6_evidence.domain.errors import ReportDomainError

pytestmark = pytest.mark.unit


def test_non_not_found_errors_keep_their_code_and_status() -> None:
    """A load failure in a section read-back is never misreported as 404."""
    db = MagicMock()
    not_found = {
        "list_latest_metrics": AnalysisDomainError("not_found", 404),
        "list_latest_findings": RiskDomainError("not_found", 404),
        "list_latest_comparison": PeerDomainError("not_found", 404),
        "get_latest_report": ValidationDomainError("not_found", 404),
    }
    cases = [
        ("list_latest_metrics", AnalysisDomainError("internal_error", 500)),
        ("list_latest_findings", RiskDomainError("internal_error", 500)),
        ("list_latest_comparison", PeerDomainError("internal_error", 500)),
        ("get_latest_report", ValidationDomainError("internal_error", 500)),
    ]
    for target, error in cases:
        patches = [
            patch.object(m6_api, "get_company", return_value=MagicMock()),
            patch.object(m6_api, "list_valid_statements", return_value=["stmt"]),
        ]
        for name, fallback in not_found.items():
            patches.append(
                patch.object(m6_api, name, side_effect=error if name == target else fallback)
            )
        with (
            patches[0],
            patches[1],
            patches[2],
            patches[3],
            patches[4],
            patches[5],
        ):
            with pytest.raises(ReportDomainError) as exc_info:
                m6_api.build_report(db, "comp-test")
            assert exc_info.value.code == "internal_error"
            assert exc_info.value.status_code == 500


def test_not_found_sections_become_not_available() -> None:
    """A missing upstream run maps to a not-available section, not an error."""
    db = MagicMock()
    with (
        patch.object(m6_api, "get_company", return_value=MagicMock()),
        patch.object(m6_api, "list_valid_statements", return_value=["stmt"]),
        patch.object(
            m6_api, "list_latest_metrics", side_effect=AnalysisDomainError("not_found", 404)
        ),
        patch.object(m6_api, "list_latest_findings", side_effect=RiskDomainError("not_found", 404)),
        patch.object(
            m6_api, "list_latest_comparison", side_effect=PeerDomainError("not_found", 404)
        ),
        patch.object(
            m6_api, "get_latest_report", side_effect=ValidationDomainError("not_found", 404)
        ),
    ):
        report = m6_api.build_report(db, "comp-test")
    assert report.metrics.status == "not_available"
    assert report.findings.status == "not_available"
    assert report.peers.status == "not_available"
    assert report.data_quality.status == "not_available"
