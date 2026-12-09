"""Unit tests for the M4 API facade: shared-company reads skip the repeat lookup (m-P07)."""

from unittest.mock import MagicMock, patch

import pytest

from app.contracts.canonical import Company
from app.modules.m2_validation.api import ValidationDomainError
from app.modules.m4_risk import api as m4_api
from app.modules.m4_risk.domain.errors import RiskDomainError

pytestmark = pytest.mark.unit

COMPANY = Company(
    company_id="comp-test",
    name="Test Corp",
    sector="Technology",
    market_code="US",
    fiscal_year_end_month=9,
    external_ids={"ticker": "TEST"},
)


def test_list_latest_findings_with_verified_company_skips_lookup() -> None:
    """m-P07: a caller-verified company is used without a repeat existence check."""
    db = MagicMock()
    with (
        patch.object(m4_api, "get_company", side_effect=AssertionError("lookup must be skipped")),
        patch(
            "app.modules.m4_risk.api.repository.list_latest_findings",
            return_value=[MagicMock()],
        ) as latest,
    ):
        findings = m4_api.list_latest_findings(db, "comp-test", company=COMPANY)
    assert len(findings) == 1
    latest.assert_called_once_with(db, "comp-test")


def test_list_latest_findings_with_mismatched_company_is_not_found() -> None:
    """m-P07: a company passed for a different id fails closed with 404."""
    db = MagicMock()
    with pytest.raises(RiskDomainError) as exc_info:
        m4_api.list_latest_findings(db, "comp-other", company=COMPANY)
    assert exc_info.value.code == "not_found"
    assert exc_info.value.status_code == 404


def test_list_latest_findings_without_company_still_checks_existence() -> None:
    """m-P07: without a passed company, an unknown company still raises 404."""
    db = MagicMock()
    with patch.object(m4_api, "get_company", side_effect=ValidationDomainError("not_found", 404)):
        with pytest.raises(RiskDomainError) as exc_info:
            m4_api.list_latest_findings(db, "no-such-company")
    assert exc_info.value.code == "not_found"
    assert exc_info.value.status_code == 404
