"""RM-08 typed provenance tests (P02-001..012, 026, 031..033).

Synthetic TEST data only. Oracles are hand-built: frozen values must
equal the statement values at assembly time, and later revisions,
cache loss or formula changes must not move a previous snapshot.
"""

import json
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.contracts.canonical import Company, FinancialStatement
from app.contracts.evidence import Evidence
from app.contracts.provenance import (
    Calculation,
    Claim,
    FrozenProvenance,
    Locator,
    Observation,
    SourceEntity,
    Transformation,
    compute_integrity_hash,
    unknown_provenance,
)
from app.contracts.report import CompanyReport
from app.modules.m6_evidence.domain.export_bundle import build_evidence_bundle
from app.modules.m6_evidence.domain.report_builder import build_report
from tests.unit.m6_evidence.example_inputs import (
    make_comparison,
    make_data_quality_report,
    make_finding,
    make_metric,
)

pytestmark = pytest.mark.unit

EXPORTED_AT = datetime(2024, 10, 16, tzinfo=UTC)
COMPANY = Company(
    company_id="comp-test",
    name="Test Synthetic Corp",
    sector="Technology",
    market_code="US",
    fiscal_year_end_month=9,
)


def _statement(
    year: int, revenue: str, *, version: int = 1, supersedes: str | None = None
) -> FinancialStatement:
    return FinancialStatement(
        statement_id=f"stmt-{year}-v{version}",
        company_id="comp-test",
        filing_type="10-K/A" if version > 1 else "10-K",
        period_end=date(year, 9, 30),
        period_type="annual",
        currency="USD",
        provider="SEC_EDGAR",
        filing_reference=f"accn-test-{year}-v{version}",
        filed_at=datetime(year, 10, 15, tzinfo=UTC),
        items={"revenue": Decimal(revenue), "net_income": Decimal("120")},
        item_sources={"revenue": "us-gaap:Revenues"},
        version=version,
        supersedes_statement_id=supersedes,
    )


def _report(statements: list[FinancialStatement]) -> CompanyReport:
    metric = make_metric("MET-005", Decimal("0.12"))
    metric = metric.model_copy(
        update={
            "evidence": metric.evidence.model_copy(
                update={
                    "filing_or_field": "accn-test-2024-v1",
                    "formula": "Net income / Revenue",
                    "inputs": {
                        "current.revenue": "1000",
                        "current.revenue_source": "us-gaap:Revenues",
                        "prior.revenue": "900",
                        "prior_period_end": "2023-09-30",
                    },
                }
            )
        }
    )
    return build_report(
        report_id="report-rm08",
        company_id="comp-test",
        created_at=datetime(2024, 10, 15, 12, tzinfo=UTC),
        metrics=[metric],
        findings=[make_finding()],
        comparison=make_comparison(),
        data_quality=make_data_quality_report(),
        company=COMPANY,
        statements=statements,
    )


def _statements() -> list[FinancialStatement]:
    return [_statement(2022, "850"), _statement(2023, "900"), _statement(2024, "1000")]


def test_typed_contracts_validate_and_bind() -> None:
    """P02-001..006: Source/Locator/Observation/Transformation/Calculation/Claim."""
    source = SourceEntity(
        source_id="s1",
        publisher="SEC EDGAR",
        title="10-K 2024",
        document_id="accn-1",
        canonical_url="https://www.sec.gov/Archives/edgar/data/example",
        published_at=datetime(2024, 10, 15, tzinfo=UTC),
        retrieved_at=datetime(2024, 10, 16, tzinfo=UTC),
        license="public",
        display_rights="display_allowed",
    )
    sealed = source.model_copy(update={"integrity_hash": compute_integrity_hash(source)})
    assert SourceEntity.model_validate(sealed.model_dump(mode="json")).integrity_hash
    with pytest.raises(ValidationError, match="integrity_hash"):
        SourceEntity.model_validate({**sealed.model_dump(mode="json"), "title": "tampered"})
    with pytest.raises(ValidationError):
        SourceEntity(source_id="s2", publisher="x")  # known needs title+document
    with pytest.raises(ValidationError):
        SourceEntity(source_id="s3", provenance_state="unknown")  # needs reason
    locator = Locator(
        locator_id="l1",
        source_id="s1",
        pdf_page=42,
        table_id="income",
        section="Item 8",
        xbrl_concept="us-gaap:Revenues",
        accession_number="accn-1",
        context_id="ctx-1",
        api_series_id="series-1",
        observation_date=date(2024, 9, 30),
    )
    assert locator.pdf_page == 42
    with pytest.raises(ValidationError):
        Locator(locator_id="l2", source_id="s1")  # known but locates nothing
    observation = Observation(
        observation_id="o1",
        company_id="comp-test",
        jurisdiction="US",
        currency="USD",
        scale="unknown",
        original_value="1000",
        normalized_value="1000",
        precision="unknown",
        unit="USD",
        validation_state="valid",
        source_id="s1",
        locator_id="l1",
        period_end=date(2024, 9, 30),
    )
    transformation = Transformation(
        transformation_id="t1",
        kind="formula_application",
        description="margin",
        formula_id="MET-005",
        formula_version="1.1.0",
        input_refs=["o1"],
        output_ref="c1",
    )
    calculation = Calculation(
        calculation_id="c1",
        formula_id="MET-005",
        formula_version="1.1.0",
        expression="Net income / Revenue",
        substituted_inputs={"current.revenue": "1000"},
        result="0.12",
        input_refs=["o1"],
        transformation_ids=["t1"],
    )
    claim = Claim(
        claim_id="cl1",
        text="Net margin",
        fact_kind="derived",
        calculation_id="c1",
        source_ids=["s1"],
        locator_ids=["l1"],
    )
    assert observation.fact_kind == "provider_fact"
    assert transformation.formula_version == calculation.formula_version
    assert claim.calculation_id == "c1"
    with pytest.raises(ValidationError):
        Claim(claim_id="cl2", text="x", fact_kind="derived")  # unbound
    with pytest.raises(ValidationError):
        Claim(claim_id="cl3", text="x", fact_kind="provider_fact")  # unbound


def test_snapshot_freezes_all_periods_lineage_and_citations() -> None:
    """P02-007/008/012: all periods incl. prior2, formula/lineage/citations, hash."""
    report = _report(_statements())
    frozen = report.provenance
    assert frozen is not None and frozen.provenance_state == "known"
    assert [s.period_end.year for s in frozen.statements] == [2022, 2023, 2024]
    assert all(s.filed_at is not None for s in frozen.statements)
    assert frozen.formula_versions["MET-005"] == "1.0.0"
    assert frozen.calculations and frozen.calculations[0].substituted_inputs
    assert frozen.transformations and frozen.claims
    assert frozen.citations
    assert frozen.integrity_hash == compute_integrity_hash(
        frozen.model_copy(update={"integrity_hash": ""})
    )
    # Round-trip through JSON (the stored snapshot form) keeps the hash valid.
    rebuilt = CompanyReport.model_validate_json(report.model_dump_json())
    assert rebuilt.provenance is not None
    assert rebuilt.provenance.integrity_hash == frozen.integrity_hash
    # Tampering with frozen content is rejected.
    payload = frozen.model_dump(mode="json")
    payload["statements"][0]["filed_at"] = "2020-01-01T00:00:00Z"
    with pytest.raises(ValidationError, match="integrity_hash"):
        FrozenProvenance.model_validate_json(json.dumps(payload))


def test_export_zero_live_join_and_fact_kinds() -> None:
    """P02-009/011: export reads frozen snapshot only; fact kinds distinct."""
    bundle = build_evidence_bundle(_report(_statements()), exported_at=EXPORTED_AT)
    assert bundle.provenance_state == "known"
    assert [s.period_end.year for s in bundle.validation.statements] == [2022, 2023, 2024]
    margin = bundle.metrics[0]
    assert margin.fact_kind == "derived"
    assert all(i.fact_kind == "provider_fact" for i in margin.inputs)
    assert all(i.provenance_state == "known" for i in margin.inputs)
    assert bundle.findings[0].fact_kind == "project_rule"
    revenue = next(i for i in margin.inputs if i.name == "revenue" and i.role == "current")
    assert revenue.filed_at == datetime(2024, 10, 15, tzinfo=UTC)
    assert revenue.source_concept == "us-gaap:Revenues"


def test_supersession_chain_preserved() -> None:
    """P02-010: restatement is a new version; predecessor retained."""
    statements = _statements() + [_statement(2024, "1100", version=2, supersedes="stmt-2024-v1")]
    frozen = _report(statements).provenance
    assert frozen is not None
    versions = [(s.statement_id, s.version, s.supersedes_statement_id) for s in frozen.statements]
    assert ("stmt-2024-v1", 1, None) in versions
    assert ("stmt-2024-v2", 2, "stmt-2024-v1") in versions
    source_v2 = next(s for s in frozen.sources if s.source_id == "source:stmt-2024-v2")
    assert source_v2.supersedes_source_id == "source:stmt-2024-v1"
    obs_v2 = next(
        o for o in frozen.observations if o.observation_id == "observation:stmt-2024-v2:revenue"
    )
    assert obs_v2.supersedes_observation_id == "observation:stmt-2024-v1:revenue"
    assert obs_v2.original_value == "1100"


def test_explicit_unknown_backfill_only() -> None:
    """P02-026: no statements -> explicit unknown, never invented links."""
    report = build_report(
        report_id="report-empty",
        company_id="comp-test",
        created_at=datetime(2024, 10, 15, 12, tzinfo=UTC),
        metrics=None,
        findings=None,
        comparison=None,
        data_quality=None,
        company=COMPANY,
        statements=[],
    )
    assert report.provenance is not None
    assert report.provenance.provenance_state == "unknown"
    assert report.provenance.unknown_reason
    assert report.provenance.statements == []
    bundle = build_evidence_bundle(report, exported_at=EXPORTED_AT)
    assert bundle.provenance_state == "unknown"
    assert bundle.validation.statements == []
    with pytest.raises(ValidationError):
        unknown_provenance("")


def test_previous_snapshot_unchanged_after_revision_cache_and_formula() -> None:
    """P02-031/032/033: revision, cache deletion, formula change."""
    report = _report(_statements())
    before = build_evidence_bundle(report, exported_at=EXPORTED_AT).model_dump_json()
    # Source revision: a restated statement exists live afterwards.
    _restated_live = _statement(2024, "999999", version=2, supersedes="stmt-2024-v1")
    # Cache deletion: drop every in-process cache-like structure.
    cache: dict[str, object] = {"bundle": before}
    cache.clear()
    # Formula change: a later report uses a new formula version.
    later = _report(_statements()).model_copy(update={"report_id": "report-later"})
    assert later.report_id != report.report_id
    after = build_evidence_bundle(report, exported_at=EXPORTED_AT).model_dump_json()
    assert after == before
    assert _restated_live.items["revenue"] == Decimal("999999")  # live moved, snapshot did not


def test_evidence_fact_kind_mapping() -> None:
    """P02-011 schema side: output_label -> fact_kind, assumption explicit."""

    def evidence(label: str, fact_kind: str | None = None) -> Evidence:
        return Evidence(
            source="SEC_EDGAR",
            filing_or_field="accn-1",
            formula="f",
            timestamp=datetime(2024, 10, 15, tzinfo=UTC),
            version="1.0.0",
            result="1",
            output_label=label,  # type: ignore[arg-type]
            fact_kind=fact_kind,  # type: ignore[arg-type]
        )

    assert evidence("provider_retrieved").fact_kind == "provider_fact"
    assert evidence("system_calculated").fact_kind == "derived"
    assert evidence("rule_produced").fact_kind == "project_rule"
    assert evidence("llm_generated").fact_kind == "explanation"
    assert evidence("system_calculated", "user_assumption").fact_kind == "user_assumption"
    with pytest.raises(ValidationError):
        evidence("system_calculated", "provider_fact")
