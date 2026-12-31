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
from app.contracts.report import CompanyReport
from app.modules.m3_analysis.domain.engine import calculate_company_metrics
from app.modules.m6_evidence.domain.export_bundle import build_evidence_bundle
from app.modules.m6_evidence.domain.export_csv import CSV_COLUMNS, _safe_cell, bundle_to_csv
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
        company=company,
        statements=statements,
    )
    return build_evidence_bundle(report, exported_at=EXPORTED_AT)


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
    # Field-name tokens: the report "ownership" section (a data
    # section, not a user) must not false-positive this check.
    for forbidden in ("user_id", '"owner"', "owner_id", "email", "password", "session"):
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


def test_safe_cell_neutralises_formula_starters() -> None:
    """AUD-034: every formula starter, incl. '-', is forced to text."""
    for payload in (
        "=1+1",
        "+1+1",
        "-1+1",
        "-2+3+cmd|' /C calc'!A0",
        "@SUM(A1:A10)",
        "|calc",
        "%1+1",
        "\t=1+1",
        "\r=1+1",
        "  =1+1",
        " -1+1",
        "- 1",
        "--1",
        "-",
    ):
        assert _safe_cell(payload) == "'" + payload, payload


def test_safe_cell_preserves_plain_numbers() -> None:
    """AUD-034: plain negative figures/inputs stay numeric, byte-exact."""
    for number in ("-1000", "-0.12", "-.5", "-1.", "-1.5e-3", "0", "1000", "0.12"):
        assert _safe_cell(number) == number
    assert _safe_cell("") == ""
    assert _safe_cell("revenue") == "revenue"
    assert _safe_cell("2024-09-30") == "2024-09-30"
    assert _safe_cell("withheld") == "withheld"


def test_csv_neutralises_every_text_cell() -> None:
    """AUD-034: injection is escaped in all columns, not just name/formula."""
    bundle = _bundle()
    metric = bundle.metrics[0]
    poisoned_input = metric.inputs[0].model_copy(
        update={
            "name": "=input_name",
            "value": "-1+1",
            "source_filing": "@filing",
            "provider": "+provider",
            "source_concept": "-concept",
        }
    )
    negative_input = metric.inputs[0].model_copy(update={"name": "net_income", "value": "-120"})
    poisoned_metric = metric.model_copy(
        update={
            "name": "-metric",
            "value": "-0.12",
            "unit": "=unit",
            "formula": "=formula",
            "formula_version": "@version",
            "inputs": [poisoned_input, negative_input],
        }
    )
    finding = bundle.findings[0]
    poisoned_finding = finding.model_copy(
        update={
            "name": "=finding",
            "threshold_version": "-threshold",
            "inputs": [finding.inputs[0].model_copy(update={"value": "=finding_input"})]
            if finding.inputs
            else [],
        }
    )
    poisoned = bundle.model_copy(
        update={"metrics": [poisoned_metric], "findings": [poisoned_finding]}
    )
    rows = list(csv.DictReader(io.StringIO(bundle_to_csv(poisoned))))
    metric_rows = [r for r in rows if r["section"] == "metric"]
    assert metric_rows[0]["name"] == "'-metric"
    assert metric_rows[0]["value"] == "-0.12"  # plain negative preserved
    assert metric_rows[0]["unit"] == "'=unit"
    assert metric_rows[0]["formula"] == "'=formula"
    assert metric_rows[0]["version"] == "'@version"
    assert metric_rows[0]["input_name"] == "'=input_name"
    assert metric_rows[0]["input_value"] == "'-1+1"
    assert metric_rows[0]["source_filing"] == "'@filing"
    assert metric_rows[0]["provider"] == "'+provider"
    assert metric_rows[0]["source_concept"] == "'-concept"
    assert metric_rows[1]["input_value"] == "-120"  # plain negative preserved
    finding_rows = [r for r in rows if r["section"] == "finding"]
    assert finding_rows[0]["name"] == "'=finding"
    assert finding_rows[0]["threshold_version"] == "'-threshold"
    if finding.inputs:
        assert finding_rows[0]["input_value"] == "'=finding_input"


def _report_and_statements() -> tuple[CompanyReport, list[FinancialStatement]]:
    """The synthetic report snapshot plus the statements it was built from."""
    company = _company()
    statements = _statements()
    metrics = calculate_company_metrics(company, statements, [])
    report = build_report(
        report_id="report-test-1",
        company_id="comp-test",
        created_at=datetime(2024, 10, 15, 12, 0, tzinfo=UTC),
        metrics=metrics,
        findings=[make_finding()],
        comparison=make_comparison(),
        data_quality=make_data_quality_report(),
        company=company,
        statements=statements,
    )
    return report, statements


def test_prior2_comes_from_snapshot_not_restated_live_statements() -> None:
    """AUD-023: a live M2 restatement cannot change exported prior2 inputs."""
    report, statements = _report_and_statements()
    clean = build_evidence_bundle(report, exported_at=EXPORTED_AT)
    piotroski = next(
        m for m in clean.metrics if m.metric_id == "MET-024" and m.period_end.year == 2024
    )
    prior2_revenue = next(i for i in piotroski.inputs if i.name == "revenue" and i.role == "prior2")
    assert prior2_revenue.value == "850"
    assert prior2_revenue.period_end == date(2022, 9, 30)
    assert prior2_revenue.source_filing == "accn-test-2022"
    # RM-08: filed date is frozen in the snapshot.
    assert prior2_revenue.filed_at == datetime(2022, 10, 15, tzinfo=UTC)
    assert prior2_revenue.provenance_state == "known"
    assert clean.provenance_state == "known"
    assert clean.integrity_hash

    # Zero live join: export takes no live statements, so a restated
    # live row cannot even be presented to it.
    exported = build_evidence_bundle(report, exported_at=EXPORTED_AT)
    piotroski_after = next(
        m for m in exported.metrics if m.metric_id == "MET-024" and m.period_end.year == 2024
    )
    prior2_after = [i for i in piotroski_after.inputs if i.role == "prior2"]
    assert {i.name: i.value for i in prior2_after} == {
        i.name: i.value for i in piotroski.inputs if i.role == "prior2"
    }
    assert all(i.name != "restated_only" for i in piotroski_after.inputs)
    # Current/prior frozen sets are likewise closed to live-only names.
    margin_after = next(
        m for m in exported.metrics if m.metric_id == "MET-005" and m.period_end.year == 2022
    )
    assert all(i.name != "restated_only" for i in margin_after.inputs)
    current_revenue = next(
        i for i in margin_after.inputs if i.name == "revenue" and i.role == "current"
    )
    assert current_revenue.value == "850"


def test_legacy_snapshot_without_frozen_provenance_is_explicit_unknown() -> None:
    """AUD-023/RM-08: legacy snapshots never backfill from live rows."""
    report, _statements_unused = _report_and_statements()
    stripped_results = [
        row.model_copy(
            update={
                "evidence": row.evidence.model_copy(
                    update={
                        "inputs": {
                            key: value
                            for key, value in row.evidence.inputs.items()
                            if key != "prior_period_end"
                        }
                    }
                )
            }
        )
        for row in report.metrics.results
    ]
    legacy_report = report.model_copy(
        update={
            "metrics": report.metrics.model_copy(update={"results": stripped_results}),
            "provenance": None,
            "company_name": "",
            "sector": "",
            "market_code": "",
        }
    )
    bundle = build_evidence_bundle(legacy_report, exported_at=EXPORTED_AT)
    assert bundle.provenance_state == "unknown"
    assert "explicitly unknown" in bundle.provenance_unknown_reason
    assert bundle.validation.statements == []
    assert bundle.company.name == "unknown"
    piotroski = next(
        m for m in bundle.metrics if m.metric_id == "MET-024" and m.period_end.year == 2024
    )
    # No frozen chain + no live fallback: no prior2 inputs are invented.
    assert [i for i in piotroski.inputs if i.role == "prior2"] == []
    assert all(i.filed_at is None for i in piotroski.inputs)
    assert all(i.provenance_state == "unknown" for i in piotroski.inputs if i.role != "price")
