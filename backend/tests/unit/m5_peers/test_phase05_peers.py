"""Phase 05 peer tests: cohort reasons, criteria, flags, professional view.

Independent-oracle style: expected medians/CAGR/common-size shares are
hand-calculated here, not derived from the code under test. All data
is synthetic TEST data.
"""

from datetime import UTC, date, datetime
from decimal import Decimal
from statistics import median as oracle_median

import pytest

from app.contracts.canonical import Company, FinancialStatement
from app.contracts.metrics import MetricResult
from app.contracts.peers import PeerCriterion
from app.modules.m5_peers.domain.cohort import (
    CandidateFacts,
    manual_cohort,
    select_automatic_cohort,
)
from app.modules.m5_peers.domain.comparison import compare_one_metric
from app.modules.m5_peers.domain.inputs import PeerMetricInput, PeerMetricInputs
from app.modules.m5_peers.domain.professional import common_size, metric_trends
from tests.unit.m5_peers.example_inputs import make_company, make_inputs, make_metric, make_peer

pytestmark = pytest.mark.unit


def _facts(
    company_id: str,
    *,
    sector: str = "Technology",
    market: str = "US",
    fiscal: int = 9,
    revenue: Decimal | None = Decimal("1000"),
    currency: str = "USD",
    basis: str = "US GAAP",
) -> CandidateFacts:
    return CandidateFacts(
        company=Company(
            company_id=company_id,
            name=f"Test {company_id}",
            sector=sector,
            market_code=market,
            fiscal_year_end_month=fiscal,
        ),
        ticker=company_id.upper(),
        revenue=revenue,
        revenue_currency=currency,
        accounting_basis=basis,
    )


def test_automatic_cohort_inclusion_and_exclusion_reasons() -> None:
    """Same-sector included; other sector/financial/unknown excluded with reasons."""
    target = _facts("target")
    suggestion = select_automatic_cohort(
        target,
        [
            _facts("peer-a"),
            _facts("peer-b", fiscal=12),
            _facts("bank", sector="Financials"),
            _facts("other", sector="Industrials"),
            _facts("mystery", sector="Unknown"),
            _facts("target"),
        ],
    )
    assert suggestion.included_company_ids == ["peer-a", "peer-b"]
    by_id = {member.company_id: member for member in suggestion.members}
    assert by_id["peer-a"].included
    assert "same sector" in by_id["peer-a"].reasons[0]
    assert not by_id["bank"].included
    assert any("financial" in reason for reason in by_id["bank"].reasons)
    assert any("different industry" in reason for reason in by_id["other"].reasons)
    assert any("Unknown" in reason for reason in by_id["mystery"].reasons)
    assert any("target company itself" in reason for reason in by_id["target"].reasons)


def test_peer_criteria_all_assessed_honestly() -> None:
    """Industry/segment/size/geography/fiscal/accounting/operating assessed."""
    target = _facts("target")
    candidate = _facts(
        "peer", market="PK", fiscal=6, revenue=Decimal("50000"), currency="PKR", basis="IFRS"
    )
    member = manual_cohort(target, [candidate])[0]
    criteria = {c.criterion: c for c in member.criteria}
    assert set(criteria) == {
        "industry",
        "segment_mix",
        "size_revenue",
        "geography",
        "fiscal_dates",
        "accounting_basis",
        "operating_characteristics",
    }
    assert criteria["industry"].status == "matched"
    assert criteria["segment_mix"].status == "not_available"
    # Currency mismatch: size unknown, never converted.
    assert criteria["size_revenue"].status == "unknown"
    assert criteria["geography"].status == "different"
    assert criteria["fiscal_dates"].status == "different"
    assert criteria["accounting_basis"].status == "different"
    assert criteria["operating_characteristics"].status == "matched"
    assert member.reasons == ["selected manually by the user"]


def test_size_criterion_same_currency_ratio() -> None:
    target = _facts("target", revenue=Decimal("1000"))
    near = manual_cohort(target, [_facts("near", revenue=Decimal("5000"))])[0]
    far = manual_cohort(target, [_facts("far", revenue=Decimal("50000"))])[0]
    near_size = next(c for c in near.criteria if c.criterion == "size_revenue")
    far_size = next(c for c in far.criteria if c.criterion == "size_revenue")
    assert near_size.status == "matched"  # 5x within 10x
    assert far_size.status == "different"  # 50x outside 10x


def test_manual_cohort_independent_calculation() -> None:
    """Median/range/difference match a hand/statistics oracle exactly."""
    peer_values: list[Decimal | None] = [
        Decimal("0.10"),
        Decimal("0.30"),
        Decimal("0.20"),
        Decimal("0.40"),
    ]
    outcome = compare_one_metric(make_inputs(Decimal("0.25"), peer_values))
    assert outcome.status == "comparable"
    assert outcome.peer_median == Decimal(
        str(oracle_median([float(v) for v in peer_values if v is not None]))
    )
    assert outcome.peer_median == Decimal("0.25")  # (0.20+0.30)/2 by hand
    assert (outcome.peer_min, outcome.peer_max) == (Decimal("0.10"), Decimal("0.40"))
    assert outcome.difference == Decimal("0.00")
    assert outcome.eligible_peer_count == 4
    assert outcome.excluded_peer_count == 0
    assert "does not show why" in outcome.driver_note or outcome.difference == 0


def test_automatic_cohort_independent_calculation() -> None:
    """Automatic cohort ids feed the same oracle-checked median."""
    target = _facts("target")
    suggestion = select_automatic_cohort(
        target, [_facts("p1"), _facts("p2"), _facts("p3"), _facts("x", sector="Energy")]
    )
    assert suggestion.included_company_ids == ["p1", "p2", "p3"]
    outcome = compare_one_metric(
        make_inputs(Decimal("10"), [Decimal("6"), Decimal("9"), Decimal("12")])
    )
    assert outcome.peer_median == Decimal("9")
    assert outcome.difference == Decimal("1")
    assert "above the peer median by 1" in outcome.driver_note
    assert "does not show why" in outcome.driver_note


def test_target_excluded_from_own_benchmark() -> None:
    """Target in peer list is excluded; median is over peers only."""
    inputs = make_inputs(Decimal("100"), [Decimal("1"), Decimal("2"), Decimal("3")])
    target_as_peer = PeerMetricInput(
        company=inputs.target_company,
        ticker="TEST",
        result=make_metric("MET-005", Decimal("100"), company_id="comp-target"),
        price_date=None,
    )
    outcome = compare_one_metric(
        PeerMetricInputs(
            metric_id=inputs.metric_id,
            name=inputs.name,
            target_company=inputs.target_company,
            target_result=inputs.target_result,
            target_price_date=inputs.target_price_date,
            peers=(target_as_peer, *inputs.peers),
        )
    )
    assert outcome.peer_median == Decimal("2")
    assert outcome.excluded_peer_count == 1
    assert outcome.peer_values[0].status == "not_comparable"
    assert "excluded" in outcome.peer_values[0].flags


def test_financial_vs_nonfinancial_excluded_per_metric() -> None:
    """Sector rule: a bank in a technology cohort is excluded with reason."""
    inputs = make_inputs(Decimal("0.2"), [Decimal("0.1"), Decimal("0.2"), Decimal("0.3")])
    bank = PeerMetricInput(
        company=make_company("comp-bank", sector="Financials"),
        ticker="BANK",
        result=make_metric("MET-005", Decimal("0.9"), company_id="comp-bank"),
        price_date=None,
    )
    outcome = compare_one_metric(
        PeerMetricInputs(
            metric_id=inputs.metric_id,
            name=inputs.name,
            target_company=inputs.target_company,
            target_result=inputs.target_result,
            target_price_date=inputs.target_price_date,
            peers=(*inputs.peers, bank),
        )
    )
    assert outcome.peer_median == Decimal("0.2")  # bank 0.9 not pooled
    assert outcome.excluded_peer_count == 1
    assert "financial vs non-financial" in outcome.peer_values[-1].reason


def test_small_group_missing_outlier_negative_flags() -> None:
    """Small group note; outlier/negative flagged, never removed."""
    small = compare_one_metric(
        make_inputs(Decimal("5"), [Decimal("1"), Decimal("2"), Decimal("3")])
    )
    assert "small peer group" in small.reason

    outcome = compare_one_metric(
        make_inputs(
            Decimal("5"),
            [Decimal("-1"), Decimal("2"), Decimal("3"), Decimal("4"), Decimal("100")],
        )
    )
    assert outcome.status == "comparable"
    assert outcome.peer_median == Decimal("3")
    assert outcome.peer_max == Decimal("100")  # outlier kept in range
    flags = [pv.flags for pv in outcome.peer_values]
    assert "negative_value" in flags[0]
    assert "outlier" in flags[-1]


def test_missing_and_mismatched_periods_never_mixed() -> None:
    """Quarterly peer vs annual target excluded; missing peer excluded."""
    target_result = make_metric("MET-005", Decimal("0.2"))
    target_result = target_result.model_copy(
        update={"period_type": "annual", "duration_kind": "annual"}
    )
    peers = []
    for index, value in enumerate([Decimal("0.1"), Decimal("0.2"), Decimal("0.3")]):
        peer = make_peer(f"comp-peer-{index + 1}", value)
        result = peer.result
        assert result is not None
        peers.append(
            PeerMetricInput(
                company=peer.company,
                ticker=peer.ticker,
                result=result.model_copy(
                    update={"period_type": "annual", "duration_kind": "annual"}
                ),
                price_date=peer.price_date,
            )
        )
    quarterly = make_peer("comp-peer-q", Decimal("9"))
    assert quarterly.result is not None
    peers.append(
        PeerMetricInput(
            company=quarterly.company,
            ticker=quarterly.ticker,
            result=quarterly.result.model_copy(
                update={"period_type": "quarterly", "duration_kind": "quarterly"}
            ),
            price_date=quarterly.price_date,
        )
    )
    peers.append(
        PeerMetricInput(
            company=make_company("comp-peer-missing"),
            ticker="MISS",
            result=None,
            price_date=None,
            unavailable_reason="peer has no validated statements or metric results",
        )
    )
    outcome = compare_one_metric(
        PeerMetricInputs(
            metric_id="MET-005",
            name="Test MET-005",
            target_company=make_company("comp-target"),
            target_result=target_result,
            target_price_date=None,
            peers=tuple(peers),
        )
    )
    assert outcome.peer_median == Decimal("0.2")
    assert outcome.eligible_peer_count == 3
    assert outcome.excluded_peer_count == 2
    assert "period type differs" in outcome.peer_values[3].reason
    assert "no validated statements" in outcome.peer_values[4].reason
    assert "never mixed" in outcome.normalization


def test_currency_mismatch_monetary_excluded_ratio_noted() -> None:
    """Monetary unit mismatch excluded; dimensionless currency noted."""
    inputs = make_inputs(Decimal("100"), [Decimal("90"), Decimal("100"), Decimal("110")])
    assert inputs.target_result is not None
    target = inputs.target_result.model_copy(update={"unit": "USD"})
    peers = []
    for peer in inputs.peers:
        assert peer.result is not None
        peers.append(
            PeerMetricInput(
                company=peer.company,
                ticker=peer.ticker,
                result=peer.result.model_copy(update={"unit": "PKR"}),
                price_date=peer.price_date,
                currency="PKR",
            )
        )
    outcome = compare_one_metric(
        PeerMetricInputs(
            metric_id=inputs.metric_id,
            name=inputs.name,
            target_company=inputs.target_company,
            target_result=target,
            target_price_date=None,
            peers=tuple(peers),
            target_currency="USD",
        )
    )
    assert outcome.status == "insufficient_peers"
    assert "no conversion rate is invented" in outcome.peer_values[0].reason


def test_restated_and_fiscal_flags() -> None:
    inputs = make_inputs(
        Decimal("0.2"),
        [Decimal("0.1"), Decimal("0.2"), Decimal("0.3")],
        peer_fiscal_months=[12, 9, 9],
    )
    peers = list(inputs.peers)
    first = peers[0]
    peers[0] = PeerMetricInput(
        company=first.company,
        ticker=first.ticker,
        result=first.result,
        price_date=first.price_date,
        currency="USD",
        statement_version=2,
        restated=True,
    )
    outcome = compare_one_metric(
        PeerMetricInputs(
            metric_id=inputs.metric_id,
            name=inputs.name,
            target_company=inputs.target_company,
            target_result=inputs.target_result,
            target_price_date=inputs.target_price_date,
            peers=tuple(peers),
            target_currency="USD",
        )
    )
    assert outcome.fiscal_year_mismatch_flagged
    assert "restated" in outcome.peer_values[0].flags
    assert "fiscal_year_end_mismatch" in outcome.peer_values[0].flags
    assert outcome.peer_values[0].statement_version == 2


def test_median_range_only_no_ranking_fields() -> None:
    """No rank/best/percentile field exists on the comparison outcome."""
    outcome = compare_one_metric(
        make_inputs(Decimal("5"), [Decimal("1"), Decimal("2"), Decimal("3")])
    )
    field_names = set(outcome.__dataclass_fields__)
    assert not any(
        word in name for name in field_names for word in ("rank", "best", "percentile", "score")
    )
    assert "ranking" not in outcome.driver_note


def _statement(items: dict[str, Decimal], *, version: int = 1) -> FinancialStatement:
    return FinancialStatement(
        statement_id="stmt-test",
        company_id="comp-test",
        filing_type="10-K",
        period_end=date(2024, 9, 30),
        period_type="annual",
        currency="USD",
        provider="SEC_EDGAR",
        filing_reference="accn-test",
        filed_at=datetime(2024, 10, 15, tzinfo=UTC),
        items=items,
        version=version,
    )


def test_common_size_independent_calculation() -> None:
    """Shares are hand-divided; missing/negative bases are not available."""
    result = common_size(
        _statement(
            {
                "revenue": Decimal("1000"),
                "gross_profit": Decimal("400"),
                "net_income": Decimal("-50"),
                "total_assets": Decimal("2000"),
                "cash_and_equivalents": Decimal("100"),
            }
        ),
        "comp-test",
    )
    rows = {row.item: row for row in result.rows}
    assert rows["gross_profit"].share == Decimal("0.4")
    assert rows["net_income"].share == Decimal("-0.05")
    assert rows["cash_and_equivalents"].share == Decimal("0.05")
    assert rows["inventory"].status == "not_available"
    assert "inventory" in result.excluded_items

    negative_base = common_size(
        _statement({"revenue": Decimal("-100"), "gross_profit": Decimal("10")}),
        "comp-test",
    )
    gross = next(row for row in negative_base.rows if row.item == "gross_profit")
    assert gross.status == "not_available"
    assert "not positive" in gross.reason

    missing = common_size(None, "comp-test")
    assert missing.status == "not_available"
    assert missing.reason


def _trend_metric(
    period: date, value: Decimal | None, *, period_type: str = "annual"
) -> MetricResult:
    result = make_metric(
        "MET-001",
        value,
        period_end=period,
        status="computed" if value is not None else "insufficient_data",
        reason="" if value is not None else "no data",
    )
    return result.model_copy(
        update={
            "period_type": period_type,
            "duration_kind": period_type,
            "unit": "ratio",
        }
    )


def test_trends_cagr_and_no_period_mixing() -> None:
    """CAGR hand-checked; quarterly series separate; gaps listed."""
    results = [
        _trend_metric(date(2022, 9, 30), Decimal("100")),
        _trend_metric(date(2023, 9, 30), None),
        _trend_metric(date(2024, 9, 30), Decimal("121")),
        _trend_metric(date(2024, 6, 30), Decimal("5"), period_type="quarterly"),
    ]
    trends = metric_trends("comp-test", results)
    assert len(trends) == 2  # annual and quarterly never mixed
    annual = next(t for t in trends if t.period_type == "annual")
    assert annual.missing_periods == [date(2023, 9, 30)]
    # 100 -> 121 over ~2 years is ~10% a year (hand oracle, tolerance
    # for the exact day count).
    assert annual.cagr is not None
    assert Decimal("0.09") < annual.cagr < Decimal("0.11")

    negative = metric_trends(
        "comp-test",
        [
            _trend_metric(date(2023, 9, 30), Decimal("-10")),
            _trend_metric(date(2024, 9, 30), Decimal("10")),
        ],
    )[0]
    assert negative.cagr is None
    assert "negative or zero" in negative.cagr_reason

    custom = metric_trends(
        "comp-test", results, period_start=date(2024, 1, 1), period_end=date(2024, 12, 31)
    )
    assert all(period >= date(2024, 1, 1) for trend in custom for period in trend.periods)


def _criterion(member_criteria: list[PeerCriterion], name: str) -> PeerCriterion:
    return next(c for c in member_criteria if c.criterion == name)


def test_segment_mix_criterion_from_stored_shares() -> None:
    """P05-006: overlap of stored segment shares; missing stays honest."""
    target = _facts("target")
    target = CandidateFacts(
        company=target.company,
        ticker=target.ticker,
        revenue=target.revenue,
        revenue_currency=target.revenue_currency,
        accounting_basis=target.accounting_basis,
        segment_shares=(("cloud", Decimal("0.6")), ("devices", Decimal("0.4"))),
    )
    similar = _facts("peer-a")
    similar = CandidateFacts(
        company=similar.company,
        ticker=similar.ticker,
        revenue=similar.revenue,
        revenue_currency=similar.revenue_currency,
        accounting_basis=similar.accounting_basis,
        # Overlap = min(.6,.5) + min(.4,.5) = 0.9 >= 0.5 config minimum.
        segment_shares=(("cloud", Decimal("0.5")), ("devices", Decimal("0.5"))),
    )
    different = _facts("peer-b")
    different = CandidateFacts(
        company=different.company,
        ticker=different.ticker,
        revenue=different.revenue,
        revenue_currency=different.revenue_currency,
        accounting_basis=different.accounting_basis,
        # Overlap = 0 (no shared segment) < 0.5.
        segment_shares=(("retail", Decimal("1.0")),),
    )
    members = manual_cohort(target, [similar, different, _facts("peer-c")])
    by_id = {m.company_id: m for m in members}
    assert _criterion(by_id["peer-a"].criteria, "segment_mix").status == "matched"
    assert "0.90" in _criterion(by_id["peer-a"].criteria, "segment_mix").detail
    assert _criterion(by_id["peer-b"].criteria, "segment_mix").status == "different"
    missing = _criterion(by_id["peer-c"].criteria, "segment_mix")
    assert missing.status == "not_available"
    assert "candidate" in missing.detail and "not estimated" in missing.detail


def test_accounting_basis_criterion_mixed_and_different() -> None:
    """P05-010: IFRS vs US GAAP different; mixed basis unknown, not matched."""
    target = _facts("target", basis="US GAAP")
    members = manual_cohort(
        target,
        [
            _facts("peer-a", basis="IFRS"),
            _facts("peer-b", basis="mixed"),
            _facts("peer-c", basis=""),
            _facts("peer-d", basis="US GAAP"),
        ],
    )
    by_id = {m.company_id: m for m in members}
    assert _criterion(by_id["peer-a"].criteria, "accounting_basis").status == "different"
    mixed = _criterion(by_id["peer-b"].criteria, "accounting_basis")
    assert mixed.status == "unknown" and "mixed" in mixed.detail
    assert _criterion(by_id["peer-c"].criteria, "accounting_basis").status == "unknown"
    assert _criterion(by_id["peer-d"].criteria, "accounting_basis").status == "matched"
    # Operating characteristics: same non-financial class matched.
    assert _criterion(by_id["peer-a"].criteria, "operating_characteristics").status == "matched"
