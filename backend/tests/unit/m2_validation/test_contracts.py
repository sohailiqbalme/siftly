"""Unit tests for all finalized Step 1 contracts (JSON round-trip, Decimal/UTC, frozen)."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.contracts.assistant import ClaimCheckResult, VerifiedExplanation
from app.contracts.canonical import (
    Company,
    DataQualityReport,
    Exchange,
    FinancialStatement,
    Instrument,
    Market,
    MarketDataSource,
    PriceBar,
    QualityFlag,
)
from app.contracts.evidence import AnalysisSnapshot, Evidence
from app.contracts.metrics import MetricResult
from app.contracts.peers import PeerComparison, PeerMetricComparison, PeerValue
from app.contracts.risk import RiskFinding

pytestmark = pytest.mark.unit

UTC_NOW = datetime(2026, 12, 6, 12, 0, 0, tzinfo=UTC)


def _sample_evidence() -> Evidence:
    return Evidence(
        source="SYNTHETIC_FIXTURE",
        filing_or_field="10-K/TEST/2026-12-31",
        formula="net_income / revenue",
        inputs={"net_income": "120.0000", "revenue": "1000.0000"},
        timestamp=UTC_NOW,
        version="1.0.0",
        result="0.120000",
        output_label="system_calculated",
    )


def test_all_contracts_roundtrip_through_json_and_are_frozen() -> None:
    """Every Step 1 contract serializes to JSON and deserializes identically."""
    ev = _sample_evidence()
    snap = AnalysisSnapshot(
        snapshot_id="snap-test-1",
        company_id="comp-test-1",
        created_at=UTC_NOW,
        evidence_records=[ev],
    )
    market = Market(code="XX", name="Synthetic Market", currency="USD")
    exchange = Exchange(mic="XSYN", name="Synthetic Exchange", market_code="XX")
    company = Company(
        company_id="comp-test-1",
        name="Test Synthetic Corp",
        sector="Technology",
        market_code="XX",
        fiscal_year_end_month=9,
        external_ids={"synthetic_id": "0001"},
    )
    instrument = Instrument(
        instrument_id="inst-test-1",
        company_id="comp-test-1",
        ticker="TEST",
        exchange_mic="XSYN",
        currency="USD",
    )
    stmt = FinancialStatement(
        statement_id="stmt-test-1",
        company_id="comp-test-1",
        filing_type="10-K",
        period_end=date(2026, 9, 30),
        period_type="annual",
        currency="USD",
        provider="SYNTHETIC_FIXTURE",
        filing_reference="ref-1",
        filed_at=UTC_NOW,
        items={"revenue": Decimal("1000.0000"), "net_income": Decimal("120.0000")},
    )
    bar = PriceBar(
        instrument_id="inst-test-1",
        company_id="comp-test-1",
        trade_date=date(2026, 12, 4),
        currency="USD",
        open=Decimal("100.0000"),
        high=Decimal("105.5000"),
        low=Decimal("99.2500"),
        close=Decimal("104.0000"),
        volume=1000,
        provider="SYNTHETIC_ADAPTER",
    )
    dq = DataQualityReport(
        company_id="comp-test-1",
        passed=True,
        flags=[QualityFlag(code="OK", severity="warning", field="none", reason="synthetic")],
    )
    metric = MetricResult(
        metric_id="MET-005",
        name="Net margin",
        company_id="comp-test-1",
        period_end=date(2026, 9, 30),
        status="computed",
        value=Decimal("0.120000"),
        unit="ratio",
        version="1.0.0",
        evidence=ev,
    )
    finding = RiskFinding(
        finding_id="rf-1",
        rule_id="RULE-002",
        name="Profitability risk",
        company_id="comp-test-1",
        period_end=date(2026, 9, 30),
        label="neutral_observation",
        triggered=False,
        threshold_version="0.1.0-provisional",
        affected_periods=[date(2026, 9, 30)],
        reason="Synthetic check passed.",
        evidence=ev,
    )
    peer_cmp = PeerComparison(
        comparison_id="pc-1",
        target_company_id="comp-test-1",
        peer_company_ids=["comp-test-2"],
        comparisons=[
            PeerMetricComparison(
                metric_id="MET-005",
                name="Net margin",
                target_company_id="comp-test-1",
                target_position="above_median",
                peer_median=Decimal("0.100000"),
                peer_min=Decimal("0.080000"),
                peer_max=Decimal("0.120000"),
                status="comparable",
                peer_values=[
                    PeerValue(
                        company_id="comp-test-2",
                        ticker="TST2",
                        period_end=date(2026, 12, 31),
                        value=Decimal("0.100000"),
                        status="comparable",
                    )
                ],
                evidence=ev,
            )
        ],
        created_at=UTC_NOW,
    )
    explanation = VerifiedExplanation(
        answer_text="Net margin was 12.0%.",
        mode="llm_verified",
        language="en",
        claims=[ClaimCheckResult(claim_text="12.0%", supported=True, supporting_evidence_index=0)],
        cited_evidence=[ev],
        generated_at=UTC_NOW,
    )

    for model in (
        ev,
        snap,
        market,
        exchange,
        company,
        instrument,
        stmt,
        bar,
        dq,
        metric,
        finding,
        peer_cmp,
        explanation,
    ):
        rehydrated = type(model).model_validate_json(model.model_dump_json())
        assert rehydrated == model

    with pytest.raises(ValidationError):
        setattr(snap, "company_id", "mutated")


def test_contracts_reject_float_money_and_naive_datetimes() -> None:
    """Strict Decimal rejects Python and JSON floats; UtcDatetime rejects naive timestamps."""
    with pytest.raises(ValidationError):
        PriceBar(
            instrument_id="inst-test-1",
            company_id="comp-test-1",
            trade_date=date(2026, 12, 4),
            currency="USD",
            open=Decimal("100.00"),
            high=Decimal("101.00"),
            low=Decimal("99.00"),
            close=100.5,  # type: ignore[arg-type]
            volume=10,
            provider="SYNTHETIC",
        )

    bad_json = (
        '{"instrument_id":"i1","company_id":"c1","trade_date":"2026-12-04","currency":"USD",'
        '"open":100.5,"high":"101.0","low":"99.0","close":"100.0","volume":10,"provider":"SYN"}'
    )
    with pytest.raises(ValidationError):
        PriceBar.model_validate_json(bad_json)

    with pytest.raises(ValidationError):
        Evidence(
            source="SYNTHETIC",
            filing_or_field="f1",
            formula="x",
            timestamp=datetime(2026, 12, 6, 12, 0, 0),  # naive datetime
            version="1.0.0",
            result="1",
            output_label="system_calculated",
        )


def test_metric_result_enforces_not_applicable_and_computed_rules() -> None:
    """MetricResult handles 'not_applicable' (e.g. banks) and rejects inconsistent states."""
    ev = _sample_evidence()
    na_metric = MetricResult(
        metric_id="MET-025",
        name="Altman Z-Score",
        company_id="comp-bank-1",
        period_end=date(2026, 12, 31),
        status="not_applicable",
        value=None,
        reason="Altman Z-Score does not apply to financial companies.",
        version="1.0.0",
        evidence=ev,
    )
    assert na_metric.value is None

    with pytest.raises(ValidationError):
        MetricResult(
            metric_id="MET-025",
            name="Altman Z-Score",
            company_id="comp-bank-1",
            period_end=date(2026, 12, 31),
            status="computed",
            value=None,
            version="1.0.0",
            evidence=ev,
        )

    with pytest.raises(ValidationError):
        MetricResult(
            metric_id="MET-025",
            name="Altman Z-Score",
            company_id="comp-bank-1",
            period_end=date(2026, 12, 31),
            status="not_applicable",
            value=Decimal("1.0"),
            reason="invalid with value",
            version="1.0.0",
            evidence=ev,
        )


def _metric_result_kwargs() -> dict[str, object]:
    return {
        "metric_id": "MET-005",
        "name": "Net margin",
        "company_id": "comp-test-1",
        "period_end": date(2026, 9, 30),
        "version": "1.0.0",
        "evidence": _sample_evidence(),
    }


def test_metric_result_trend_validator_rejects_inconsistent_trends() -> None:
    """M21: MetricResult trend fields must be internally consistent (value - previous)."""
    base = _metric_result_kwargs()

    # Valid trend is accepted (control case).
    valid = MetricResult(
        **base,  # type: ignore[arg-type]
        status="computed",
        value=Decimal("0.120000"),
        previous_value=Decimal("0.100000"),
        change=Decimal("0.020000"),
        direction="up",
    )
    assert valid.change == Decimal("0.020000")
    assert valid.direction == "up"

    # Flat trend (zero change) is accepted.
    flat = MetricResult(
        **base,  # type: ignore[arg-type]
        status="computed",
        value=Decimal("0.100000"),
        previous_value=Decimal("0.100000"),
        change=Decimal("0"),
        direction="flat",
    )
    assert flat.direction == "flat"

    # change != value - previous_value
    with pytest.raises(ValidationError):
        MetricResult(
            **base,  # type: ignore[arg-type]
            status="computed",
            value=Decimal("0.120000"),
            previous_value=Decimal("0.100000"),
            change=Decimal("0.050000"),
            direction="up",
        )

    # direction does not match the sign of change
    with pytest.raises(ValidationError):
        MetricResult(
            **base,  # type: ignore[arg-type]
            status="computed",
            value=Decimal("0.120000"),
            previous_value=Decimal("0.100000"),
            change=Decimal("0.020000"),
            direction="down",
        )

    # trend fields on an unavailable result
    with pytest.raises(ValidationError):
        MetricResult(
            **base,  # type: ignore[arg-type]
            status="not_applicable",
            value=None,
            reason="Altman Z-Score does not apply to financial companies.",
            previous_value=Decimal("0.100000"),
            change=Decimal("0.020000"),
            direction="up",
        )

    # change/direction without previous_value
    with pytest.raises(ValidationError):
        MetricResult(
            **base,  # type: ignore[arg-type]
            status="computed",
            value=Decimal("0.120000"),
            change=Decimal("0.020000"),
            direction="up",
        )

    # previous_value without change/direction
    with pytest.raises(ValidationError):
        MetricResult(
            **base,  # type: ignore[arg-type]
            status="computed",
            value=Decimal("0.120000"),
            previous_value=Decimal("0.100000"),
        )


def test_strict_decimal_rejects_invalid_json_decimal_string() -> None:
    """T25: StrictDecimal in JSON mode rejects a non-numeric decimal string."""
    bad_json = (
        '{"instrument_id":"i1","company_id":"c1","trade_date":"2026-12-04","currency":"USD",'
        '"open":"abc","high":"101.0","low":"99.0","close":"100.0","volume":10,"provider":"SYN"}'
    )
    with pytest.raises(ValidationError):
        PriceBar.model_validate_json(bad_json)


def test_price_bar_bounds_and_market_data_source_protocol() -> None:
    """PriceBar enforces high >= low; MarketDataSource protocol works as runtime shape."""
    with pytest.raises(ValidationError):
        PriceBar(
            instrument_id="i1",
            company_id="c1",
            trade_date=date(2026, 12, 4),
            currency="USD",
            open=Decimal("10"),
            high=Decimal("9"),
            low=Decimal("10"),
            close=Decimal("9.5"),
            volume=10,
            provider="SYN",
        )

    class StubSource:
        provider_name = "SYNTHETIC_STUB"
        licence_tier_note = "Internal-use only; do not republish raw prices."

        def fetch_daily_prices(
            self,
            symbol: str,
            market_code: str,
            start_date: date,
            end_date: date,
        ) -> list[PriceBar]:
            del symbol, market_code, start_date, end_date
            return []

        def health_check(self) -> bool:
            return True

    assert isinstance(StubSource(), MarketDataSource)
