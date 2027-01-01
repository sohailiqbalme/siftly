# m6_evidence — three evidence-link cases across PDF/XLSX/CSV/JSON.
"""Verified explicit URL, accession + issuer CIK, and an unresolvable
reference: exports carry the link where permitted and a plain reason
where not, never a fabricated destination."""

import io
import zipfile
from datetime import UTC, date, datetime
from decimal import Decimal

from app.contracts.canonical import Company, FinancialStatement
from app.contracts.export_bundle import EvidenceBundle
from app.modules.m6_evidence.domain.export_bundle import build_evidence_bundle
from app.modules.m6_evidence.domain.export_csv import bundle_to_csv
from app.modules.m6_evidence.domain.export_pdf import bundle_to_pdf
from app.modules.m6_evidence.domain.export_xlsx import bundle_to_xlsx
from app.modules.m6_evidence.domain.report_builder import build_report
from tests.unit.m6_evidence.example_inputs import (
    COMPANY_ID,
    CREATED_AT,
    make_comparison,
    make_data_quality_report,
    make_finding,
    make_metric,
)

EXPLICIT_URL = "https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm"
ACCESSION = "0000320193-24-000123"
SYNTHETIC = "accn-stmt-2024-1"


def _statement(statement_id: str, reference: str, year: int) -> FinancialStatement:
    return FinancialStatement(
        statement_id=statement_id,
        company_id=COMPANY_ID,
        filing_type="10-K",
        period_end=date(year, 9, 30),
        period_type="annual",
        currency="USD",
        provider="SEC_EDGAR",
        filing_reference=reference,
        filed_at=datetime(year, 10, 15, tzinfo=UTC),
        items={"revenue": Decimal("1000")},
        item_sources={"revenue": "us-gaap:Revenues"},
    )


def _bundle() -> EvidenceBundle:
    company = Company(
        company_id=COMPANY_ID,
        name="Test Synthetic Corp",
        sector="Technology",
        market_code="US",
        fiscal_year_end_month=9,
        external_ids={"sec_cik": "320193"},
    )
    statements = [
        _statement("stmt-url", EXPLICIT_URL, 2024),
        _statement("stmt-accn", ACCESSION, 2023),
        _statement("stmt-synth", SYNTHETIC, 2022),
    ]
    report = build_report(
        report_id="report-test-1",
        company_id=COMPANY_ID,
        created_at=CREATED_AT,
        metrics=[make_metric("MET-005", Decimal("0.12"))],
        findings=[make_finding()],
        comparison=make_comparison(),
        data_quality=make_data_quality_report(),
        company=company,
        statements=statements,
    )
    return build_evidence_bundle(report, exported_at=datetime(2024, 10, 16, tzinfo=UTC))


def test_bundle_statements_carry_three_link_cases() -> None:
    bundle = _bundle()
    assert bundle.provenance is not None
    by_id = {s.statement_id: s for s in bundle.provenance.statements}
    assert by_id["stmt-url"].source_url == EXPLICIT_URL
    assert by_id["stmt-url"].link_status == "verified_url"
    assert by_id["stmt-accn"].link_status == "filing_index"
    assert "320193" in by_id["stmt-accn"].source_url
    assert by_id["stmt-synth"].source_url == ""
    assert by_id["stmt-synth"].link_status == "unresolved"
    assert by_id["stmt-synth"].link_reason
    # JSON keeps machine fields plus the link resolution.
    dumped = bundle.model_dump_json()
    assert EXPLICIT_URL in dumped
    assert "unresolved" in dumped


def test_pdf_has_uri_annotations_only_for_permitted_links() -> None:
    pdf = bundle_to_pdf(_bundle())
    assert b"/URI" in pdf
    assert EXPLICIT_URL.encode() in pdf
    assert b"000032019324000123" in pdf
    # The synthetic reference is a locator, never a link target.
    assert f"/URI ({SYNTHETIC})".encode() not in pdf


def test_xlsx_hyperlink_relationships_target_permitted_links() -> None:
    xlsx = bundle_to_xlsx(_bundle())
    with zipfile.ZipFile(io.BytesIO(xlsx)) as archive:
        rels = "".join(
            archive.read(name).decode() for name in archive.namelist() if name.endswith(".rels")
        )
    assert EXPLICIT_URL in rels
    assert "000032019324000123" in rels
    assert SYNTHETIC not in rels


def test_csv_carries_source_url_and_plain_link_note() -> None:
    csv_text = bundle_to_csv(_bundle())
    header = csv_text.splitlines()[0]
    assert "source_url" in header
    assert "link_note" in header
    # No raw machine statuses in the human CSV.
    assert "not_available" not in csv_text
    assert "insufficient_data" not in csv_text
    assert "passed=True" not in csv_text


def test_xlsx_cells_have_no_raw_machine_tokens() -> None:
    """User-facing XLSX cells plain-render embedded machine statuses."""
    xlsx = bundle_to_xlsx(_bundle())
    with zipfile.ZipFile(io.BytesIO(xlsx)) as archive:
        sheets = "".join(
            archive.read(name).decode()
            for name in archive.namelist()
            if name.startswith("xl/worksheets/sheet") and name.endswith(".xml")
        )
    assert "not_available" not in sheets
    assert "insufficient_data" not in sheets
    assert "passed=True" not in sheets
    assert "Not available" in sheets
