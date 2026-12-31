"""Unit tests for the M6 API facade error mapping (FR-9, FR-22, M6-08, M6-09)."""

from datetime import UTC, date, datetime
from unittest.mock import MagicMock, patch

import pytest

from app.contracts.canonical import Company, FinancialStatement
from app.modules.m2_validation.api import ValidationDomainError
from app.modules.m3_analysis.api import AnalysisDomainError
from app.modules.m4_risk.api import RiskDomainError
from app.modules.m5_peers.api import PeerDomainError
from app.modules.m6_evidence import api as m6_api
from app.modules.m6_evidence.domain.errors import ReportDomainError

pytestmark = pytest.mark.unit

STATEMENT = FinancialStatement(
    statement_id="stmt-test",
    company_id="comp-test",
    filing_type="10-K",
    period_end=date(2024, 9, 30),
    period_type="annual",
    currency="USD",
    provider="SEC_EDGAR",
    filing_reference="accn-test",
    filed_at=datetime(2024, 10, 15, tzinfo=UTC),
    items={},
)

COMPANY = Company(
    company_id="comp-test",
    name="Test Corp",
    sector="Technology",
    market_code="US",
    fiscal_year_end_month=9,
    external_ids={"ticker": "TEST"},
)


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
            patch.object(m6_api, "get_company", return_value=COMPANY),
            patch.object(m6_api, "list_valid_statements", return_value=[STATEMENT]),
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
        patch.object(m6_api, "get_company", return_value=COMPANY),
        patch.object(m6_api, "list_valid_statements", return_value=[STATEMENT]),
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


def test_load_latest_sections_shares_the_one_company_check() -> None:
    """m-P07: build_report checks the company once and passes it to every section read."""
    db = MagicMock()
    with (
        patch.object(m6_api, "get_company", return_value=COMPANY) as lookup,
        patch.object(m6_api, "list_valid_statements", return_value=[STATEMENT]),
        patch.object(
            m6_api, "list_latest_metrics", side_effect=AnalysisDomainError("not_found", 404)
        ) as metrics,
        patch.object(
            m6_api, "list_latest_findings", side_effect=RiskDomainError("not_found", 404)
        ) as findings,
        patch.object(
            m6_api, "list_latest_comparison", side_effect=PeerDomainError("not_found", 404)
        ) as comparison,
        patch.object(
            m6_api,
            "get_latest_report",
            side_effect=ValidationDomainError("not_found", 404),
        ),
    ):
        report = m6_api.build_report(db, "comp-test")
    lookup.assert_called_once_with(db, "comp-test")
    metrics.assert_called_once_with(db, "comp-test", company=COMPANY)
    findings.assert_called_once_with(db, "comp-test", company=COMPANY)
    comparison.assert_called_once_with(db, "comp-test", company=COMPANY)
    assert report.metrics.status == "not_available"


def test_load_latest_sections_with_mismatched_company_is_not_found() -> None:
    """m-P07: a company passed for a different id fails closed with 404."""
    db = MagicMock()
    with pytest.raises(ReportDomainError) as exc_info:
        m6_api._load_latest_sections(db, "comp-other", company=COMPANY)
    assert exc_info.value.code == "not_found"
    assert exc_info.value.status_code == 404
