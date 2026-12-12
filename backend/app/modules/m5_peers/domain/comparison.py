# m5_peers — compare one metric across a target and its peers (FR-8).
"""Pure comparison: validated inputs in, a comparison outcome out, no I/O.
Median and range only — never ranking, never a best company. Check order
per metric: target unavailable → `not_comparable`; fewer peers than the
minimum → `insufficient_peers`; any peer unavailable → `not_comparable`."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from app.contracts.peers import PeerMetricComparison, PeerValue
from app.modules.m5_peers.domain.inputs import PeerMetricInput, PeerMetricInputs
from app.modules.m5_peers.domain.median import peer_median, peer_range
from app.modules.m5_peers.domain.outcome import build_metric_comparison

# TODO(supervisor): confirm 3 is the right minimum peer count (spec M5-03, D22).
# Three is the smallest peer set whose median is a middle value rather than
# the average of two values or a single value.
MIN_PEERS = 3


# The contract Literals (app.contracts.peers.PeerMetricComparison) spelled out
# here so the outcome is type-checked at construction, not cast at the edge.
ComparisonStatus = Literal["comparable", "insufficient_peers", "not_comparable"]
TargetPosition = Literal["above_median", "below_median", "at_median", "not_comparable"]


@dataclass(frozen=True)
class MetricComparisonOutcome:
    """The numbers and flags one metric comparison produced (FR-8)."""

    status: ComparisonStatus
    reason: str
    target_position: TargetPosition
    peer_median: Decimal | None
    peer_min: Decimal | None
    peer_max: Decimal | None
    peer_values: tuple[PeerValue, ...]
    fiscal_year_mismatch_flagged: bool
    target_value: Decimal | None
    difference: Decimal | None
    # The minimum-peer threshold this comparison was judged against, so
    # the Evidence builder can record it: the insufficient_peers reason
    # names it, and a shown number needs its evidence backing (FR-9).
    min_peers: int


def _peer_value(peer: PeerMetricInput) -> PeerValue:
    """Build one peer's value entry from its matched metric result."""
    result = peer.result
    if result.status == "computed":
        return PeerValue(
            company_id=peer.company.company_id,
            ticker=peer.ticker,
            period_end=result.period_end,
            price_date=peer.price_date,
            value=result.value,
            status="comparable",
        )
    return PeerValue(
        company_id=peer.company.company_id,
        ticker=peer.ticker,
        period_end=result.period_end,
        price_date=peer.price_date,
        value=None,
        status="not_comparable" if result.status == "not_applicable" else "insufficient_data",
        reason=f"{result.metric_id} is {result.status}: {result.reason}",
    )


def _target_unavailable_reason(inputs: PeerMetricInputs) -> str:
    """Explain why the target cannot be compared for this metric."""
    result = inputs.target_result
    if result is None:
        return f"{inputs.metric_id} was not calculated for the target company at the target period"
    return f"{inputs.metric_id} is {result.status}: {result.reason}"


def _fiscal_flag(inputs: PeerMetricInputs) -> bool:
    """Flag any fiscal year-end, period-end or market-data date difference."""
    target = inputs.target_company
    target_period = inputs.target_result.period_end if inputs.target_result else None
    for peer in inputs.peers:
        if peer.company.fiscal_year_end_month != target.fiscal_year_end_month:
            return True
        if target_period is not None and peer.result.period_end != target_period:
            return True
        if peer.price_date != inputs.target_price_date:
            return True
    return False


def compare_one_metric(
    inputs: PeerMetricInputs, *, min_peers: int = MIN_PEERS
) -> MetricComparisonOutcome:
    """Compare one metric across the target and its peers (FR-8)."""
    peer_values = tuple(_peer_value(peer) for peer in inputs.peers)
    flag = _fiscal_flag(inputs)
    target_result = inputs.target_result
    target_value = target_result.value if target_result is not None else None
    if target_result is None or target_result.status != "computed":
        return MetricComparisonOutcome(
            status="not_comparable",
            reason=_target_unavailable_reason(inputs),
            target_position="not_comparable",
            peer_median=None,
            peer_min=None,
            peer_max=None,
            peer_values=peer_values,
            fiscal_year_mismatch_flagged=flag,
            target_value=None,
            difference=None,
            min_peers=min_peers,
        )
    if len(inputs.peers) < min_peers:
        return MetricComparisonOutcome(
            status="insufficient_peers",
            reason=(
                f"Only {len(inputs.peers)} peer(s) supplied; at least {min_peers} "
                "peers are needed for a meaningful median"
            ),
            target_position="not_comparable",
            peer_median=None,
            peer_min=None,
            peer_max=None,
            peer_values=peer_values,
            fiscal_year_mismatch_flagged=flag,
            target_value=target_value,
            difference=None,
            min_peers=min_peers,
        )
    unavailable = [peer for peer in inputs.peers if peer.result.status != "computed"]
    if unavailable:
        causes = ", ".join(
            f"{peer.company.company_id} ({peer.result.status})" for peer in unavailable
        )
        return MetricComparisonOutcome(
            status="not_comparable",
            reason=(f"{inputs.metric_id} does not apply to, or lacks data for, peer(s): {causes}"),
            target_position="not_comparable",
            peer_median=None,
            peer_min=None,
            peer_max=None,
            peer_values=peer_values,
            fiscal_year_mismatch_flagged=flag,
            target_value=target_value,
            difference=None,
            min_peers=min_peers,
        )
    values = [value.value for value in peer_values if value.value is not None]
    median = peer_median(values)
    low, high = peer_range(values)
    if target_value is None:
        # Unreachable: a missing or uncomputed target returns
        # `not_comparable` above, and a computed result always carries a
        # value. The explicit check (not assert) keeps the guarantee
        # under `python -O`.
        return MetricComparisonOutcome(
            status="not_comparable",
            reason=f"{inputs.metric_id} has no target value to compare",
            target_position="not_comparable",
            peer_median=None,
            peer_min=None,
            peer_max=None,
            peer_values=peer_values,
            fiscal_year_mismatch_flagged=flag,
            target_value=None,
            difference=None,
            min_peers=min_peers,
        )
    difference = target_value - median
    position: TargetPosition = (
        "above_median" if difference > 0 else "below_median" if difference < 0 else "at_median"
    )
    return MetricComparisonOutcome(
        status="comparable",
        reason="",
        target_position=position,
        peer_median=median,
        peer_min=low,
        peer_max=high,
        peer_values=peer_values,
        fiscal_year_mismatch_flagged=flag,
        target_value=target_value,
        difference=difference,
        min_peers=min_peers,
    )


def compare_all_metrics(
    metric_inputs: tuple[PeerMetricInputs, ...], *, min_peers: int = MIN_PEERS
) -> list[PeerMetricComparison]:
    """Compare every catalogue metric, in the order the inputs were given."""
    return [
        build_metric_comparison(inputs, compare_one_metric(inputs, min_peers=min_peers))
        for inputs in metric_inputs
    ]
