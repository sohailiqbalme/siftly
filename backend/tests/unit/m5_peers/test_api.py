"""Review Round 2 (D1) — m-T17: M5 api insufficient_data raises and the
ticker fallback. Facade tests with patched loaders; no DB, no network.
"""

from datetime import UTC, date, datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from app.contracts.canonical import Company
from app.contracts.peers import PeerComparison
from app.modules.m2_validation.domain.errors import ValidationDomainError
from app.modules.m5_peers import api as m5_api
from app.modules.m5_peers.domain.errors import PeerDomainError
from tests.unit.m5_peers.example_inputs import make_metric

pytestmark = pytest.mark.unit

TARGET = Company(
    company_id="comp-test",
    name="Test Corp",
    sector="Technology",
    market_code="US",
    fiscal_year_end_month=9,
    external_ids={"ticker": "TEST"},
)
PERIOD_END = date(2024, 9, 30)


def test_compare_peers_with_no_validated_statements_is_insufficient_data() -> None:
    """m-T17: a target company with no validated statements cannot be compared."""
    db = MagicMock()
    with (
        patch.object(m5_api, "get_company", return_value=TARGET),
        patch.object(m5_api, "list_valid_statements", return_value=[]),
        patch.object(m5_api, "list_valid_price_bars", return_value=[]),
        patch.object(m5_api, "calculate_metrics", return_value=[]),
    ):
        with pytest.raises(PeerDomainError) as exc_info:
            m5_api.compare_peers(db, "comp-test", ["comp-peer-1"])
    assert exc_info.value.code == "insufficient_data"
    assert exc_info.value.status_code == 422


def test_compare_peers_with_statements_but_no_metrics_is_insufficient_data() -> None:
    """m-T17: statements with no calculated metrics cannot be compared."""
    db = MagicMock()
    with (
        patch.object(m5_api, "get_company", return_value=TARGET),
        patch.object(m5_api, "list_valid_statements", return_value=[MagicMock()]),
        patch.object(m5_api, "list_valid_price_bars", return_value=[]),
        patch.object(m5_api, "calculate_metrics", return_value=[]),
    ):
        with pytest.raises(PeerDomainError) as exc_info:
            m5_api.compare_peers(db, "comp-test", ["comp-peer-1"])
    assert exc_info.value.code == "insufficient_data"
    assert exc_info.value.status_code == 422


def test_suggest_peers_for_unknown_company_is_not_found() -> None:
    """m-T17: suggesting peers for an unknown company raises not_found 404."""
    db = MagicMock()
    with patch.object(m5_api, "get_company", side_effect=ValidationDomainError("not_found", 404)):
        with pytest.raises(PeerDomainError) as exc_info:
            m5_api.suggest_peers(db, "no-such-company")
    assert exc_info.value.code == "not_found"
    assert exc_info.value.status_code == 404


def test_ticker_for_prefers_the_stored_instrument_ticker() -> None:
    """m-T17: a stored instrument ticker wins over the company's external ids."""
    db = MagicMock()
    with patch("app.modules.m5_peers.api.repository.get_ticker", return_value="STORED"):
        assert m5_api._ticker_for(db, TARGET) == "STORED"


def test_ticker_for_falls_back_to_external_ids_then_company_id() -> None:
    """m-T17: with no stored ticker, the external-ids ticker is used; else the id."""
    db = MagicMock()
    with patch("app.modules.m5_peers.api.repository.get_ticker", return_value=None):
        assert m5_api._ticker_for(db, TARGET) == "TEST"
        no_ticker = TARGET.model_copy(update={"external_ids": {}})
        assert m5_api._ticker_for(db, no_ticker) == "comp-test"


def test_list_latest_comparison_with_verified_company_skips_lookup() -> None:
    """m-P07: a caller-verified company is used without a repeat existence check."""
    db = MagicMock()
    comparison = PeerComparison(
        comparison_id="cmp-1",
        target_company_id="comp-test",
        peer_company_ids=[],
        comparisons=[],
        created_at=datetime.now(UTC),
    )
    with (
        patch.object(m5_api, "_load_company", side_effect=AssertionError("lookup must be skipped")),
        patch(
            "app.modules.m5_peers.api.repository.list_latest_comparison",
            return_value=comparison,
        ) as latest,
    ):
        found = m5_api.list_latest_comparison(db, "comp-test", company=TARGET)
    assert found is comparison
    latest.assert_called_once_with(db, "comp-test")


def test_list_latest_comparison_with_mismatched_company_is_not_found() -> None:
    """m-P07: a company passed for a different id fails closed with 404."""
    db = MagicMock()
    with pytest.raises(PeerDomainError) as exc_info:
        m5_api.list_latest_comparison(db, "comp-other", company=TARGET)
    assert exc_info.value.code == "not_found"
    assert exc_info.value.status_code == 404


def test_matched_result_uses_the_index() -> None:
    """m-P11: exact-period, latest-fallback, and missing-metric matching via the index."""
    results = [
        make_metric("MET-005", Decimal("1"), period_end=date(2023, 9, 30)),
        make_metric("MET-005", Decimal("2"), period_end=date(2024, 9, 30)),
        make_metric("MET-006", Decimal("3"), period_end=date(2024, 9, 30)),
    ]
    index = m5_api._index_peer_results(results)
    exact = m5_api._matched_result(index, "MET-005", date(2024, 9, 30))
    assert exact is not None and exact.value == Decimal("2")
    fallback = m5_api._matched_result(index, "MET-005", date(2025, 9, 30))
    assert fallback is not None and fallback.value == Decimal("2")
    other = m5_api._matched_result(index, "MET-006", date(2023, 9, 30))
    assert other is not None and other.value == Decimal("3")
    # AUD-022: a missing metric excludes that peer, never aborts.
    assert m5_api._matched_result(index, "MET-999", date(2024, 9, 30)) is None
    # A later quarter never displaces the annual peer figure, and an
    # explicit quarterly anchor picks the quarter.
    annual = make_metric("MET-005", Decimal("2"), period_end=date(2024, 9, 30))
    annual = annual.model_copy(update={"period_type": "annual"})
    quarter = make_metric("MET-005", Decimal("7"), period_end=date(2024, 12, 31))
    quarter = quarter.model_copy(update={"period_type": "quarterly"})
    typed_index = m5_api._index_peer_results([quarter, annual])
    assert m5_api._matched_result(typed_index, "MET-005", date(2024, 9, 30), "annual") is annual
    assert (
        m5_api._matched_result(typed_index, "MET-005", date(2024, 12, 31), "quarterly") is quarter
    )


def test_matched_result_keeps_the_first_result_on_a_duplicate_period() -> None:
    """m-P11: a duplicate (metric, period) keeps the first result, as max() did."""
    first = make_metric("MET-005", Decimal("1"), period_end=date(2024, 9, 30))
    duplicate = make_metric("MET-005", Decimal("9"), period_end=date(2024, 9, 30))
    index = m5_api._index_peer_results([first, duplicate])
    assert m5_api._matched_result(index, "MET-005", date(2024, 9, 30)) is first
    assert m5_api._matched_result(index, "MET-005", date(2025, 9, 30)) is first
