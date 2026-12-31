# m5_peers — compare one metric across a target and its peers (FR-8).
"""Pure comparison: validated inputs in, a comparison outcome out, no I/O.
Median and range only — never ranking, never a best company.

Eligibility is per peer (AUD-021/022): one peer lacking data, or with an
incompatible period/duration/unit/currency/formula-version/quote date,
is excluded with a named reason; the remaining eligible peers still
produce a median when they meet the configured minimum (config/peers.yaml,
never silently reduced). Dimensionless ratios are not rejected for
statement currency; monetary metrics in different currencies are
not_comparable and no FX conversion is invented.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from app.contracts.peers import PeerMetricComparison, PeerValue
from app.modules.m5_peers.domain.cohort import is_financial
from app.modules.m5_peers.domain.inputs import PeerMetricInput, PeerMetricInputs
from app.modules.m5_peers.domain.median import peer_median, peer_range
from app.modules.m5_peers.domain.outcome import build_metric_comparison
from app.modules.m5_peers.domain.peers_config import load_peer_policy

# Metrics whose value depends on a market quote date.
_PRICE_METRICS = frozenset({"MET-020", "MET-021", "MET-022", "MET-023", "MET-025"})
_DIMENSIONLESS_UNITS = frozenset({"ratio", "x", "points", ""})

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
    min_peers: int
    eligible_peer_count: int = 0
    excluded_peer_count: int = 0
    normalization: str = ""
    driver_note: str = ""


def _identity_mismatch(label: str, target: str | None, peer: str | None) -> str | None:
    if target is None and peer is None:
        return None  # legacy rows on both sides; nothing proven either way
    if target is None or peer is None:
        return f"{label} identity is unknown on one side, so comparability cannot be proven"
    if target != peer:
        return f"{label} differs (target {target}, peer {peer})"
    return None


def _peer_exclusion(inputs: PeerMetricInputs, peer: PeerMetricInput, seen: set[str]) -> str | None:
    """Why this peer is excluded from the median, or None when eligible."""
    company_id = peer.company.company_id
    if company_id == inputs.target_company.company_id:
        return "peer is the target company itself; the subject is excluded"
    if company_id in seen:
        return "duplicate peer entry; counted once only"
    seen.add(company_id)
    if peer.result is None:
        return peer.unavailable_reason or "peer has no usable metric data"
    result = peer.result
    if result.metric_id != inputs.metric_id:
        return f"metric differs (target {inputs.metric_id}, peer {result.metric_id})"
    if result.status != "computed" or result.value is None:
        return f"{result.metric_id} is {result.status}: {result.reason}"
    target = inputs.target_result
    if target is not None:
        for label, target_value, peer_value in (
            ("period type", target.period_type, result.period_type),
            ("duration kind", target.duration_kind, result.duration_kind),
        ):
            mismatch = _identity_mismatch(label, target_value, peer_value)
            if mismatch is not None:
                return mismatch
        if target.version != result.version:
            return (
                f"formula version differs (target {target.version}, "
                f"peer {result.version}); values were not calculated the same way"
            )
        if target.unit != result.unit:
            if target.unit in _DIMENSIONLESS_UNITS and result.unit in _DIMENSIONLESS_UNITS:
                return f"unit differs (target {target.unit!r}, peer {result.unit!r})"
            return (
                f"currency/unit differs (target {target.unit}, peer {result.unit}); "
                "monetary values in different currencies are not compared "
                "and no conversion rate is invented"
            )
    if inputs.require_known_sector and peer.company.sector.strip().lower() in ("", "unknown"):
        return "peer sector is Unknown, so sector applicability cannot be proven"
    if (
        inputs.separate_financial_sector
        and peer.company.sector.strip().lower() not in ("", "unknown")
        and inputs.target_company.sector.strip().lower() not in ("", "unknown")
        and is_financial(peer.company.sector) != is_financial(inputs.target_company.sector)
    ):
        return (
            "financial vs non-financial companies are not pooled in one median "
            f"(peer {peer.company.sector}, target {inputs.target_company.sector}); "
            "leverage and liquidity constructs differ"
        )
    if inputs.metric_id in _PRICE_METRICS:
        if peer.price_date is None:
            return "no market quote date for this price-based metric"
        if peer.price_date > result.period_end:
            return (
                f"quote date {peer.price_date.isoformat()} is after the "
                f"period end {result.period_end.isoformat()}"
            )
        if inputs.max_price_age_days is not None:
            age = (result.period_end - peer.price_date).days
            if age > inputs.max_price_age_days:
                return (
                    f"quote date {peer.price_date.isoformat()} is {age} days "
                    f"before period end, beyond the configured "
                    f"{inputs.max_price_age_days}-day limit"
                )
    return None


def _peer_value(
    inputs: PeerMetricInputs, peer: PeerMetricInput, exclusion: str | None
) -> PeerValue:
    result = peer.result
    notes: list[str] = []
    flags: list[str] = []
    if exclusion is not None:
        notes.append(exclusion)
        flags.append("excluded")
    else:
        if peer.company.sector != inputs.target_company.sector:
            flags.append("different_sector")
            notes.append(
                f"different sector ({peer.company.sector} vs target "
                f"{inputs.target_company.sector}); compared as supplied"
            )
        if peer.company.market_code != inputs.target_company.market_code:
            flags.append("different_market")
            notes.append(
                f"different market/geography ({peer.company.market_code} vs target "
                f"{inputs.target_company.market_code})"
            )
        if peer.currency and inputs.target_currency and peer.currency != inputs.target_currency:
            flags.append("different_statement_currency")
            notes.append(
                f"statement currency {peer.currency} differs from target "
                f"{inputs.target_currency}; this metric is dimensionless or "
                "same-unit, so no conversion rate is invented or applied"
            )
        if peer.restated:
            flags.append("restated")
            notes.append(
                "matched period was restated/amended"
                + (
                    f" (statement version {peer.statement_version})"
                    if peer.statement_version is not None
                    else ""
                )
                + "; the latest validated version is used"
            )
        if result is not None and result.value is not None and result.value < 0:
            flags.append("negative_value")
            notes.append(
                "negative peer value kept in the median/range; read the "
                "sign with the metric definition, not as an ordering"
            )
        if peer.company.fiscal_year_end_month != inputs.target_company.fiscal_year_end_month:
            flags.append("fiscal_year_end_mismatch")
    if (
        result is not None
        and exclusion is None
        and result.period_end != (inputs.target_result.period_end if inputs.target_result else None)
    ):
        flags.append("period_end_mismatch")
        notes.append(
            f"peer period end {result.period_end.isoformat()} differs from "
            "the target period (flagged, previous-available reading)"
        )
    return PeerValue(
        company_id=peer.company.company_id,
        ticker=peer.ticker,
        period_end=result.period_end if result is not None else None,
        price_date=peer.price_date,
        value=result.value if (result is not None and exclusion is None) else None,
        status=(
            "comparable"
            if exclusion is None
            else "insufficient_data"
            if result is None or result.status == "insufficient_data"
            else "not_comparable"
        ),
        reason="; ".join(notes),
        sector=peer.company.sector,
        period_type=result.period_type if result is not None else None,
        duration_kind=result.duration_kind if result is not None else None,
        unit=result.unit if result is not None else "",
        formula_version=result.version if result is not None else "",
        fiscal_year_end_month=peer.company.fiscal_year_end_month,
        market_code=peer.company.market_code,
        currency=peer.currency,
        statement_version=peer.statement_version,
        flags=flags,
    )


def _flag_outliers(peer_values: tuple[PeerValue, ...]) -> tuple[PeerValue, ...]:
    """Flag IQR outliers among eligible peers; never remove them.

    With at least four eligible values, a value outside
    [Q1 - 1.5*IQR, Q3 + 1.5*IQR] is flagged `outlier` and noted. The
    median and range still include it — the range showing the extreme
    is the honest reading, and silently trimming would hide it.
    """
    eligible = [pv for pv in peer_values if pv.status == "comparable" and pv.value is not None]
    if len(eligible) < 4:
        return peer_values
    ordered = sorted(pv.value for pv in eligible if pv.value is not None)
    n = len(ordered)

    def quantile(fraction: Decimal) -> Decimal:
        position = fraction * Decimal(n - 1)
        lower = int(position)
        upper = min(lower + 1, n - 1)
        weight = position - Decimal(lower)
        return ordered[lower] * (Decimal(1) - weight) + ordered[upper] * weight

    q1, q3 = quantile(Decimal("0.25")), quantile(Decimal("0.75"))
    iqr = q3 - q1
    if iqr <= 0:
        return peer_values
    low_fence, high_fence = q1 - Decimal("1.5") * iqr, q3 + Decimal("1.5") * iqr
    flagged: list[PeerValue] = []
    for pv in peer_values:
        if (
            pv.status == "comparable"
            and pv.value is not None
            and (pv.value < low_fence or pv.value > high_fence)
        ):
            note = "outlier by the 1.5xIQR fence; kept in the median and range, not trimmed"
            flagged.append(
                pv.model_copy(
                    update={
                        "flags": [*pv.flags, "outlier"],
                        "reason": f"{pv.reason}; {note}" if pv.reason else note,
                    }
                )
            )
        else:
            flagged.append(pv)
    return tuple(flagged)


def _normalization(inputs: PeerMetricInputs) -> str:
    """Plain-words normalisation actually applied for this metric."""
    target = inputs.target_result
    if target is None:
        return "not normalised: the target metric was not calculated"
    unit = target.unit or "dimensionless"
    period = target.period_type or "unknown period type"
    duration = target.duration_kind or "unknown duration"
    return (
        f"same metric {inputs.metric_id}, formula version {target.version}, "
        f"unit {unit}, {period}/{duration} identity on both sides; "
        "annual, quarterly and cumulative spans are never mixed; "
        "monetary values in different currencies are excluded, never "
        "converted with an invented rate; median and range only"
    )


def _driver_note(inputs: PeerMetricInputs, difference: Decimal | None) -> str:
    """Non-causal reading of the gap: arithmetic only, never a cause."""
    if difference is None:
        return "no difference is shown because the comparison is not comparable"
    if difference == 0:
        return "the target value equals the peer median for this metric and period"
    direction = "above" if difference > 0 else "below"
    return (
        f"the target value is {direction} the peer median by "
        f"{abs(difference)} for this metric and period; this describes "
        "the arithmetic gap only and does not show why it exists"
    )


def _target_unavailable_reason(inputs: PeerMetricInputs) -> str:
    result = inputs.target_result
    if result is None:
        return f"{inputs.metric_id} was not calculated for the target company at the target period"
    return f"{inputs.metric_id} is {result.status}: {result.reason}"


def _fiscal_flag(inputs: PeerMetricInputs, eligible: list[PeerMetricInput]) -> bool:
    target = inputs.target_company
    target_period = inputs.target_result.period_end if inputs.target_result else None
    for peer in eligible:
        if peer.company.fiscal_year_end_month != target.fiscal_year_end_month:
            return True
        if (
            target_period is not None
            and peer.result is not None
            and peer.result.period_end != target_period
        ):
            return True
        if peer.price_date != inputs.target_price_date:
            return True
    return False


def compare_one_metric(
    inputs: PeerMetricInputs, *, min_peers: int | None = None
) -> MetricComparisonOutcome:
    """Compare one metric across the target and its eligible peers (FR-8)."""
    if min_peers is None:
        min_peers = load_peer_policy().min_peers
    seen: set[str] = set()
    exclusions = [_peer_exclusion(inputs, peer, seen) for peer in inputs.peers]
    peer_values = _flag_outliers(
        tuple(
            _peer_value(inputs, peer, exclusion)
            for peer, exclusion in zip(inputs.peers, exclusions, strict=True)
        )
    )
    eligible = [
        peer for peer, exclusion in zip(inputs.peers, exclusions, strict=True) if exclusion is None
    ]
    excluded_count = len(inputs.peers) - len(eligible)
    flag = _fiscal_flag(inputs, eligible)
    target_result = inputs.target_result
    target_value = (
        target_result.value
        if target_result is not None and target_result.status == "computed"
        else None
    )

    def outcome(
        status: ComparisonStatus,
        reason: str,
        position: TargetPosition = "not_comparable",
        median: Decimal | None = None,
        low: Decimal | None = None,
        high: Decimal | None = None,
        difference: Decimal | None = None,
    ) -> MetricComparisonOutcome:
        return MetricComparisonOutcome(
            status=status,
            reason=reason,
            target_position=position,
            peer_median=median,
            peer_min=low,
            peer_max=high,
            peer_values=peer_values,
            fiscal_year_mismatch_flagged=flag,
            target_value=target_value,
            difference=difference,
            min_peers=min_peers,
            eligible_peer_count=len(eligible),
            excluded_peer_count=excluded_count,
            normalization=_normalization(inputs),
            driver_note=_driver_note(inputs, difference),
        )

    if target_result is None or target_result.status != "computed" or target_value is None:
        return outcome("not_comparable", _target_unavailable_reason(inputs))
    if len(eligible) < min_peers:
        excluded_detail = "; ".join(
            f"{peer.company.company_id}: {exclusion}"
            for peer, exclusion in zip(inputs.peers, exclusions, strict=True)
            if exclusion is not None
        )
        reason = (
            f"Only {len(eligible)} eligible peer(s) of {len(inputs.peers)} supplied; "
            f"at least {min_peers} eligible peers are needed for a meaningful median"
        )
        if excluded_detail:
            reason += f". Excluded: {excluded_detail}"
        return outcome("insufficient_peers", reason)
    values = [
        peer.result.value
        for peer in eligible
        if peer.result is not None and peer.result.value is not None
    ]
    median = peer_median(values)
    low, high = peer_range(values)
    difference = target_value - median
    position: TargetPosition = (
        "above_median" if difference > 0 else "below_median" if difference < 0 else "at_median"
    )
    reason = ""
    if len(eligible) == min_peers:
        reason = (
            f"small peer group: exactly the minimum {min_peers} eligible "
            "peers, so one peer changing moves the median"
        )
    if excluded_count:
        excluded_note = (
            f"{excluded_count} peer(s) excluded with reasons recorded per peer; "
            f"median over {len(eligible)} eligible peers"
        )
        reason = f"{reason}; {excluded_note}" if reason else excluded_note
    return outcome("comparable", reason, position, median, low, high, difference)


def compare_all_metrics(
    metric_inputs: tuple[PeerMetricInputs, ...], *, min_peers: int | None = None
) -> list[PeerMetricComparison]:
    """Compare every catalogue metric, in the order the inputs were given."""
    if min_peers is None:
        min_peers = load_peer_policy().min_peers
    return [
        build_metric_comparison(inputs, compare_one_metric(inputs, min_peers=min_peers))
        for inputs in metric_inputs
    ]
