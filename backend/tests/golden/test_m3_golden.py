# m3_analysis — golden tests: engine vs hand-calculated filing values (FR-4, FR-21).
#
# Each fixture in backend/tests/fixtures/m3_golden/<ticker>.json holds real
# statement items copied from the company's official SEC Form 10-K, the share
# price on the last trading day on or before each period end, and the expected
# value of every metric worked out by an independent calculator
# (backend/tests/golden/m3_golden_calc.py, from docs/04-specs/formulas.md —
# never the engine).
# Every fixture value carries its source (company, filing, field).
# These tests never call the internet or a real LLM.

import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from app.contracts.canonical import Company, FinancialStatement, PriceBar
from app.modules.m3_analysis.domain.engine import calculate_company_metrics

pytestmark = pytest.mark.golden

BACKEND_DIR = Path(__file__).resolve().parents[2]
GOLDEN_DIR = BACKEND_DIR / "tests" / "fixtures" / "m3_golden"

# Tolerances, written in the test (Step 5, D4): ratios and multiples ±0.001,
# money (MET-014, MET-015) ±0.01, Altman Z-Score (MET-025) ±0.01,
# Piotroski F-Score (MET-024) exact.
TOLERANCES: dict[str, Decimal] = {
    "MET-014": Decimal("0.01"),
    "MET-015": Decimal("0.01"),
    "MET-024": Decimal("0"),
    "MET-025": Decimal("0.01"),
}
DEFAULT_TOLERANCE = Decimal("0.001")

METRIC_IDS = [f"MET-{n:03d}" for n in range(1, 27)]


def _fixture_paths() -> list[Path]:
    """Golden fixtures, sorted by ticker."""
    return sorted(GOLDEN_DIR.glob("*.json"))


def _load_fixture(path: Path) -> dict[str, Any]:
    """Load one golden fixture (inputs + hand-calculated expected values)."""
    with open(path, encoding="utf-8") as handle:
        fixture: dict[str, Any] = json.load(handle)
        return fixture


def _build_company(fixture: dict[str, Any]) -> Company:
    """Company contract from the fixture's company block."""
    data = fixture["company"]
    return Company(
        company_id=data["company_id"],
        name=data["name"],
        sector=data["sector"],
        market_code=data["market_code"],
        fiscal_year_end_month=data["fiscal_year_end_month"],
        external_ids=data.get("external_ids", {}),
    )


def _build_statements(fixture: dict[str, Any], company_id: str) -> list[FinancialStatement]:
    """Annual statement contracts from the fixture's periods.

    filed_at is derived mechanically (period end + 45 days): the filing date
    is not part of any formula, and the fixture records the filing itself
    (form, accession, URL) for provenance instead.
    """
    statements = []
    for period in sorted(fixture["periods"], key=lambda p: p["period_end"]):
        period_end = date.fromisoformat(period["period_end"])
        statements.append(
            FinancialStatement(
                statement_id=f"{company_id}:{period_end.isoformat()}",
                company_id=company_id,
                filing_type="10-K",
                period_end=period_end,
                period_type="annual",
                currency="USD",
                provider="SEC_EDGAR",
                filing_reference=period["filing"]["accession"],
                filed_at=datetime.combine(
                    period_end + timedelta(days=45), datetime.min.time(), tzinfo=UTC
                ),
                items={key: Decimal(value) for key, value in period["items"].items()},
            )
        )
    return statements


def _build_price_bars(fixture: dict[str, Any], company_id: str) -> list[PriceBar]:
    """Price-bar contracts from the fixture's recorded closes (OHLC all = close)."""
    bars = []
    for entry in sorted(fixture["prices"], key=lambda p: p["trade_date"]):
        close = Decimal(entry["close"])
        bars.append(
            PriceBar(
                instrument_id=f"{company_id}:price",
                company_id=company_id,
                trade_date=date.fromisoformat(entry["trade_date"]),
                currency="USD",
                open=close,
                high=close,
                low=close,
                close=close,
                volume=0,
                provider="NASDAQ",
            )
        )
    return bars


@pytest.mark.parametrize("fixture_path", _fixture_paths(), ids=lambda p: p.stem)
def test_golden_company_metrics_match_hand_calculated_values(fixture_path: Path) -> None:
    """Every metric, every period: status and value match the hand calculation."""
    fixture = _load_fixture(fixture_path)
    company = _build_company(fixture)
    statements = _build_statements(fixture, company.company_id)
    price_bars = _build_price_bars(fixture, company.company_id)

    results = calculate_company_metrics(company, statements, price_bars)
    by_key = {(r.period_end.isoformat(), r.metric_id): r for r in results}

    expected = fixture["expected"]
    assert set(expected) == {p["period_end"] for p in fixture["periods"]}
    for period_end, period_expected in expected.items():
        assert set(period_expected) == set(METRIC_IDS), f"{fixture_path.stem} {period_end}"
        for metric_id in METRIC_IDS:
            result = by_key[(period_end, metric_id)]
            want = period_expected[metric_id]
            assert result.status == want["status"], (
                f"{fixture_path.stem} {period_end} {metric_id}: "
                f"status {result.status} != expected {want['status']} "
                f"({want['reason']})"
            )
            tolerance = TOLERANCES.get(metric_id, DEFAULT_TOLERANCE)
            if want["status"] == "computed":
                assert result.value is not None
                assert abs(result.value - Decimal(want["value"])) <= tolerance, (
                    f"{fixture_path.stem} {period_end} {metric_id}: "
                    f"value {result.value} != expected {want['value']} ± {tolerance}"
                )
                assert result.reason == ""
                expected_label = (
                    "provider_retrieved" if metric_id == "MET-014" else "system_calculated"
                )
                assert result.evidence.output_label == expected_label
            else:
                assert result.value is None
                assert result.reason.strip(), f"{fixture_path.stem} {period_end} {metric_id}"
            want_trend = want["trend"]
            if want_trend is None:
                assert result.previous_value is None
                assert result.change is None
                assert result.direction is None
            else:
                assert result.previous_value is not None
                assert result.change is not None
                assert result.direction == want_trend["direction"]
                assert (
                    abs(result.previous_value - Decimal(want_trend["previous_value"])) <= tolerance
                )
                assert abs(result.change - Decimal(want_trend["change"])) <= tolerance


def test_every_formula_has_at_least_one_computed_golden_case() -> None:
    """Acceptance: each of the 26 formulas is checked against real filing data."""
    computed: set[str] = set()
    for path in _fixture_paths():
        fixture = _load_fixture(path)
        for period_expected in fixture["expected"].values():
            for metric_id, entry in period_expected.items():
                if entry["status"] == "computed":
                    computed.add(metric_id)
    missing = sorted(set(METRIC_IDS) - computed)
    assert not missing, f"formulas with no computed golden case: {missing}"
