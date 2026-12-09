"""Unit tests for M2 validation rules VAL-001..VAL-015 and seeded 100% detection (FR-3, O2)."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.contracts.canonical import (
    Company,
    FinancialStatement,
    Instrument,
    PriceBar,
)
from app.modules.m2_validation.api import validate_price_bar, validate_statement
from app.modules.m2_validation.domain.validation_engine import validate_company_bundle

pytestmark = pytest.mark.unit

REF_DATE = date(2026, 12, 1)
UTC_FILED = datetime(2026, 10, 15, 12, 0, 0, tzinfo=UTC)


def _test_company(*, fye_month: int = 9) -> Company:
    return Company(
        company_id="sec:0000000001",
        name="Test Synthetic Corp",
        sector="Technology",
        market_code="US",
        fiscal_year_end_month=fye_month,
        external_ids={"sec_cik": "0000000001", "ticker": "TEST"},
    )


def _test_instrument() -> Instrument:
    return Instrument(
        instrument_id="us:XNAS:TEST",
        company_id="sec:0000000001",
        ticker="TEST",
        exchange_mic="XNAS",
        currency="USD",
    )


def _test_statement(
    *,
    statement_id: str = "stmt-2026",
    filing_type: str = "10-K",
    period_type: str = "annual",
    period_end: date = date(2026, 9, 30),
    filed_at: datetime = UTC_FILED,
    provider: str = "SEC_EDGAR",
    currency: str = "USD",
    items: dict[str, Decimal] | None = None,
) -> FinancialStatement:
    default_items = {
        "revenue": Decimal("1000.0000"),
        "cost_of_goods_sold": Decimal("400.0000"),
        "gross_profit": Decimal("600.0000"),
        "net_income": Decimal("150.0000"),
        "total_assets": Decimal("2500.0000"),
        "current_assets": Decimal("900.0000"),
        "cash_and_equivalents": Decimal("300.0000"),
        "inventory": Decimal("200.0000"),
        "shareholders_equity": Decimal("1400.0000"),
        "operating_cash_flow": Decimal("220.0000"),
    }
    return FinancialStatement(
        statement_id=statement_id,
        company_id="sec:0000000001",
        filing_type=filing_type,  # type: ignore[arg-type]
        period_end=period_end,
        period_type=period_type,  # type: ignore[arg-type]
        currency=currency,
        provider=provider,
        filing_reference=f"accn-{statement_id}",
        filed_at=filed_at,
        items=items if items is not None else default_items,
    )


def _test_price_bar(
    *,
    trade_date: date = date(2026, 11, 20),
    provider: str = "FAKE_TEST_PROVIDER",
    currency: str = "USD",
    open_: str = "100.0000",
    high: str = "105.0000",
    low: str = "98.0000",
    close: str = "102.0000",
    volume: int = 1000,
) -> PriceBar:
    return PriceBar(
        instrument_id="us:XNAS:TEST",
        company_id="sec:0000000001",
        trade_date=trade_date,
        currency=currency,
        open=Decimal(open_),
        high=Decimal(high),
        low=Decimal(low),
        close=Decimal(close),
        volume=volume,
        provider=provider,
    )


def test_valid_company_bundle_passes_with_zero_flags() -> None:
    """VAL-001..VAL-015: Clean synthetic bundle produces zero flags and passed=True."""
    outcome = validate_company_bundle(
        company=_test_company(),
        instruments=[_test_instrument()],
        statements=[_test_statement()],
        price_bars=[_test_price_bar()],
        market_codes={"US"},
        exchange_to_market={"XNAS": "US"},
        market_currency="USD",
        reference_date=REF_DATE,
    )
    assert outcome.report.passed is True
    assert outcome.report.flags == []
    assert all(entry.is_valid for entry in outcome.record_statuses)


def test_tier1_shape_and_linkage_rules_flag_invalid_records() -> None:
    """VAL-001..VAL-004: Reject bad contract shapes, floats/NaN, and orphan market/exchange."""
    bad_company = validate_company_bundle(
        company={"company_id": "", "name": "Test", "fiscal_year_end_month": 15},
        instruments=[],
        statements=[],
        price_bars=[],
        market_codes={"US"},
        exchange_to_market={"XNAS": "US"},
        reference_date=REF_DATE,
    )
    assert "INVALID_COMPANY_SHAPE" in {f.code for f in bad_company.report.flags}

    bad_stmt = validate_statement(
        {
            "statement_id": "raw-bad",
            "company_id": "sec:0000000001",
            "filing_type": "10-K",
            "period_end": date(2026, 9, 30),
            "period_type": "annual",
            "currency": "USD",
            "provider": "SEC_EDGAR",
            "filing_reference": "accn-1",
            "filed_at": UTC_FILED,
            "items": {"revenue": 100.5},  # float forbidden
        },
        reference_date=REF_DATE,
    )
    assert bad_stmt.passed is False
    assert bad_stmt.flags[0].code == "INVALID_STATEMENT_SHAPE"

    base_dump = _test_statement().model_dump()
    base_dump["items"] = {"revenue": Decimal("NaN")}
    nan_stmt = FinancialStatement.model_construct(**base_dump)
    nan_report = validate_statement(nan_stmt, reference_date=REF_DATE)
    assert nan_report.passed is False
    assert nan_report.flags[0].code == "INVALID_STATEMENT_SHAPE"

    bad_bar = validate_price_bar(
        {
            "instrument_id": "us:XNAS:TEST",
            "company_id": "sec:0000000001",
            "trade_date": date(2026, 11, 20),
            "currency": "USD",
            "open": 10.5,
            "high": "12.0000",
            "low": "9.0000",
            "close": "11.0000",
            "volume": 10,
            "provider": "FAKE",
        },
        reference_date=REF_DATE,
    )
    assert bad_bar.passed is False
    assert bad_bar.flags[0].code == "INVALID_PRICE_BAR_SHAPE"

    orphan = validate_company_bundle(
        company=_test_company(),
        instruments=[_test_instrument()],
        statements=[_test_statement()],
        price_bars=[_test_price_bar()],
        market_codes={"PK"},
        exchange_to_market={"XNAS": "PK"},
        reference_date=REF_DATE,
    )
    assert orphan.report.passed is False
    assert "ORPHAN_CANONICAL_LINK" in {f.code for f in orphan.report.flags}


def test_tier2_business_bounds_unsigned_dates_and_staleness() -> None:
    """VAL-005..VAL-010: Price bounds, negative unsigned items, dates, staleness, form mismatch."""
    # VAL-005: constructed PriceBar bypassing validator caught by bounds rule
    bar_dump = _test_price_bar().model_dump()
    bar_dump["high"] = Decimal("95.0000")
    bar_dump["low"] = Decimal("98.0000")
    bad_bounds_bar = PriceBar.model_construct(**bar_dump)
    bounds_report = validate_price_bar(bad_bounds_bar, reference_date=REF_DATE)
    assert bounds_report.passed is False
    assert bounds_report.flags[0].code == "INVALID_PRICE_BOUNDS"

    # VAL-007: signed net_income < 0 passes; unsigned revenue < 0 fails
    loss_stmt = _test_statement(
        items={
            "revenue": Decimal("500.0000"),
            "net_income": Decimal("-25.0000"),
            "total_assets": Decimal("1000.0000"),
            "shareholders_equity": Decimal("-10.0000"),
            "operating_cash_flow": Decimal("-5.0000"),
        }
    )
    assert validate_statement(loss_stmt, reference_date=REF_DATE).passed is True

    neg_rev_stmt = _test_statement(items={"revenue": Decimal("-1.0000")})
    neg_report = validate_statement(neg_rev_stmt, reference_date=REF_DATE)
    assert neg_report.passed is False
    assert {f.code for f in neg_report.flags} == {"NEGATIVE_UNSIGNED_LINE_ITEM"}

    # VAL-008 + VAL-010: future dates, filing before period_end, period_type mismatch
    bad_dates_stmt = _test_statement(
        statement_id="stmt-bad-dates",
        filing_type="10-K",
        period_type="quarterly",
        period_end=date(2027, 1, 15),
        filed_at=datetime(2026, 12, 20, 0, 0, tzinfo=UTC),
    )
    bad_dates_bar = _test_price_bar(trade_date=date(2027, 1, 2))
    bundle = validate_company_bundle(
        company=_test_company(),
        instruments=[_test_instrument()],
        statements=[bad_dates_stmt],
        price_bars=[bad_dates_bar],
        market_codes={"US"},
        exchange_to_market={"XNAS": "US"},
        reference_date=REF_DATE,
    )
    codes = {f.code for f in bundle.report.flags}
    assert {
        "FUTURE_PERIOD_DATE",
        "FUTURE_FILING_DATE",
        "FILING_BEFORE_PERIOD_END",
        "FUTURE_PRICE_DATE",
        "FILING_PERIOD_TYPE_MISMATCH",
    }.issubset(codes)

    # VAL-006 & VAL-009: empty prices + stale filing warning (passes without errors)
    stale_stmt = _test_statement(
        statement_id="stmt-2024",
        period_end=date(2024, 9, 30),
        filed_at=datetime(2024, 10, 20, 0, 0, tzinfo=UTC),
    )
    stale_bundle = validate_company_bundle(
        company=_test_company(),
        instruments=[_test_instrument()],
        statements=[stale_stmt],
        price_bars=[],
        market_codes={"US"},
        exchange_to_market={"XNAS": "US"},
        reference_date=REF_DATE,
    )
    assert stale_bundle.report.passed is True
    assert "STALE_FILING" in {f.code for f in stale_bundle.report.flags}
    assert "MISSING_PRICE_DATA" in {f.code for f in stale_bundle.report.flags}


def test_tier3_consistency_duplicates_and_mis_scaling() -> None:
    """VAL-011..VAL-015: Arithmetic, OHLC envelope, currencies, D3 duplicates, D4 1000x scaling."""
    # VAL-011 & VAL-012: FYE mismatch (warning) + arithmetic inconsistencies (errors)
    bad_arith = _test_statement(
        statement_id="stmt-arith",
        period_end=date(2026, 12, 31),  # company FYE is 9
        filed_at=datetime(2027, 1, 10, tzinfo=UTC),
        items={
            "revenue": Decimal("1000.0000"),
            "cost_of_goods_sold": Decimal("400.0000"),
            "gross_profit": Decimal("500.0000"),  # expects 600
            "total_assets": Decimal("800.0000"),
            "current_assets": Decimal("900.0000"),  # exceeds total_assets
            "cash_and_equivalents": Decimal("950.0000"),  # exceeds current_assets
            "inventory": Decimal("910.0000"),  # exceeds current_assets
        },
    )
    arith_report = validate_statement(
        bad_arith,
        company=_test_company(fye_month=9),
        market_currency="USD",
        reference_date=date(2027, 2, 1),
    )
    assert arith_report.passed is False
    assert "FISCAL_YEAR_END_MISMATCH" in {f.code for f in arith_report.flags}
    assert {f.code for f in arith_report.flags if f.severity == "error"} == {
        "STATEMENT_TOTAL_INCONSISTENCY"
    }

    # VAL-013: OHLC envelope violation (open > high) + price currency mismatch
    bad_ohlc = _test_price_bar(open_="110.0000", high="105.0000", low="98.0000", close="102.0000")
    bad_curr = _test_price_bar(trade_date=date(2026, 11, 21), currency="EUR")
    bundle_bar = validate_company_bundle(
        company=_test_company(),
        instruments=[_test_instrument()],
        statements=[_test_statement()],
        price_bars=[bad_ohlc, bad_curr],
        market_codes={"US"},
        exchange_to_market={"XNAS": "US"},
        market_currency="USD",
        reference_date=REF_DATE,
    )
    bar_codes = {f.code for f in bundle_bar.report.flags}
    assert "OHLC_ENVELOPE_VIOLATION" in bar_codes
    assert "PRICE_CURRENCY_MISMATCH" in bar_codes

    # VAL-014 (D3): Duplicate statement across providers & duplicate price bar (first stays valid)
    stmt_first = _test_statement(statement_id="stmt-orig", provider="SEC_EDGAR")
    stmt_dup = _test_statement(statement_id="stmt-dup", provider="ALT_PROVIDER")
    bar_first = _test_price_bar(provider="PROV_A")
    bar_dup = _test_price_bar(provider="PROV_B")
    dup_bundle = validate_company_bundle(
        company=_test_company(),
        instruments=[_test_instrument()],
        statements=[stmt_first, stmt_dup],
        price_bars=[bar_first, bar_dup],
        market_codes={"US"},
        exchange_to_market={"XNAS": "US"},
        statement_record_ids={0: "stmt-orig", 1: "stmt-dup"},
        price_bar_record_ids={0: "bar-orig", 1: "bar-dup"},
        reference_date=REF_DATE,
    )
    assert dup_bundle.report.passed is False
    status_map = {(e.record_type, e.record_id): e.is_valid for e in dup_bundle.record_statuses}
    assert status_map[("statement", "stmt-orig")] is True
    assert status_map[("statement", "stmt-dup")] is False
    assert status_map[("price_bar", "bar-orig")] is True
    assert status_map[("price_bar", "bar-dup")] is False

    # VAL-015 (D4): Normal 1.2x growth passes; 1,000x scaled filing is flagged
    s2024 = _test_statement(
        statement_id="stmt-2024",
        period_end=date(2024, 9, 30),
        filed_at=datetime(2024, 10, 15, tzinfo=UTC),
        items={"revenue": Decimal("800.0000"), "total_assets": Decimal("2000.0000")},
    )
    s2025 = _test_statement(
        statement_id="stmt-2025",
        period_end=date(2025, 9, 30),
        filed_at=datetime(2025, 10, 15, tzinfo=UTC),
        items={"revenue": Decimal("960.0000"), "total_assets": Decimal("2300.0000")},
    )
    s2026_scaled = _test_statement(
        statement_id="stmt-2026-scaled",
        period_end=date(2026, 9, 30),
        filed_at=datetime(2026, 10, 15, tzinfo=UTC),
        items={"revenue": Decimal("1150000.0000"), "total_assets": Decimal("2600000.0000")},
    )
    scaled_bundle = validate_company_bundle(
        company=_test_company(),
        instruments=[_test_instrument()],
        statements=[s2024, s2025, s2026_scaled],
        price_bars=[_test_price_bar()],
        market_codes={"US"},
        exchange_to_market={"XNAS": "US"},
        statement_record_ids={0: "stmt-2024", 1: "stmt-2025", 2: "stmt-2026-scaled"},
        reference_date=REF_DATE,
    )
    assert scaled_bundle.report.passed is False
    assert "SUSPECTED_SCALE_ERROR" in {f.code for f in scaled_bundle.report.flags}
    scale_status = {
        e.record_id: e.is_valid
        for e in scaled_bundle.record_statuses
        if e.record_type == "statement"
    }
    assert scale_status == {
        "stmt-2024": True,
        "stmt-2025": True,
        "stmt-2026-scaled": False,
    }


def test_seeded_invalid_records_achieve_100_percent_detection() -> None:
    """O2 acceptance target: 100% of seeded invalid, duplicate, and mis-scaled rows flagged."""
    baseline_2024 = _test_statement(
        statement_id="seed-valid-2024",
        period_end=date(2024, 9, 30),
        filed_at=datetime(2024, 10, 15, tzinfo=UTC),
    )
    baseline_2025 = _test_statement(
        statement_id="seed-valid-2025",
        period_end=date(2025, 9, 30),
        filed_at=datetime(2025, 10, 15, tzinfo=UTC),
    )
    baseline_2026 = _test_statement(
        statement_id="seed-valid-2026",
        period_end=date(2026, 9, 30),
        filed_at=datetime(2026, 10, 15, tzinfo=UTC),
    )
    baseline_bar = _test_price_bar(trade_date=date(2026, 11, 19))

    seeded_invalid_statements: list[tuple[str, FinancialStatement | dict[str, object]]] = [
        (
            "seed-bad-shape",
            {
                "statement_id": "seed-bad-shape",
                "company_id": "sec:0000000001",
                "filing_type": "10-K",
                "period_end": date(2023, 9, 30),
                "period_type": "annual",
                "currency": "USD",
                "provider": "SEC_EDGAR",
                "filing_reference": "accn-bad-shape",
                "filed_at": UTC_FILED,
                "items": {"revenue": 123.45},
            },
        ),
        (
            "seed-neg-revenue",
            _test_statement(
                statement_id="seed-neg-revenue",
                period_end=date(2022, 9, 30),
                filed_at=datetime(2022, 10, 15, tzinfo=UTC),
                items={"revenue": Decimal("-50.0000")},
            ),
        ),
        (
            "seed-future-date",
            _test_statement(
                statement_id="seed-future-date",
                period_end=date(2027, 9, 30),
                filed_at=datetime(2027, 10, 15, tzinfo=UTC),
            ),
        ),
        (
            "seed-arith-error",
            _test_statement(
                statement_id="seed-arith-error",
                period_end=date(2021, 9, 30),
                filed_at=datetime(2021, 10, 15, tzinfo=UTC),
                items={
                    "revenue": Decimal("1000.0000"),
                    "cost_of_goods_sold": Decimal("400.0000"),
                    "gross_profit": Decimal("999.0000"),
                },
            ),
        ),
        (
            "seed-duplicate-2026",
            _test_statement(
                statement_id="seed-duplicate-2026",
                period_end=date(2026, 9, 30),
                filed_at=UTC_FILED,
                provider="SECOND_PROVIDER",
            ),
        ),
        (
            "seed-mis-scaled-2020",
            _test_statement(
                statement_id="seed-mis-scaled-2020",
                period_end=date(2020, 9, 30),
                filed_at=datetime(2020, 10, 15, tzinfo=UTC),
                items={
                    "revenue": Decimal("1000000.0000"),
                    "total_assets": Decimal("2500000.0000"),
                },
            ),
        ),
    ]
    seeded_invalid_bars: list[tuple[str, PriceBar | dict[str, object]]] = [
        (
            "seed-bad-bar-ohlc",
            _test_price_bar(
                trade_date=date(2026, 11, 20),
                open_="120.0000",
                high="105.0000",
                low="98.0000",
                close="102.0000",
            ),
        ),
        (
            "seed-duplicate-bar",
            _test_price_bar(trade_date=date(2026, 11, 19), provider="SECOND_PROVIDER"),
        ),
    ]

    all_statements = [
        baseline_2024,
        baseline_2025,
        baseline_2026,
        *[item for _, item in seeded_invalid_statements],
    ]
    stmt_id_map = {
        0: "seed-valid-2024",
        1: "seed-valid-2025",
        2: "seed-valid-2026",
        **{idx + 3: rec_id for idx, (rec_id, _) in enumerate(seeded_invalid_statements)},
    }
    all_bars = [baseline_bar, *[item for _, item in seeded_invalid_bars]]
    bar_id_map = {
        0: "seed-valid-bar",
        **{idx + 1: rec_id for idx, (rec_id, _) in enumerate(seeded_invalid_bars)},
    }

    outcome = validate_company_bundle(
        company=_test_company(),
        instruments=[_test_instrument()],
        statements=all_statements,
        price_bars=all_bars,
        market_codes={"US"},
        exchange_to_market={"XNAS": "US"},
        market_currency="USD",
        statement_record_ids=stmt_id_map,
        price_bar_record_ids=bar_id_map,
        reference_date=REF_DATE,
    )

    assert outcome.report.passed is False
    status_by_id = {entry.record_id: entry.is_valid for entry in outcome.record_statuses}

    # All baseline valid records remain valid
    assert status_by_id["seed-valid-2024"] is True
    assert status_by_id["seed-valid-2025"] is True
    assert status_by_id["seed-valid-2026"] is True
    assert status_by_id["seed-valid-bar"] is True

    # 100% of seeded invalid records flagged (8 / 8)
    seeded_ids = [rec_id for rec_id, _ in seeded_invalid_statements] + [
        rec_id for rec_id, _ in seeded_invalid_bars
    ]
    flagged_count = sum(1 for rec_id in seeded_ids if status_by_id[rec_id] is False)
    assert flagged_count == len(seeded_ids) == 8


def test_val_015_pair_branch_baseline_floor() -> None:
    """VAL-015 G1: a tiny-baseline pair ($1 -> $5,000) does not flag; a material pair does."""
    tiny_first = _test_statement(
        statement_id="stmt-tiny-2024",
        period_end=date(2024, 9, 30),
        filed_at=datetime(2024, 10, 15, tzinfo=UTC),
        items={"revenue": Decimal("1.0000")},
    )
    tiny_second = _test_statement(
        statement_id="stmt-tiny-2025",
        period_end=date(2025, 9, 30),
        filed_at=datetime(2025, 10, 15, tzinfo=UTC),
        items={"revenue": Decimal("5000.0000")},
    )
    tiny_bundle = validate_company_bundle(
        company=_test_company(),
        instruments=[_test_instrument()],
        statements=[tiny_first, tiny_second],
        price_bars=[_test_price_bar()],
        market_codes={"US"},
        exchange_to_market={"XNAS": "US"},
        statement_record_ids={0: "stmt-tiny-2024", 1: "stmt-tiny-2025"},
        reference_date=REF_DATE,
    )
    assert "SUSPECTED_SCALE_ERROR" not in {f.code for f in tiny_bundle.report.flags}

    material_first = _test_statement(
        statement_id="stmt-mat-2024",
        period_end=date(2024, 9, 30),
        filed_at=datetime(2024, 10, 15, tzinfo=UTC),
        items={"revenue": Decimal("2000.0000")},
    )
    material_second = _test_statement(
        statement_id="stmt-mat-2025",
        period_end=date(2025, 9, 30),
        filed_at=datetime(2025, 10, 15, tzinfo=UTC),
        items={"revenue": Decimal("2000000.0000")},
    )
    material_bundle = validate_company_bundle(
        company=_test_company(),
        instruments=[_test_instrument()],
        statements=[material_first, material_second],
        price_bars=[_test_price_bar()],
        market_codes={"US"},
        exchange_to_market={"XNAS": "US"},
        statement_record_ids={0: "stmt-mat-2024", 1: "stmt-mat-2025"},
        reference_date=REF_DATE,
    )
    assert "SUSPECTED_SCALE_ERROR" in {f.code for f in material_bundle.report.flags}


def test_val_012_one_dollar_rounding_tolerance() -> None:
    """VAL-012 G2: a $1 gross-profit rounding difference passes; a $2 difference flags."""
    rounded = _test_statement(
        statement_id="stmt-rounded",
        items={
            "revenue": Decimal("1000.0000"),
            "cost_of_goods_sold": Decimal("400.0000"),
            "gross_profit": Decimal("599.0000"),
        },
    )
    rounded_report = validate_statement(
        rounded,
        company=_test_company(fye_month=9),
        market_currency="USD",
        reference_date=date(2027, 2, 1),
    )
    assert "STATEMENT_TOTAL_INCONSISTENCY" not in {f.code for f in rounded_report.flags}

    mismatched = _test_statement(
        statement_id="stmt-mismatch",
        items={
            "revenue": Decimal("1000.0000"),
            "cost_of_goods_sold": Decimal("400.0000"),
            "gross_profit": Decimal("598.0000"),
        },
    )
    mismatch_report = validate_statement(
        mismatched,
        company=_test_company(fye_month=9),
        market_currency="USD",
        reference_date=date(2027, 2, 1),
    )
    assert "STATEMENT_TOTAL_INCONSISTENCY" in {f.code for f in mismatch_report.flags}
