# m5_peers — unit tests for the comparison Evidence builder (FR-8, FR-9).

from decimal import Decimal

import pytest

from app.modules.m5_peers.domain.comparison import compare_all_metrics, compare_one_metric
from app.modules.m5_peers.domain.outcome import build_metric_comparison
from tests.unit.m5_peers.example_inputs import make_inputs

pytestmark = pytest.mark.unit


def test_evidence_names_source_formula_and_result() -> None:
    """A comparable metric carries its Evidence: source, formula, median result."""
    inputs = make_inputs(Decimal("0.30"), [Decimal("0.10"), Decimal("0.12"), Decimal("0.20")])
    comparison = build_metric_comparison(inputs, compare_one_metric(inputs))
    assert comparison.metric_id == "MET-005"
    assert comparison.target_company_id == "comp-target"
    assert comparison.evidence.source == "SEC_EDGAR"
    assert comparison.evidence.filing_or_field == "accn-2024"
    assert comparison.evidence.formula == "median and range of peer values (FR-8)"
    assert comparison.evidence.result == "0.12"
    assert comparison.evidence.version == "1.1.0"  # config/peers.yaml
    assert comparison.evidence.output_label == "system_calculated"
    assert comparison.contract_version == "1.0.0"


def test_evidence_inputs_record_target_value_difference_and_peer_values() -> None:
    """Evidence inputs name the target value, the difference and each peer value."""
    inputs = make_inputs(Decimal("0.30"), [Decimal("0.10"), Decimal("0.12"), Decimal("0.20")])
    comparison = build_metric_comparison(inputs, compare_one_metric(inputs))
    evidence_inputs = comparison.evidence.inputs
    assert evidence_inputs["target_value"] == "0.30"
    assert evidence_inputs["difference"] == "0.18"
    assert evidence_inputs["peer_count"] == "3"
    assert evidence_inputs["threshold:min_peers"] == "3"
    assert evidence_inputs["target_period_end"] == "2024-09-30"
    assert evidence_inputs["target_fiscal_year_end_month"] == "9"
    assert evidence_inputs["peer.comp-peer-1.value"] == "0.10"
    assert evidence_inputs["peer.comp-peer-2.value"] == "0.12"
    assert evidence_inputs["peer.comp-peer-3.value"] == "0.20"


def test_evidence_result_is_the_status_when_there_is_no_median() -> None:
    """An insufficient-peers metric records its status as the Evidence result."""
    inputs = make_inputs(Decimal("0.12"), [Decimal("0.10")])
    comparison = build_metric_comparison(inputs, compare_one_metric(inputs))
    assert comparison.status == "insufficient_peers"
    assert comparison.evidence.result == "insufficient_peers"
    assert comparison.evidence.inputs["target_value"] == "0.12"
    assert comparison.evidence.inputs["difference"] == "not available"


def test_evidence_falls_back_when_the_target_was_not_calculated() -> None:
    """A target with no result still gets a named Evidence source (M3 metrics)."""
    inputs = make_inputs(
        None,
        [Decimal("0.10"), Decimal("0.12"), Decimal("0.20")],
        target_status="insufficient_data",
        target_reason="missing input 'revenue' for MET-005",
    )
    # The target result exists but is unavailable, so its Evidence is used.
    comparison = build_metric_comparison(inputs, compare_one_metric(inputs))
    assert comparison.status == "not_comparable"
    assert comparison.evidence.source == "SEC_EDGAR"


def test_evidence_falls_back_when_there_is_no_target_result_at_all() -> None:
    """No target result at all: Evidence names the M3 metrics source."""
    from app.modules.m5_peers.domain.inputs import PeerMetricInputs
    from tests.unit.m5_peers.example_inputs import make_company, make_peer

    inputs = PeerMetricInputs(
        metric_id="MET-005",
        name="Test MET-005",
        target_company=make_company("comp-target"),
        target_result=None,
        target_price_date=None,
        peers=(
            make_peer("comp-peer-1", Decimal("0.10")),
            make_peer("comp-peer-2", Decimal("0.12")),
            make_peer("comp-peer-3", Decimal("0.20")),
        ),
    )
    comparison = build_metric_comparison(inputs, compare_one_metric(inputs))
    assert comparison.status == "not_comparable"
    assert comparison.evidence.source == "M3 metrics"
    assert comparison.evidence.filing_or_field == "metrics for comp-target"
    assert comparison.evidence.inputs["target_value"] == "not available"
    assert comparison.evidence.inputs["target_period_end"] == "none"


def test_outcome_status_and_position_are_the_contract_literals() -> None:
    """Status and target position flow through as the contract's Literal values."""
    inputs = make_inputs(Decimal("0.12"), [Decimal("0.10")])
    comparison = build_metric_comparison(inputs, compare_one_metric(inputs))
    assert comparison.status == "insufficient_peers"
    assert comparison.target_position == "not_comparable"


def test_insufficient_peers_evidence_records_the_minimum_it_names() -> None:
    """The reason names both counts, so both are Evidence inputs: an
    assistant answer quoting the reason must verify under the M7 text
    guard, not downgrade as an unverified number."""
    inputs = make_inputs(Decimal("0.12"), [Decimal("0.10"), Decimal("0.20")])
    comparison = build_metric_comparison(inputs, compare_one_metric(inputs))
    assert comparison.status == "insufficient_peers"
    assert "Only 2 eligible peer(s) of 2 supplied; at least 3" in comparison.reason
    assert comparison.evidence.inputs["peer_count"] == "2"
    assert comparison.evidence.inputs["threshold:min_peers"] == "3"


def test_evidence_records_the_minimum_actually_used_not_a_hard_coded_one() -> None:
    """A non-default minimum flows into the reason and the Evidence alike."""
    inputs = make_inputs(Decimal("0.12"), [Decimal("0.10"), Decimal("0.12"), Decimal("0.20")])
    (comparison,) = compare_all_metrics((inputs,), min_peers=5)
    assert comparison.status == "insufficient_peers"
    assert "at least 5" in comparison.reason
    assert comparison.evidence.inputs["peer_count"] == "3"
    assert comparison.evidence.inputs["threshold:min_peers"] == "5"


def test_unavailable_target_and_peer_reasons_are_evidence_inputs() -> None:
    """Status/reason text quoted in a not-comparable reason is recorded
    as comparison inputs, so any figure inside it stays evidence-bound."""
    inputs = make_inputs(
        None,
        [Decimal("0.10"), None, Decimal("0.20")],
        target_status="insufficient_data",
        target_reason="missing input 'revenue' for MET-005",
        peer_statuses=["computed", "insufficient_data", "computed"],
    )
    comparison = build_metric_comparison(inputs, compare_one_metric(inputs))
    assert comparison.status == "not_comparable"
    assert comparison.evidence.inputs["target_status"] == "insufficient_data"
    assert comparison.evidence.inputs["target_reason"] == "missing input 'revenue' for MET-005"
    assert "insufficient_data" in comparison.evidence.inputs["peer.comp-peer-2.reason"]
