# Financial closure regressions (RM-06/RM-07 slice B: AUD-007, D103).
"""Hand-computed expected values only; synthetic TEST companies throughout.

Covers the gaps the RM-06/RM-07 regression matrix did not: legacy
duration-unknown quarterly cash flows, explicit unknown / mismatched
flow durations, Q3 cumulative derivation and incompatible predecessors,
risk-rule boundary equality and negative/zero equity, and peer
incompatible-period/unit/version exclusions at the minimum-peer edge.
Synthetic threshold sets here are test-only; the shipped config
values (D103 project-defined) are pinned and boundary-tested below.
"""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import pytest

from app.contracts.canonical import Company, FinancialStatement, ItemDuration
from app.contracts.metrics import MetricResult
from app.modules.m3_analysis.domain.engine import calculate_company_metrics
from app.modules.m4_risk.domain.engine import evaluate_one_rule
from app.modules.m4_risk.domain.inputs import RuleInputs
from app.modules.m4_risk.domain.thresholds import ThresholdSet, load_thresholds
from app.modules.m5_peers.domain.comparison import compare_one_metric
from app.modules.m5_peers.domain.inputs import PeerMetricInput, PeerMetricInputs
from tests.unit.m4_risk.example_inputs import make_inputs, make_metric, set_thresholds
from tests.unit.m5_peers.example_inputs import make_company, make_peer
from tests.unit.m5_peers.example_inputs import make_inputs as make_peer_inputs
from tests.unit.m5_peers.example_inputs import make_metric as make_peer_metric

pytestmark = pytest.mark.unit
D = Decimal


def _company() -> Company:
    return Company(
        company_id="comp-test",
        name="Test Synthetic Corp",
        sector="Technology",
        market_code="US",
        fiscal_year_end_month=12,
        external_ids={"ticker": "TEST"},
    )


BASE = {
    "revenue": D("1000"),
    "cost_of_goods_sold": D("600"),
    "gross_profit": D("400"),
    "operating_income": D("200"),
    "net_income": D("100"),
    "total_assets": D("2000"),
    "current_assets": D("500"),
    "inventory": D("100"),
    "trade_receivables": D("150"),
    "current_liabilities": D("250"),
    "total_liabilities": D("1200"),
    "shareholders_equity": D("800"),
    "long_term_debt": D("400"),
    "short_term_debt": D("100"),
    "interest_expense": D("25"),
    "operating_cash_flow": D("180"),
    "capital_expenditure": D("60"),
    "depreciation_and_amortisation": D("50"),
    "shares_outstanding": D("100"),
    "retained_earnings": D("300"),
    "working_capital": D("250"),
    "dividends_paid": D("20"),
    "dividends_per_share": D("0.2"),
    "income_tax_expense": D("25"),
    "pre_tax_income": D("125"),
}


def _stmt(
    period_end: date,
    items: dict[str, Decimal] | None = None,
    *,
    period_type: str = "annual",
    durations: dict[str, ItemDuration] | None = None,
    currency: str = "USD",
    provider: str = "SEC_EDGAR",
    sources: dict[str, str] | None = None,
) -> FinancialStatement:
    return FinancialStatement(
        statement_id=f"stmt-{period_end}-{period_type}-{provider}-{currency}",
        company_id="comp-test",
        filing_type="10-K" if period_type == "annual" else "10-Q",
        period_end=period_end,
        period_type=period_type,  # type: ignore[arg-type]
        currency=currency,
        provider=provider,
        filing_reference=f"accn-{period_end}",
        filed_at=datetime(period_end.year, period_end.month, 28, tzinfo=UTC),
        items=dict(BASE if items is None else items),
        item_sources=sources or {},
        item_durations=durations or {},
    )


def _metric(results: list[MetricResult], metric_id: str, period_end: date) -> MetricResult:
    return next(r for r in results if r.metric_id == metric_id and r.period_end == period_end)


def _dur(kind: str, start: date | None, end: date) -> ItemDuration:
    return ItemDuration(
        kind=kind,  # type: ignore[arg-type]
        period_start=start,
        period_end=end,
        duration_days=(end - start).days if start else None,
    )


# --- AUD-007 legacy duration-unknown ------------------------------------


@pytest.mark.parametrize("metric_id", ["MET-014", "MET-015", "MET-016", "MET-022", "MET-026"])
def test_legacy_quarterly_cash_flow_without_durations_is_insufficient(metric_id: str) -> None:
    """Pre-RM-06 quarterly rows stored YTD cash flows: never standalone."""
    stmt = _stmt(date(2024, 6, 30), period_type="quarterly")  # no durations
    results = calculate_company_metrics(_company(), [stmt], [])
    result = _metric(results, metric_id, date(2024, 6, 30))
    assert result.status == "insufficient_data"
    assert result.value is None
    assert "legacy quarterly" in result.reason or "duration" in result.reason


def test_legacy_quarterly_income_and_balance_metrics_still_compute() -> None:
    """Old parser selected 60-120d income and instant balance lines."""
    stmt = _stmt(date(2024, 6, 30), period_type="quarterly")
    results = calculate_company_metrics(_company(), [stmt], [])
    gross_margin = _metric(results, "MET-003", date(2024, 6, 30))
    assert gross_margin.status == "computed"
    assert gross_margin.value == D("0.4")  # 400/1000
    current_ratio = _metric(results, "MET-009", date(2024, 6, 30))
    assert current_ratio.value == D("2")  # 500/250


def test_legacy_annual_without_durations_uses_period_type_span() -> None:
    stmt = _stmt(date(2024, 12, 31))  # annual, no durations
    results = calculate_company_metrics(_company(), [stmt], [])
    ocf = _metric(results, "MET-014", date(2024, 12, 31))
    assert ocf.status == "computed"
    assert ocf.value == D("180")


@pytest.mark.parametrize(
    ("period_type", "end", "item", "metric_id"),
    [
        ("quarterly", date(2024, 6, 30), "operating_cash_flow", "MET-014"),
        ("quarterly", date(2024, 6, 30), "revenue", "MET-003"),
        ("annual", date(2024, 12, 31), "revenue", "MET-003"),
        ("annual", date(2024, 12, 31), "operating_cash_flow", "MET-014"),
    ],
)
def test_explicit_unknown_flow_duration_is_insufficient(
    period_type: str, end: date, item: str, metric_id: str
) -> None:
    stmt = _stmt(end, period_type=period_type, durations={item: _dur("unknown", None, end)})
    results = calculate_company_metrics(_company(), [stmt], [])
    result = _metric(results, metric_id, end)
    assert result.status == "insufficient_data"
    assert "unknown duration" in result.reason


@pytest.mark.parametrize(
    ("period_type", "end", "kind"),
    [
        ("quarterly", date(2024, 6, 30), "annual"),
        ("annual", date(2024, 12, 31), "quarterly"),
        ("quarterly", date(2024, 6, 30), "point_in_time"),
    ],
)
def test_mismatched_flow_duration_is_insufficient(period_type: str, end: date, kind: str) -> None:
    start = date(2024, 1, 1) if kind != "point_in_time" else end
    stmt = _stmt(
        end,
        period_type=period_type,
        durations={"operating_cash_flow": _dur(kind, start, end)},
    )
    results = calculate_company_metrics(_company(), [stmt], [])
    result = _metric(results, "MET-014", end)
    assert result.status == "insufficient_data"
    assert result.value is None


def test_cumulative_non_derivable_on_annual_is_insufficient() -> None:
    end = date(2024, 12, 31)
    items = {k: v for k, v in BASE.items() if k != "dividends_paid"}
    stmt = _stmt(
        end,
        items,
        durations={"dividends_per_share": _dur("cumulative", date(2024, 1, 1), end)},
    )
    results = calculate_company_metrics(_company(), [stmt], [])
    assert _metric(results, "MET-023", end).status == "insufficient_data"


# --- Quarterly vs cumulative cash-flow verification ----------------------


def _cum_stmt(
    end: date, ocf: Decimal, capex: Decimal, start: date = date(2024, 1, 1), **kw: Any
) -> FinancialStatement:
    items = dict(BASE, operating_cash_flow=ocf, capital_expenditure=capex)
    durations = {
        "operating_cash_flow": _dur("cumulative", start, end),
        "capital_expenditure": _dur("cumulative", start, end),
    }
    return _stmt(end, items, period_type="quarterly", durations=durations, **kw)


def test_q3_standalone_derived_9m_minus_h1() -> None:
    q1 = _cum_stmt(date(2024, 3, 31), D("100"), D("10"))
    h1 = _cum_stmt(date(2024, 6, 30), D("260"), D("25"))
    m9 = _cum_stmt(date(2024, 9, 30), D("430"), D("45"))
    results = calculate_company_metrics(_company(), [q1, h1, m9], [])
    ocf = _metric(results, "MET-014", date(2024, 9, 30))
    assert ocf.value == D("170")  # 430 - 260
    fcf = _metric(results, "MET-015", date(2024, 9, 30))
    assert fcf.value == D("150")  # 170 - (45 - 25)
    margin = _metric(results, "MET-016", date(2024, 9, 30))
    assert margin.value == D("0.15")  # 150 / 1000 standalone revenue


def test_derived_standalone_may_be_negative_not_clamped() -> None:
    q1 = _cum_stmt(date(2024, 3, 31), D("100"), D("10"))
    h1 = _cum_stmt(date(2024, 6, 30), D("50"), D("10"))
    results = calculate_company_metrics(_company(), [q1, h1], [])
    assert _metric(results, "MET-014", date(2024, 6, 30)).value == D("-50")


@pytest.mark.parametrize(
    "predecessor_kwargs",
    [
        {"start": date(2023, 7, 1)},  # different fiscal-year start
        {"currency": "EUR"},
        {"provider": "OTHER_PROVIDER"},
        {"sources": {"operating_cash_flow": "us-gaap:OtherConcept"}},
    ],
)
def test_incompatible_predecessor_never_subtracted(
    predecessor_kwargs: dict[str, Any],
) -> None:
    start = predecessor_kwargs.pop("start", date(2024, 1, 1))
    q1 = _cum_stmt(date(2024, 3, 31), D("100"), D("10"), start=start, **predecessor_kwargs)
    h1 = _cum_stmt(
        date(2024, 6, 30),
        D("260"),
        D("25"),
        sources={"operating_cash_flow": "us-gaap:NetCashProvidedByUsedInOperatingActivities"},
    )
    results = calculate_company_metrics(_company(), [q1, h1], [])
    ocf = _metric(results, "MET-014", date(2024, 6, 30))
    assert ocf.status == "insufficient_data"
    assert "compatible" in ocf.reason


def test_skipped_quarter_predecessor_span_too_long() -> None:
    q1 = _cum_stmt(date(2024, 3, 31), D("100"), D("10"))
    m9 = _cum_stmt(date(2024, 9, 30), D("430"), D("45"))  # no H1: span 183d
    results = calculate_company_metrics(_company(), [q1, m9], [])
    assert _metric(results, "MET-014", date(2024, 9, 30)).status == "insufficient_data"


def test_legacy_prior_does_not_create_trend_for_known_current() -> None:
    legacy_q1 = _stmt(date(2024, 3, 31), period_type="quarterly")
    q2_items = dict(BASE, operating_cash_flow=D("160"))
    q2 = _stmt(
        date(2024, 6, 30),
        q2_items,
        period_type="quarterly",
        durations={"operating_cash_flow": _dur("quarterly", date(2024, 4, 1), date(2024, 6, 30))},
    )
    results = calculate_company_metrics(_company(), [legacy_q1, q2], [])
    ocf = _metric(results, "MET-014", date(2024, 6, 30))
    assert ocf.status == "computed"
    assert ocf.value == D("160")
    assert ocf.previous_value is None  # legacy prior was insufficient, no trend


# --- Risk boundary / missing / negative equity / incompatible periods ----


def _quarterly_rule_inputs(rule_items_now: dict[str, Decimal]) -> RuleInputs:
    prior_items = dict(BASE, revenue=D("900"), net_income=D("90"), operating_cash_flow=D("200"))
    return RuleInputs(
        company_id="comp-test",
        period_end=date(2024, 6, 30),
        metrics={},
        metric_history={},
        current_statement=_stmt(date(2024, 6, 30), rule_items_now, period_type="quarterly"),
        prior_statement=_stmt(date(2024, 3, 31), prior_items, period_type="quarterly"),
        validation_report=None,
        thresholds=ThresholdSet(version="0.1.0-provisional"),
        period_type="quarterly",
        duration_kind="quarterly",
    )


@pytest.mark.parametrize("rule_id", ["RULE-006", "RULE-007"])
def test_direction_rules_do_not_judge_legacy_quarterly_cash_flow(rule_id: str) -> None:
    # Income/revenue up, stored OCF down: would fire if YTD were trusted.
    inputs = _quarterly_rule_inputs(
        dict(BASE, revenue=D("1100"), net_income=D("120"), operating_cash_flow=D("100"))
    )
    finding = evaluate_one_rule(rule_id, inputs)
    assert finding.triggered is False
    assert "legacy quarterly" in finding.reason


def test_shipped_thresholds_are_the_d103_project_defined_values() -> None:
    """D103 (2026-12-24): seven project-defined screening parameters active.

    Screening parameters for this educational system only — not
    regulatory or universal standards (docs/decisions/D103_RISK_THRESHOLDS.md).
    """
    thresholds = load_thresholds()
    assert thresholds.version == "1.0.0-project-defined"
    assert thresholds.min_current_ratio == D("1.2")
    assert thresholds.min_quick_ratio == D("0.8")
    assert thresholds.min_net_margin == D("0.02")
    assert thresholds.max_debt_to_equity == D("2.0")
    assert thresholds.min_interest_coverage == D("2.0")
    assert thresholds.min_fcf_margin == D("0.02")
    assert thresholds.consecutive_declining_periods == 2
    for source in thresholds.threshold_sources.values():
        assert "project-defined screening parameter" in source
        assert "not a regulatory/universal standard" in source


# Safe values for every threshold leg; boundary cases vary one leg.
_SAFE_METRICS = {
    "MET-009": D("2"),
    "MET-010": D("1.4"),
    "MET-005": D("0.12"),
    "MET-011": D("0.667"),
    "MET-013": D("10"),
    "MET-015": D("120"),
    "MET-016": D("0.12"),
}


def _active_config_inputs(overrides: dict[str, Decimal], *, sector: str = "Unknown") -> RuleInputs:
    from dataclasses import replace

    values = {**_SAFE_METRICS, **overrides}
    inputs = make_inputs(
        metrics={mid: make_metric(mid, value) for mid, value in values.items()},
        thresholds=load_thresholds(),
    )
    return replace(inputs, sector=sector)


def test_active_config_equality_never_fires_any_threshold_leg() -> None:
    """Exactly at each shipped limit (1.2/0.8/0.02/2.0/2.0/0.02) passes."""
    inputs = _active_config_inputs(
        {
            "MET-009": D("1.2"),
            "MET-010": D("0.8"),
            "MET-005": D("0.02"),
            "MET-011": D("2.0"),
            "MET-013": D("2.0"),
            "MET-016": D("0.02"),
        }
    )
    for rule_id in ("RULE-001", "RULE-002", "RULE-003", "RULE-004"):
        finding = evaluate_one_rule(rule_id, inputs)
        assert finding.triggered is False, (rule_id, finding.reason)
        assert finding.threshold_version == "1.0.0-project-defined"


@pytest.mark.parametrize(
    ("rule_id", "metric_id", "just_past"),
    [
        ("RULE-001", "MET-009", D("1.1999")),
        ("RULE-001", "MET-010", D("0.7999")),
        ("RULE-002", "MET-005", D("0.0199")),
        ("RULE-003", "MET-011", D("2.0001")),
        ("RULE-003", "MET-013", D("1.9999")),
        ("RULE-004", "MET-016", D("0.0199")),
    ],
)
def test_active_config_just_past_boundary_fires(
    rule_id: str, metric_id: str, just_past: Decimal
) -> None:
    inputs = _active_config_inputs({metric_id: just_past})
    assert evaluate_one_rule(rule_id, inputs).triggered is True


def test_active_config_rule005_exactly_two_falls_fires_one_does_not() -> None:
    ends = (date(2022, 9, 30), date(2023, 9, 30), date(2024, 9, 30))

    def history(values: tuple[Decimal, Decimal, Decimal]) -> dict[str, tuple[MetricResult, ...]]:
        return {
            "MET-003": tuple(
                make_metric("MET-003", value, period_end=end)
                for value, end in zip(values, ends, strict=True)
            ),
            "MET-004": tuple(make_metric("MET-004", D("0.20"), period_end=end) for end in ends),
        }

    two_falls = make_inputs(
        metric_history=history((D("0.40"), D("0.38"), D("0.35"))),
        thresholds=load_thresholds(),
    )
    assert evaluate_one_rule("RULE-005", two_falls).triggered is True
    one_fall = make_inputs(
        metric_history=history((D("0.35"), D("0.38"), D("0.36"))),
        thresholds=load_thresholds(),
    )
    assert evaluate_one_rule("RULE-005", one_fall).triggered is False


@pytest.mark.parametrize("rule_id", ["RULE-001", "RULE-003", "RULE-004"])
def test_active_config_financials_not_applicable_unknown_judged(rule_id: str) -> None:
    """Financials excluded (whole rule); Unknown sector still judged."""
    firing = {"MET-009": D("0.5"), "MET-011": D("9"), "MET-016": D("0.001")}
    financials = evaluate_one_rule(rule_id, _active_config_inputs(firing, sector="Financials"))
    assert financials.triggered is False
    assert financials.status == "not_applicable"
    unknown = evaluate_one_rule(rule_id, _active_config_inputs(firing, sector="Unknown"))
    assert unknown.triggered is True


def test_boundary_equality_never_fires_any_threshold_leg() -> None:
    metrics = {
        "MET-009": make_metric("MET-009", D("1.5")),
        "MET-010": make_metric("MET-010", D("1.0")),
        "MET-005": make_metric("MET-005", D("0.05")),
        "MET-011": make_metric("MET-011", D("2.0")),
        "MET-013": make_metric("MET-013", D("3.0")),
        "MET-015": make_metric("MET-015", D("50")),
        "MET-016": make_metric("MET-016", D("0.05")),
    }
    thresholds = set_thresholds(
        min_current_ratio=D("1.5"),
        min_quick_ratio=D("1.0"),
        min_net_margin=D("0.05"),
        max_debt_to_equity=D("2.0"),
        min_interest_coverage=D("3.0"),
        min_fcf_margin=D("0.05"),
    )
    inputs = make_inputs(metrics=metrics, thresholds=thresholds)
    for rule_id in ("RULE-001", "RULE-002", "RULE-003", "RULE-004"):
        finding = evaluate_one_rule(rule_id, inputs)
        assert finding.triggered is False, (rule_id, finding.reason)


def test_just_below_boundary_fires() -> None:
    metrics = {
        "MET-009": make_metric("MET-009", D("1.4999")),
        "MET-010": make_metric("MET-010", D("2")),
    }
    inputs = make_inputs(
        metrics=metrics,
        thresholds=set_thresholds(min_current_ratio=D("1.5"), min_quick_ratio=D("1.0")),
    )
    assert evaluate_one_rule("RULE-001", inputs).triggered is True


@pytest.mark.parametrize("equity", [D("0"), D("-1")])
def test_zero_or_negative_equity_fires_even_with_thresholds_set(equity: Decimal) -> None:
    inputs = make_inputs(
        current_items={"shareholders_equity": equity},
        thresholds=set_thresholds(max_debt_to_equity=D("2"), min_interest_coverage=D("3")),
    )
    finding = evaluate_one_rule("RULE-003", inputs)
    assert finding.triggered is True
    assert "equity is not positive" in finding.reason


def test_missing_equity_and_missing_metrics_is_insufficient_not_safe() -> None:
    inputs = make_inputs(
        metrics={},
        current_items={},
        thresholds=set_thresholds(max_debt_to_equity=D("2"), min_interest_coverage=D("3")),
    )
    finding = evaluate_one_rule("RULE-003", inputs)
    assert finding.triggered is False
    assert finding.status == "insufficient_data"


def test_incompatible_metric_period_identity_never_feeds_rule() -> None:
    stale = make_metric("MET-009", D("0.5"), period_end=date(2023, 9, 30))
    inputs = make_inputs(
        metrics={"MET-009": stale, "MET-010": make_metric("MET-010", D("2"))},
        thresholds=set_thresholds(min_current_ratio=D("1.5"), min_quick_ratio=D("1.0")),
    )
    finding = evaluate_one_rule("RULE-001", inputs)
    assert finding.triggered is False
    assert "identity does not match" in finding.reason


# --- Peer boundary / missing / incompatible ------------------------------


def _peer_with_result(company_id: str, result: MetricResult) -> PeerMetricInput:
    return PeerMetricInput(
        company=make_company(company_id),
        ticker=f"TEST-{company_id[-1]}",
        result=result,
        price_date=date(2024, 9, 27),
    )


def _inputs_with_peers(peers: tuple[PeerMetricInput, ...], **kw: Any) -> PeerMetricInputs:
    base = make_peer_inputs(D("0.12"), [D("0.10"), D("0.12"), D("0.20")])
    return PeerMetricInputs(
        metric_id=base.metric_id,
        name=base.name,
        target_company=base.target_company,
        target_result=kw.get("target_result", base.target_result),
        target_price_date=base.target_price_date,
        peers=peers,
        max_price_age_days=kw.get("max_price_age_days"),
    )


def test_peer_exactly_at_minimum_compares_one_below_does_not() -> None:
    three = make_peer_inputs(D("0.12"), [D("0.10"), D("0.12"), D("0.20")])
    assert compare_one_metric(three).status == "comparable"
    two = make_peer_inputs(D("0.12"), [D("0.10"), D("0.12")])
    outcome = compare_one_metric(two)
    assert outcome.status == "insufficient_peers"
    assert outcome.peer_median is None


def test_peer_negative_values_median_hand_computed() -> None:
    inputs = make_peer_inputs(D("-0.05"), [D("-0.20"), D("-0.10"), D("0.30")])
    outcome = compare_one_metric(inputs)
    assert outcome.status == "comparable"
    assert outcome.peer_median == D("-0.10")
    assert outcome.difference == D("0.05")
    assert outcome.target_position == "above_median"


@pytest.mark.parametrize(
    "peer_overrides",
    [
        {"period_type": "quarterly", "duration_kind": "quarterly"},
        {"period_type": "annual", "duration_kind": "cumulative"},
        {"unit": "PKR"},
        {"version": "9.9.9"},
    ],
)
def test_incompatible_peer_excluded_and_minimum_not_reduced(
    peer_overrides: dict[str, Any],
) -> None:
    target = make_peer_metric("MET-005", D("0.12")).model_copy(
        update={"period_type": "annual", "duration_kind": "annual", "unit": "ratio"}
    )
    good = [
        _peer_with_result(
            f"comp-peer-{i}",
            make_peer_metric("MET-005", value, company_id=f"comp-peer-{i}").model_copy(
                update={"period_type": "annual", "duration_kind": "annual", "unit": "ratio"}
            ),
        )
        for i, value in enumerate([D("0.10"), D("0.20")], start=1)
    ]
    bad_result = make_peer_metric("MET-005", D("0.99"), company_id="comp-peer-3").model_copy(
        update={
            "period_type": "annual",
            "duration_kind": "annual",
            "unit": "ratio",
            **peer_overrides,
        }
    )
    # model_copy bypasses validators; annual+cumulative is exactly the
    # incompatible identity a legacy row could carry into the domain.
    inputs = _inputs_with_peers(
        (*good, _peer_with_result("comp-peer-3", bad_result)), target_result=target
    )
    outcome = compare_one_metric(inputs)
    assert outcome.status == "insufficient_peers"
    assert outcome.eligible_peer_count == 2
    assert outcome.excluded_peer_count == 1


def test_peer_unknown_period_identity_one_side_excluded() -> None:
    target = make_peer_metric("MET-005", D("0.12")).model_copy(
        update={"period_type": "annual", "duration_kind": "annual"}
    )
    peers = tuple(make_peer(f"comp-peer-{i}", D("0.10")) for i in (1, 2, 3))
    outcome = compare_one_metric(_inputs_with_peers(peers, target_result=target))
    assert outcome.status == "insufficient_peers"
    assert outcome.eligible_peer_count == 0
    assert "cannot be proven" in outcome.reason


def test_peer_missing_result_excluded_with_reason_others_compare() -> None:
    base = make_peer_inputs(D("0.12"), [D("0.10"), D("0.12"), D("0.20")])
    missing = PeerMetricInput(
        company=make_company("comp-peer-9"),
        ticker="TEST-9",
        result=None,
        price_date=None,
        unavailable_reason="peer has no validated statements",
    )
    outcome = compare_one_metric(_inputs_with_peers((*base.peers, missing)))
    assert outcome.status == "comparable"
    assert outcome.peer_median == D("0.12")
    assert outcome.excluded_peer_count == 1
