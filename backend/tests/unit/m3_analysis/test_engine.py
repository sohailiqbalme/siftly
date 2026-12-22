# m3_analysis — unit tests for the metrics engine (FR-4).

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.contracts.canonical import Company, FinancialStatement, PriceBar
from app.modules.m3_analysis.domain.engine import calculate_company_metrics
from tests.unit.m3_analysis.example_inputs import (
    EXAMPLE_CURRENT,
    EXAMPLE_PRIOR,
    EXAMPLE_PRIOR2,
    EXAMPLE_SHARE_PRICE,
    assert_close,
)

pytestmark = pytest.mark.unit


def _company(*, sector: str = "Technology") -> Company:
    """One synthetic TEST company."""
    return Company(
        company_id="comp-test",
        name="Test Synthetic Corp",
        sector=sector,
        market_code="US",
        fiscal_year_end_month=9,
        external_ids={"ticker": "TEST"},
    )


def _statement(
    period_end: date, items: dict[str, Decimal], *, statement_id: str
) -> FinancialStatement:
    """One synthetic TEST annual statement."""
    return FinancialStatement(
        statement_id=statement_id,
        company_id="comp-test",
        filing_type="10-K",
        period_end=period_end,
        period_type="annual",
        currency="USD",
        provider="SEC_EDGAR",
        filing_reference=f"accn-{statement_id}",
        filed_at=datetime(period_end.year, 10, 15, tzinfo=UTC),
        items=dict(items),
    )


def _price_bar() -> PriceBar:
    """One synthetic TEST price bar at the fiscal year end."""
    return PriceBar(
        instrument_id="us:XNAS:TEST",
        company_id="comp-test",
        trade_date=date(2024, 9, 27),
        currency="USD",
        open=EXAMPLE_SHARE_PRICE,
        high=EXAMPLE_SHARE_PRICE,
        low=EXAMPLE_SHARE_PRICE,
        close=EXAMPLE_SHARE_PRICE,
        volume=1000,
        provider="SYNTHETIC",
    )


def _three_period_statements() -> list[FinancialStatement]:
    """Three annual TEST statements: 2022 (prior2), 2023 (prior), 2024 (current)."""
    return [
        _statement(date(2022, 9, 30), EXAMPLE_PRIOR2, statement_id="stmt-2022"),
        _statement(date(2023, 9, 30), EXAMPLE_PRIOR, statement_id="stmt-2023"),
        _statement(date(2024, 9, 30), EXAMPLE_CURRENT, statement_id="stmt-2024"),
    ]


def test_engine_calculates_all_26_metrics_for_every_period() -> None:
    """26 metrics x 3 periods = 78 results, none missing, none guessed."""
    results = calculate_company_metrics(_company(), _three_period_statements(), [_price_bar()])
    assert len(results) == 78
    assert {r.metric_id for r in results} == {f"MET-{n:03d}" for n in range(1, 27)}
    assert all(r.evidence.formula for r in results)
    assert all(r.status in ("computed", "not_applicable", "insufficient_data") for r in results)


def test_engine_latest_period_values_match_the_catalogue_example() -> None:
    """The 2024 results match the catalogue worked example (net margin 12%, F-Score 7)."""
    results = calculate_company_metrics(_company(), _three_period_statements(), [_price_bar()])
    latest = {r.metric_id: r for r in results if r.period_end == date(2024, 9, 30)}
    assert_close(latest["MET-005"].value or Decimal("0"), Decimal("0.12"), Decimal("0.000001"))
    assert latest["MET-024"].value == Decimal("7")
    assert_close(latest["MET-025"].value or Decimal("0"), Decimal("2.386667"), Decimal("0.000001"))
    assert latest["MET-014"].value == Decimal("180")


def test_engine_attaches_trends_only_from_the_second_period() -> None:
    """Net margin 2024 carries a trend vs 2023; 2022 (first period) carries none."""
    results = calculate_company_metrics(_company(), _three_period_statements(), [_price_bar()])
    by_period = {r.period_end: r for r in results if r.metric_id == "MET-005"}
    assert by_period[date(2022, 9, 30)].previous_value is None
    assert by_period[date(2024, 9, 30)].direction == "up"
    assert_close(
        by_period[date(2024, 9, 30)].change or Decimal("0"),
        Decimal("0.12") - Decimal("100") / Decimal("900"),
        Decimal("0.000001"),
    )


def test_engine_returns_not_applicable_for_altman_on_a_bank() -> None:
    """MET-025 is not_applicable for every period of a Financials company."""
    results = calculate_company_metrics(
        _company(sector="Financials"), _three_period_statements(), [_price_bar()]
    )
    altman = [r for r in results if r.metric_id == "MET-025"]
    assert len(altman) == 3
    assert all(r.status == "not_applicable" for r in altman)
    assert all("Financials" in r.reason for r in altman)


def test_engine_first_period_growth_is_insufficient_data() -> None:
    """Growth needs a prior period: the first period is insufficient, not zero."""
    results = calculate_company_metrics(_company(), _three_period_statements(), [_price_bar()])
    first_growth = [
        r for r in results if r.metric_id == "MET-001" and r.period_end == date(2022, 9, 30)
    ][0]
    assert first_growth.status == "insufficient_data"
    assert first_growth.value is None


def test_engine_piotroski_needs_three_periods() -> None:
    """F-Score computes only for 2024; 2022 and 2023 are insufficient data."""
    results = calculate_company_metrics(_company(), _three_period_statements(), [_price_bar()])
    piotroski = {r.period_end: r for r in results if r.metric_id == "MET-024"}
    assert piotroski[date(2024, 9, 30)].status == "computed"
    assert piotroski[date(2023, 9, 30)].status == "insufficient_data"
    assert piotroski[date(2022, 9, 30)].status == "insufficient_data"


def test_engine_one_failed_formula_never_aborts_the_run() -> None:
    """Removing revenue fails the revenue metrics but the current ratio still computes."""
    statements = _three_period_statements()
    broken = _statement(
        date(2024, 9, 30),
        {k: v for k, v in EXAMPLE_CURRENT.items() if k != "revenue"},
        statement_id="stmt-2024-broken",
    )
    results = calculate_company_metrics(
        _company(), [statements[0], statements[1], broken], [_price_bar()]
    )
    latest = {r.metric_id: r for r in results if r.period_end == date(2024, 9, 30)}
    assert latest["MET-003"].status == "insufficient_data"
    assert latest["MET-009"].status == "computed"
    assert latest["MET-009"].value == Decimal("2")


def test_engine_share_price_ignores_price_bar_order() -> None:
    """Unsorted price bars give the same share price as sorted ones.

    P/E is 120 / (120 / 10) = 10 with the 2024-09-27 close of 120; picking
    the last bar in list order instead would give the 2024-03-28 close of
    100 and a P/E of 8.33.
    """
    bars = [
        PriceBar(
            instrument_id="us:XNAS:TEST",
            company_id="comp-test",
            trade_date=date(2024, 6, 28),
            currency="USD",
            open=Decimal("110"),
            high=Decimal("110"),
            low=Decimal("110"),
            close=Decimal("110"),
            volume=1000,
            provider="SYNTHETIC",
        ),
        PriceBar(
            instrument_id="us:XNAS:TEST",
            company_id="comp-test",
            trade_date=date(2024, 9, 27),
            currency="USD",
            open=Decimal("120"),
            high=Decimal("120"),
            low=Decimal("120"),
            close=Decimal("120"),
            volume=1000,
            provider="SYNTHETIC",
        ),
        PriceBar(
            instrument_id="us:XNAS:TEST",
            company_id="comp-test",
            trade_date=date(2024, 3, 28),
            currency="USD",
            open=Decimal("100"),
            high=Decimal("100"),
            low=Decimal("100"),
            close=Decimal("100"),
            volume=1000,
            provider="SYNTHETIC",
        ),
    ]
    results = calculate_company_metrics(_company(), _three_period_statements(), bars)
    latest = {r.metric_id: r for r in results if r.period_end == date(2024, 9, 30)}
    assert latest["MET-020"].value == Decimal("10")


def test_engine_price_metrics_name_why_no_price_is_available() -> None:
    """Issue 6: stale/no bars give clear reasons; other metrics still run."""
    stale_bar = _price_bar().model_copy(update={"trade_date": date(2024, 1, 5)})
    results = calculate_company_metrics(_company(), _three_period_statements(), [stale_bar])
    latest = {r.metric_id: r for r in results if r.period_end == date(2024, 9, 30)}
    for metric_id in ("MET-020", "MET-021", "MET-022", "MET-023", "MET-025"):
        assert latest[metric_id].status == "insufficient_data"
        assert latest[metric_id].value is None
        assert "too old to use" in latest[metric_id].reason
    # Fault isolation: statement-only figures are unaffected.
    assert latest["MET-005"].status == "computed"

    no_bars = calculate_company_metrics(_company(), _three_period_statements(), [])
    latest = {r.metric_id: r for r in no_bars if r.period_end == date(2024, 9, 30)}
    assert "no stored price bar for this company" in latest["MET-020"].reason
    assert latest["MET-005"].status == "computed"
