"""Unit tests for the evidence bundle export + recompute script (T7).

All data is synthetic TEST data: one made-up company, catalogue example
inputs, and a distinctive synthetic close that must never appear in an
export (D99 non-display).
"""

import csv
import importlib.util
import io
import json
import sys
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from types import ModuleType

import pytest

from app.contracts.canonical import Company, FinancialStatement, PriceBar
from app.contracts.export_bundle import EvidenceBundle
from app.modules.m3_analysis.domain.engine import calculate_company_metrics
from app.modules.m6_evidence.domain.export_bundle import build_evidence_bundle
from app.modules.m6_evidence.domain.export_csv import CSV_COLUMNS, bundle_to_csv
from app.modules.m6_evidence.domain.report_builder import build_report
from tests.unit.m3_analysis.example_inputs import (
    EXAMPLE_CURRENT,
    EXAMPLE_PRIOR,
    EXAMPLE_PRIOR2,
)
from tests.unit.m6_evidence.example_inputs import (
    make_comparison,
    make_data_quality_report,
    make_finding,
)

pytestmark = pytest.mark.unit

SYNTHETIC_CLOSE = Decimal("987.65")
EXPORTED_AT = datetime(2026, 12, 13, 2, 0, tzinfo=UTC)


def _company() -> Company:
    return Company(
        company_id="comp-test",
        name="Test Synthetic Corp",
        sector="Technology",
        market_code="US",
        fiscal_year_end_month=9,
    )


def _statements() -> list[FinancialStatement]:
    periods = [
        (date(2022, 9, 30), EXAMPLE_PRIOR2, "accn-test-2022"),
        (date(2023, 9, 30), EXAMPLE_PRIOR, "accn-test-2023"),
        (date(2024, 9, 30), EXAMPLE_CURRENT, "accn-test-2024"),
    ]
    return [
        FinancialStatement(
            statement_id=f"stmt-{period_end.year}",
            company_id="comp-test",
            filing_type="10-K",
            period_end=period_end,
            period_type="annual",
            currency="USD",
            provider="SEC_EDGAR",
            filing_reference=reference,
            filed_at=datetime(period_end.year, 10, 15, tzinfo=UTC),
            items=dict(items),
            item_sources={"revenue": "us-gaap:Revenues"},
        )
        for period_end, items, reference in periods
    ]


def _bundle() -> EvidenceBundle:
    company = _company()
    statements = _statements()
    bars = [
        PriceBar(
            instrument_id="us:XNAS:TEST",
            company_id="comp-test",
            trade_date=date(2024, 9, 27),
            currency="USD",
            open=SYNTHETIC_CLOSE,
            high=SYNTHETIC_CLOSE,
            low=SYNTHETIC_CLOSE,
            close=SYNTHETIC_CLOSE,
            volume=1000,
            provider="synthetic_test_provider",
            adjustment="unadjusted",
            retrieved_at=datetime(2024, 9, 28, tzinfo=UTC),
            symbol="TEST",
            exchange_mic="XNAS",
            market_code="US",
        )
    ]
    metrics = calculate_company_metrics(company, statements, bars)
    report = build_report(
        report_id="report-test-1",
        company_id="comp-test",
        created_at=datetime(2024, 10, 15, 12, 0, tzinfo=UTC),
        metrics=metrics,
        findings=[make_finding()],
        comparison=make_comparison(),
        data_quality=make_data_quality_report(),
    )
    return build_evidence_bundle(report, company, statements, exported_at=EXPORTED_AT)


def _recompute_module() -> ModuleType:
    script = Path(__file__).resolve().parents[4] / "scripts" / "recompute_from_bundle.py"
    spec = importlib.util.spec_from_file_location("recompute_from_bundle", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_bundle_carries_figures_formulas_inputs_and_provenance() -> None:
    """Figures, formula ids/versions, filing/period/filed-date inputs, findings."""
    bundle = _bundle()
    assert bundle.report_id == "report-test-1"
    assert bundle.snapshot_id == "report-test-1"
    assert bundle.company.sector == "Technology"
    assert len(bundle.metrics) == 26 * 3
    margin = next(
        m for m in bundle.metrics if m.metric_id == "MET-005" and m.period_end.year == 2024
    )
    assert margin.value == "0.12"
    assert margin.formula == "Net income / Revenue"
    assert margin.formula_version == "1.1.0"
    revenue = next(i for i in margin.inputs if i.name == "revenue" and i.role == "current")
    assert revenue.value == "1000"
    assert revenue.source_filing == "accn-test-2024"
    assert revenue.period_end == date(2024, 9, 30)
    assert revenue.filed_at == datetime(2024, 10, 15, tzinfo=UTC)
    assert revenue.provider == "SEC_EDGAR"
    assert revenue.source_concept == "us-gaap:Revenues"
    prior_revenue = next(i for i in margin.inputs if i.name == "revenue" and i.role == "prior")
    assert prior_revenue.value == "900"
    assert prior_revenue.source_filing == "accn-test-2023"
    # Piotroski prior2 inputs ride along so the bundle recomputes alone.
    piotroski = next(
        m for m in bundle.metrics if m.metric_id == "MET-024" and m.period_end.year == 2024
    )
    assert piotroski.status == "computed"
    assert any(i.role == "prior2" for i in piotroski.inputs)
    finding = bundle.findings[0]
    assert finding.rule_id == "RULE-001"
    assert finding.threshold_version == "1.0.0"
    assert bundle.validation.data_quality is not None
    assert bundle.validation.data_quality.passed is True
    assert [s.filing_reference for s in bundle.validation.statements] == [
        "accn-test-2022",
        "accn-test-2023",
        "accn-test-2024",
    ]
    assert bundle.peers is not None
    assert "educational_only_no_advice" in bundle.notices


def test_bundle_never_contains_the_raw_close() -> None:
    """D99: calculated price figures + labelling only, close withheld."""
    bundle = _bundle()
    payload = bundle.model_dump_json()
    assert str(SYNTHETIC_CLOSE) not in payload
    assert "987650" not in payload
    pe = next(m for m in bundle.metrics if m.metric_id == "MET-020" and m.period_end.year == 2024)
    assert pe.status == "computed"
    assert pe.price_provenance is not None
    assert pe.price_provenance.provider == "synthetic_test_provider"
    assert pe.price_provenance.trade_date == date(2024, 9, 27)
    price_inputs = [i for i in pe.inputs if i.name == "share_price"]
    assert [i.value for i in price_inputs] == ["withheld"]
    csv_text = bundle_to_csv(bundle)
    assert str(SYNTHETIC_CLOSE) not in csv_text


def test_bundle_contains_no_user_data() -> None:
    """No user id/email/owner field anywhere in the export."""
    payload = _bundle().model_dump_json().lower()
    for forbidden in ("user_id", "owner", "email", "password", "session"):
        assert forbidden not in payload


def test_csv_is_flat_with_header_and_input_rows() -> None:
    """CSV: one row per input, formula/version/threshold columns present."""
    rows = list(csv.DictReader(io.StringIO(bundle_to_csv(_bundle()))))
    assert tuple(rows[0].keys()) == CSV_COLUMNS
    margin_rows = [r for r in rows if r["id"] == "MET-005" and r["period_end"] == "2024-09-30"]
    assert margin_rows
    assert all(r["value"] == "0.12" for r in margin_rows)
    assert all(r["version"] == "1.1.0" for r in margin_rows)
    revenue_row = next(
        r for r in margin_rows if r["input_name"] == "revenue" and r["input_role"] == "current"
    )
    assert revenue_row["input_value"] == "1000"
    assert revenue_row["source_filing"] == "accn-test-2024"
    assert revenue_row["filed_at"].startswith("2024-10-15")
    finding_rows = [r for r in rows if r["section"] == "finding"]
    assert finding_rows
    assert all(r["threshold_version"] == "1.0.0" for r in finding_rows)


def test_recompute_clean_bundle_has_no_mismatches() -> None:
    """Every non-price metric recomputes; price metrics are labelled, not passed."""
    module = _recompute_module()
    rows = module.check_bundle(_bundle())
    assert rows
    assert [r for r in rows if r["verdict"] == "mismatch"] == []
    withheld = [r for r in rows if r["verdict"] == "not_recomputable_withheld_close"]
    assert {r["metric_id"] for r in withheld} == {
        "MET-020",
        "MET-021",
        "MET-022",
        "MET-023",
        "MET-025",
    }
    assert all(r["period_end"] == "2024-09-30" for r in withheld)


def test_recompute_flags_a_tampered_value(tmp_path: Path) -> None:
    """Tampering with an exported figure is flagged, exit code 1."""
    module = _recompute_module()
    data = json.loads(_bundle().model_dump_json())
    target = next(
        m
        for m in data["metrics"]
        if m["metric_id"] == "MET-005" and m["period_end"] == "2024-09-30"
    )
    target["value"] = "0.99"
    target["evidence"]["result"] = "0.99"
    tampered = EvidenceBundle.model_validate_json(json.dumps(data))
    rows = module.check_bundle(tampered)
    flagged = [r for r in rows if r["verdict"] == "mismatch"]
    assert [r["figure_id"] for r in flagged] == ["metric:MET-005:2024-09-30"]
    path = tmp_path / "tampered-bundle.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert module.main([str(path)]) == 1


def test_recompute_flags_a_tampered_input() -> None:
    """Tampering with an input breaks recomputation and is flagged."""
    module = _recompute_module()
    data = json.loads(_bundle().model_dump_json())
    target = next(
        m
        for m in data["metrics"]
        if m["metric_id"] == "MET-005" and m["period_end"] == "2024-09-30"
    )
    revenue = next(i for i in target["inputs"] if i["name"] == "revenue" and i["role"] == "current")
    revenue["value"] = "2000"
    tampered = EvidenceBundle.model_validate_json(json.dumps(data))
    rows = module.check_bundle(tampered)
    assert any(
        r["figure_id"] == "metric:MET-005:2024-09-30" and r["verdict"] == "mismatch" for r in rows
    )


def test_recompute_flags_missing_price_labelling_and_leaked_close() -> None:
    """Price figure without labelling, or a numeric close, is a mismatch."""
    module = _recompute_module()
    data = json.loads(_bundle().model_dump_json())
    pe = next(
        m
        for m in data["metrics"]
        if m["metric_id"] == "MET-020" and m["period_end"] == "2024-09-30"
    )
    pe["price_provenance"] = None
    rows = module.check_bundle(EvidenceBundle.model_validate_json(json.dumps(data)))
    assert any(
        r["figure_id"] == "metric:MET-020:2024-09-30" and r["verdict"] == "mismatch" for r in rows
    )
    # The contract itself refuses a numeric share_price input.
    pe["price_provenance"] = {
        "provider": "synthetic_test_provider",
        "trade_date": "2024-09-27",
    }
    price_input = next(i for i in pe["inputs"] if i["name"] == "share_price")
    price_input["value"] = "987.65"
    with pytest.raises(ValueError, match="withheld"):
        EvidenceBundle.model_validate_json(json.dumps(data))


def test_recompute_cli_clean_bundle_exit_zero(tmp_path: Path) -> None:
    """The CLI accepts a clean bundle file and exits 0."""
    module = _recompute_module()
    path = tmp_path / "bundle.json"
    path.write_text(_bundle().model_dump_json(indent=2), encoding="utf-8")
    assert module.main([str(path)]) == 0
    assert module.main([str(tmp_path / "missing.json")]) == 2
