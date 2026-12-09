"""Unit tests for the M3 API facade: shared-company reads skip the repeat lookup (m-P07)."""

from unittest.mock import MagicMock, patch

import pytest

from app.contracts.canonical import Company
from app.modules.m2_validation.api import ValidationDomainError
from app.modules.m3_analysis import api as m3_api
from app.modules.m3_analysis.domain.errors import AnalysisDomainError

pytestmark = pytest.mark.unit

COMPANY = Company(
    company_id="comp-test",
    name="Test Corp",
    sector="Technology",
    market_code="US",
    fiscal_year_end_month=9,
    external_ids={"ticker": "TEST"},
)


def test_list_latest_metrics_with_verified_company_skips_lookup() -> None:
    """m-P07: a caller-verified company is used without a repeat existence check."""
    db = MagicMock()
    with (
        patch.object(m3_api, "get_company", side_effect=AssertionError("lookup must be skipped")),
        patch(
            "app.modules.m3_analysis.api.repository.list_latest_metric_results",
            return_value=[MagicMock()],
        ) as latest,
    ):
        results = m3_api.list_latest_metrics(db, "comp-test", company=COMPANY)
    assert len(results) == 1
    latest.assert_called_once_with(db, "comp-test")


def test_list_latest_metrics_with_mismatched_company_is_not_found() -> None:
    """m-P07: a company passed for a different id fails closed with 404."""
    db = MagicMock()
    with pytest.raises(AnalysisDomainError) as exc_info:
        m3_api.list_latest_metrics(db, "comp-other", company=COMPANY)
    assert exc_info.value.code == "not_found"
    assert exc_info.value.status_code == 404


def test_list_latest_metrics_without_company_still_checks_existence() -> None:
    """m-P07: without a passed company, an unknown company still raises 404."""
    db = MagicMock()
    with patch.object(m3_api, "get_company", side_effect=ValidationDomainError("not_found", 404)):
        with pytest.raises(AnalysisDomainError) as exc_info:
            m3_api.list_latest_metrics(db, "no-such-company")
    assert exc_info.value.code == "not_found"
    assert exc_info.value.status_code == 404
