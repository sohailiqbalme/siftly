"""Review Round 2 (D1) — m-T18: error-translation branches.

Each module's api must translate an upstream domain error into its own
domain error with the same code and status, never misreported as 404.
Pure facade tests with a MagicMock session and patched loaders.
"""

from unittest.mock import MagicMock, patch

import pytest

from app.modules.m2_validation import api as m2_api
from app.modules.m2_validation.domain.errors import ValidationDomainError
from app.modules.m3_analysis import api as m3_api
from app.modules.m3_analysis.domain.errors import AnalysisDomainError
from app.modules.m4_risk import api as m4_api
from app.modules.m4_risk.domain.errors import RiskDomainError

pytestmark = pytest.mark.unit


def test_m2_get_company_unknown_is_not_found_404() -> None:
    """m-T18: M2 get_company for an unknown company raises not_found 404."""
    db = MagicMock()
    with patch("app.modules.m2_validation.api.repository.company_exists", return_value=None):
        with pytest.raises(ValidationDomainError) as exc_info:
            m2_api.get_company(db, "no-such-company")
    assert exc_info.value.code == "not_found"
    assert exc_info.value.status_code == 404


def test_m3_calculate_metrics_translates_upstream_validation_error() -> None:
    """m-T18: M3 keeps an upstream validation error's code/status (api.py:48-49)."""
    db = MagicMock()
    with patch.object(
        m3_api, "get_company", side_effect=ValidationDomainError("insufficient_data", 422)
    ):
        with pytest.raises(AnalysisDomainError) as exc_info:
            m3_api.calculate_metrics(db, "comp-test")
    assert exc_info.value.code == "insufficient_data"
    assert exc_info.value.status_code == 422


def test_m3_list_latest_metrics_translates_upstream_not_found() -> None:
    """m-T18: M3 list_latest_metrics keeps an upstream not_found as 404."""
    db = MagicMock()
    with patch.object(m3_api, "get_company", side_effect=ValidationDomainError("not_found", 404)):
        with pytest.raises(AnalysisDomainError) as exc_info:
            m3_api.list_latest_metrics(db, "no-such-company")
    assert exc_info.value.code == "not_found"
    assert exc_info.value.status_code == 404


def test_m4_evaluate_rules_translates_upstream_validation_error() -> None:
    """m-T18: M4 keeps an upstream validation error's code/status (api.py:40-41)."""
    db = MagicMock()
    with patch.object(
        m4_api, "get_company", side_effect=ValidationDomainError("validation_error", 422)
    ):
        with pytest.raises(RiskDomainError) as exc_info:
            m4_api.evaluate_rules(db, "comp-test")
    assert exc_info.value.code == "validation_error"
    assert exc_info.value.status_code == 422


def test_m4_list_latest_findings_translates_upstream_not_found() -> None:
    """m-T18: M4 list_latest_findings keeps an upstream not_found as 404 (api.py:58-59)."""
    db = MagicMock()
    with patch.object(m4_api, "get_company", side_effect=ValidationDomainError("not_found", 404)):
        with pytest.raises(RiskDomainError) as exc_info:
            m4_api.list_latest_findings(db, "no-such-company")
    assert exc_info.value.code == "not_found"
    assert exc_info.value.status_code == 404
