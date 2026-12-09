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


def test_get_latest_metric_reads_one_metric_at_db_level() -> None:
    """m-P12: a single metric is read via the DB-level query, not the whole run."""
    db = MagicMock()
    expected = MagicMock()
    with (
        patch.object(m3_api, "get_company", return_value=COMPANY),
        patch(
            "app.modules.m3_analysis.api.repository.get_latest_metric_result",
            return_value=expected,
        ) as latest,
        patch(
            "app.modules.m3_analysis.api.repository.list_latest_metric_results",
            side_effect=AssertionError("whole-run load must not be used"),
        ),
    ):
        assert m3_api.get_latest_metric(db, "comp-test", "MET-001") is expected
    latest.assert_called_once_with(db, "comp-test", "MET-001")


def test_get_latest_metric_without_a_row_is_not_found() -> None:
    """m-P12: no stored row for the metric raises 404, never a guessed result."""
    db = MagicMock()
    with (
        patch.object(m3_api, "get_company", return_value=COMPANY),
        patch(
            "app.modules.m3_analysis.api.repository.get_latest_metric_result",
            return_value=None,
        ),
    ):
        with pytest.raises(AnalysisDomainError) as exc_info:
            m3_api.get_latest_metric(db, "comp-test", "MET-999")
    assert exc_info.value.code == "not_found"
    assert exc_info.value.status_code == 404


def test_get_latest_metric_for_an_unknown_company_is_not_found() -> None:
    """m-P12: an unknown company raises 404 before any metric read."""
    db = MagicMock()
    with (
        patch.object(m3_api, "get_company", side_effect=ValidationDomainError("not_found", 404)),
        patch(
            "app.modules.m3_analysis.api.repository.get_latest_metric_result",
            side_effect=AssertionError("metric read must not run for an unknown company"),
        ),
    ):
        with pytest.raises(AnalysisDomainError) as exc_info:
            m3_api.get_latest_metric(db, "no-such-company", "MET-001")
    assert exc_info.value.code == "not_found"
    assert exc_info.value.status_code == 404
