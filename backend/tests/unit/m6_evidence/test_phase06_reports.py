"""Phase 06 report tests: 23 sections, exports, snapshot agreement.

Exports are rendered and inspected (PDF text streams decompressed,
XLSX zip/XML parsed), not merely checked to open. All data is
synthetic TEST data.
"""

import csv
import io
import re
import zipfile
import zlib
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.contracts.canonical import Company, FinancialStatement
from app.contracts.export_bundle import EvidenceBundle
from app.contracts.report import CompanyReport, ReportSection
from app.modules.m6_evidence.domain.export_bundle import build_evidence_bundle
from app.modules.m6_evidence.domain.export_csv import bundle_to_csv
from app.modules.m6_evidence.domain.export_pdf import bundle_to_pdf
from app.modules.m6_evidence.domain.export_xlsx import bundle_to_xlsx
from app.modules.m6_evidence.domain.historical import compare_reports
from app.modules.m6_evidence.domain.report_builder import build_report
from app.modules.m6_evidence.domain.report_sections import SECTION_CATALOGUE
from tests.unit.m6_evidence.example_inputs import (
    COMPANY_ID,
    CREATED_AT,
    PERIOD_2023,
    PERIOD_2024,
    make_comparison,
    make_data_quality_report,
    make_finding,
    make_metric,
)

pytestmark = pytest.mark.unit

COMPANY = Company(
    company_id=COMPANY_ID,
    name="Test Synthetic Corp",
    sector="Technology",
    market_code="US",
    fiscal_year_end_month=9,
)
STATEMENT = FinancialStatement(
    statement_id="stmt-test",
    company_id=COMPANY_ID,
    filing_type="10-K",
    period_end=PERIOD_2024,
    period_type="annual",
    currency="USD",
    provider="SEC_EDGAR",
    filing_reference="accn-test-2024",
    filed_at=datetime(2024, 10, 15, tzinfo=UTC),
    items={"revenue": Decimal("1000")},
    item_sources={"revenue": "us-gaap:Revenues"},
)


def _report(**overrides: object) -> CompanyReport:
    inputs: dict[str, object] = {
        "report_id": "report-test-1",
        "company_id": COMPANY_ID,
        "created_at": CREATED_AT,
        "metrics": [
            make_metric("MET-001", Decimal("0.10"), period_end=PERIOD_2023),
            make_metric("MET-001", Decimal("0.12"), period_end=PERIOD_2024),
            make_metric("MET-005", Decimal("0.12"), period_end=PERIOD_2024),
            make_metric("MET-009", Decimal("1.5"), period_end=PERIOD_2024),
            make_metric(
                "MET-020",
                None,
                period_end=PERIOD_2024,
                status="insufficient_data",
                reason="no licensed price quote stored",
            ),
        ],
        "findings": [make_finding(triggered=True)],
        "comparison": make_comparison(),
        "data_quality": make_data_quality_report(),
        "company": COMPANY,
        "statements": [STATEMENT],
    }
    inputs.update(overrides)
    return build_report(**inputs)  # type: ignore[arg-type]


def _bundle(report: CompanyReport | None = None) -> EvidenceBundle:
    return build_evidence_bundle(
        report or _report(),
        exported_at=datetime(2024, 10, 16, tzinfo=UTC),
    )


def test_all_23_sections_present_in_order_with_evidence_or_reason() -> None:
    report = _report()
    assert [s.section_id for s in report.sections] == [sid for sid, *_ in SECTION_CATALOGUE]
    assert len(report.sections) == 23
    for section in report.sections:
        assert section.title_en and section.title_ur
        if section.status == "not_available":
            assert section.reason
            assert section.figure_ids == []
    by_id = {s.section_id: s for s in report.sections}
    assert by_id["company_overview"].status == "available"
    assert by_id["profitability"].status == "available"
    assert by_id["profitability"].figure_ids
    assert by_id["profitability"].evidence_refs
    assert by_id["peers"].status == "available"
    assert by_id["risks"].status == "available"
    # No-source sections stay honestly unavailable.
    for section_id in (
        "business_segments",
        "ownership",
        "management",
        "economic_exposure",
        "recent_developments",
        "scenarios",
    ):
        assert by_id[section_id].status == "not_available", section_id
    # Fact/scenario separation.
    assert by_id["scenarios"].kind == "scenario"
    assert by_id["financial_statements"].kind == "fact"
    assert by_id["limitations"].kind == "limitation"
    assert "PSX" in by_id["limitations"].summary
    assert "no investment advice" in by_id["limitations"].summary.lower()
    # Valuation: only unavailable price figure -> honest reason.
    assert by_id["valuation"].status == "not_available"
    assert "no licensed price" in by_id["valuation"].reason
    assert report.freshness_as_of == PERIOD_2024
    assert "2024-10-15" in report.freshness_note
    assert "provenance gaps 0" in report.quality_note


def test_empty_data_report_all_sections_honest() -> None:
    report = build_report(
        report_id="report-empty",
        company_id=COMPANY_ID,
        created_at=CREATED_AT,
        metrics=None,
        findings=None,
        comparison=None,
        data_quality=None,
        company=COMPANY,
        statements=[],
    )
    assert len(report.sections) == 23
    by_id = {s.section_id: s for s in report.sections}
    assert by_id["executive_summary"].status == "not_available"
    assert by_id["financial_statements"].status == "not_available"
    assert by_id["limitations"].status == "available"
    assert by_id["methodology"].status == "available"
    assert report.metrics.status == "not_available"
    assert "no dated figure" in report.freshness_note


def test_custom_period_filters_and_excludes_out_of_range_peers() -> None:
    report = _report(period_start=date(2024, 1, 1), period_end=date(2024, 12, 31))
    assert all(row.period_end >= date(2024, 1, 1) for row in report.metrics.results)
    assert report.period_start == date(2024, 1, 1)
    old = _report(period_start=date(2020, 1, 1), period_end=date(2020, 12, 31))
    assert old.metrics.status == "not_available"
    assert old.peers.status == "not_available"
    assert "outside the selected period" in old.peers.reason


def test_chart_series_never_mixes_period_identities() -> None:
    annual = make_metric("MET-005", Decimal("0.10"), period_end=PERIOD_2024).model_copy(
        update={"period_type": "annual", "duration_kind": "annual"}
    )
    quarterly = make_metric("MET-005", Decimal("0.03"), period_end=PERIOD_2024).model_copy(
        update={"period_type": "quarterly", "duration_kind": "quarterly"}
    )
    report = _report(metrics=[annual, quarterly])
    series = [s for s in report.metrics.chart_series if s.metric_id == "MET-005"]
    assert len(series) == 2
    assert {s.period_type for s in series} == {"annual", "quarterly"}


def _pdf_text(pdf: bytes) -> str:
    """Decompress PDF content streams and extract Tj text (render inspect)."""
    texts: list[str] = []
    for match in re.finditer(rb"stream\n(.*?)\nendstream", pdf, re.DOTALL):
        try:
            decoded = zlib.decompress(match.group(1))
        except zlib.error:
            continue
        for chunk in re.findall(rb"\((.*?)\) Tj", decoded, re.DOTALL):
            texts.append(chunk.decode("ascii", "replace").replace("\\(", "(").replace("\\)", ")"))
    return "\n".join(texts)


def test_pdf_render_inspect_agrees_with_snapshot() -> None:
    report = _report()
    pdf = bundle_to_pdf(_bundle(report))
    assert pdf.startswith(b"%PDF-1.4")
    assert b"/Outlines" in pdf  # bookmarks
    assert b"/Title (Company report" in pdf
    text = _pdf_text(pdf)
    # Exact snapshot figures, sections, peers, references, page footer.
    assert "Test Synthetic Corp" in text
    # Internal metric codes never print in the human PDF (P03-044).
    assert "MET-005" not in text and "0.12" in text
    assert "Peer comparison (median and range only)" in text
    assert "median 0.100000" in text
    assert "accn-test-2024" in text
    assert "Page 1 of" in text
    assert "Scenarios [scenario] - not_available" in text
    assert "PSX data is not licensed" in text
    assert "no investment advice" in text.lower()
    # No advice/ranking language as a recommendation.
    assert "best company" in text  # only inside the "no best company" notice
    assert "buy" not in text.lower().replace("buyback", "")


def test_pdf_urdu_language_states_shaping_limit_honestly() -> None:
    pdf = bundle_to_pdf(_bundle(), language="ur")
    text = _pdf_text(pdf)
    if b"/FontFile2" in pdf:
        # Free system Nastaliq + HarfBuzz present: font embedded and
        # the note says so; Urdu glyphs are not ASCII Tj text.
        assert "embedded" in text
        assert b"/ToUnicode" in pdf
    else:
        assert "Urdu note" in text
        assert "garbled" in text


def _xlsx_sheets(workbook: bytes) -> dict[str, str]:
    with zipfile.ZipFile(io.BytesIO(workbook)) as archive:
        names = archive.namelist()
        sheets = {
            name: archive.read(name).decode("utf-8")
            for name in names
            if name.startswith("xl/worksheets/sheet")
        }
        workbook_xml = archive.read("xl/workbook.xml").decode("utf-8")
    assert "Sections" in workbook_xml and "Peers" in workbook_xml
    return sheets


def test_xlsx_render_inspect_formula_safety_and_urdu() -> None:
    report = _report()
    workbook = bundle_to_xlsx(_bundle(report), language="ur")
    sheets = _xlsx_sheets(workbook)
    joined = "\n".join(sheets.values())
    # Urdu titles present as real text; RTL sheet view.
    assert "کمپنی کا جائزہ" in joined
    assert 'rightToLeft="1"' in joined
    # Exact snapshot value as a numeric cell; no formulas anywhere.
    assert "<v>0.12</v>" in joined
    assert "<f>" not in joined
    assert "median" not in joined or "peer_median" in joined
    assert "0.100000" in joined
    # Internal hyperlinks to sheets.
    assert "Sections!A1" in joined


def test_xlsx_formula_injection_is_inert_text() -> None:
    evil = make_metric("MET-005", Decimal("0.12"), period_end=PERIOD_2024).model_copy(
        update={"name": "=cmd|' /C calc'!A0"}
    )
    workbook = bundle_to_xlsx(_bundle(_report(metrics=[evil])))
    joined = "\n".join(_xlsx_sheets(workbook).values())
    assert "<f>" not in joined
    assert "=cmd" in joined  # present only as inline text
    assert 't="inlineStr"' in joined


def test_csv_includes_peers_sections_and_is_formula_safe() -> None:
    rows = list(csv.DictReader(io.StringIO(bundle_to_csv(_bundle()))))
    peer_rows = [row for row in rows if row["section"] == "peer"]
    assert peer_rows
    assert peer_rows[0]["value"] == "0.100000"  # median agrees with snapshot
    section_rows = [row for row in rows if row["section"] == "report_section"]
    assert len(section_rows) == 23
    assert any(row["source_concept"] for row in section_rows)  # Urdu title column


def test_historical_comparison_exact_changes() -> None:
    earlier = _report(report_id="report-a")
    later = _report(
        report_id="report-b",
        metrics=[
            make_metric("MET-005", Decimal("0.15"), period_end=PERIOD_2024),
            make_metric("MET-009", Decimal("1.5"), period_end=PERIOD_2024),
        ],
    )
    comparison = compare_reports(earlier, later)
    changes = {change.figure_id: change for change in comparison.changes}
    margin = changes["metric:MET-005:2024-09-30"]
    assert margin.earlier_value == "0.12"
    assert margin.later_value == "0.15"
    assert margin.change == "0.03"
    assert comparison.unchanged_figure_count >= 1  # MET-009 + peer median


def test_snapshot_agreement_across_exports() -> None:
    """PDF, XLSX, CSV and bundle all carry the snapshot's exact median."""
    report = _report()
    bundle = _bundle(report)
    assert bundle.peers is not None
    median = str(bundle.peers.comparisons[0].peer_median)
    assert median == "0.100000"
    assert median in _pdf_text(bundle_to_pdf(bundle))
    assert median in "\n".join(_xlsx_sheets(bundle_to_xlsx(bundle)).values())
    assert median in bundle_to_csv(bundle)
    assert bundle.sections == report.sections
    assert bundle.snapshot_id == report.report_id


def test_methodology_and_references_carry_versioned_catalogue() -> None:
    """P04-046: report/exports cite the same references as docs/product."""
    report = _report()
    by_id = {s.section_id: s for s in report.sections}
    assert "Methodology catalogue v1.1.0" in by_id["methodology"].summary
    refs = by_id["references"].evidence_refs
    assert by_id["references"].status == "available"
    assert any("REF-PIOTROSKI" in ref and "10.2307/2672906" in ref for ref in refs)
    assert any("REF-SLOAN" in ref and "10.2308/tar-9608042309" in ref for ref in refs)
    assert any("REF-ALTMAN" in ref and "589-609" in ref for ref in refs)
    assert any("REF-SEC" in ref and "verified_unpaginated" in ref for ref in refs)
    graham = [ref for ref in refs if "REF-GRAHAM-DODD" in ref]
    assert len(graham) == 1
    assert "blocked_inaccessible_edition" in graham[0]
    assert "none invented" in graham[0]
    # No invented book page/ISBN anywhere in the section.
    assert "9781264932405" not in " ".join(refs)


def test_business_segments_from_stored_segment_revenue() -> None:
    """P06-003: segment shares from stored items; absent stays unavailable."""
    statement = STATEMENT.model_copy(
        update={
            "items": {
                "revenue": Decimal("1000"),
                "segment:cloud": Decimal("600"),
                "segment:devices": Decimal("400"),
            }
        }
    )
    report = build_report(
        report_id="report-segments",
        company_id=COMPANY_ID,
        created_at=CREATED_AT,
        metrics=None,
        findings=None,
        comparison=None,
        data_quality=None,
        company=COMPANY,
        statements=[statement],
    )
    section = {s.section_id: s for s in report.sections}["business_segments"]
    assert section.status == "available"
    assert "cloud 60.0%" in section.summary
    assert "devices 40.0%" in section.summary
    assert section.evidence_refs and "accn-test-2024" in section.evidence_refs[0]
    # Without segment items the section is honestly unavailable.
    plain = {s.section_id: s for s in _report().sections}["business_segments"]
    assert plain.status == "not_available"
    assert "not estimated" in plain.reason


def test_recent_developments_from_filing_event_check() -> None:
    """P06-018: filing events evidence; none-found range; never-checked gap."""
    from app.contracts.filing_events import FilingEvent, FilingEventCheck

    event = FilingEvent(
        event_id="0000000001-26-000001:auditor_change",
        company_id=COMPANY_ID,
        kind="auditor_change",
        form="8-K",
        item="4.01",
        filing_date=date(2026, 11, 2),
        report_date=None,
        accession_number="0000000001-26-000001",
        filing_url=(
            "https://www.sec.gov/Archives/edgar/data/1/000000000126000001/synthetic-8k.htm"
        ),
        source="SEC_EDGAR",
    )
    check = FilingEventCheck(
        check_id="check-1",
        company_id=COMPANY_ID,
        observation_id="OBS-001",
        observation_version="1.0.0",
        status="events_found",
        checked_from=date(2026, 1, 1),
        checked_to=date(2026, 12, 1),
        checked_at=datetime(2026, 12, 2, tzinfo=UTC),
        source="SEC_EDGAR",
        events=[event],
    )

    def section_for(filing_check: FilingEventCheck | None) -> ReportSection:
        report = build_report(
            report_id="report-events",
            company_id=COMPANY_ID,
            created_at=CREATED_AT,
            metrics=None,
            findings=None,
            comparison=None,
            data_quality=None,
            company=COMPANY,
            statements=[STATEMENT],
            filing_event_check=filing_check,
        )
        return {s.section_id: s for s in report.sections}["recent_developments"]

    found = section_for(check)
    assert found.status == "available"
    assert "auditor_change" in found.summary
    assert "not a news feed" in found.summary
    assert any("0000000001-26-000001" in ref for ref in found.evidence_refs)

    none_found = section_for(check.model_copy(update={"status": "none_found", "events": []}))
    assert none_found.status == "available"
    assert "none of the checked event kinds found" in none_found.summary

    never = section_for(None)
    assert never.status == "not_available"
    assert "no filing-event check is stored" in never.reason


def test_no_source_sections_honest_in_all_exports() -> None:
    """P06-015/016/017/020: ownership/management/exposure/scenarios gaps."""
    report = _report()
    by_id = {s.section_id: s for s in report.sections}
    for section_id in ("ownership", "management", "economic_exposure", "scenarios"):
        assert by_id[section_id].status == "not_available", section_id
        assert by_id[section_id].reason, section_id
    assert "no price prediction or advice" in by_id["scenarios"].reason
    bundle = _bundle(report)
    csv_text = bundle_to_csv(bundle)
    for title in ("Ownership", "Management", "Economic exposure", "Scenarios"):
        assert title in csv_text
    xlsx_text = "\n".join(_xlsx_sheets(bundle_to_xlsx(bundle, language="ur")).values())
    assert "ملکیت" in xlsx_text  # ownership title in Urdu export
    assert "ممکنہ صورتیں" in xlsx_text  # scenarios title in Urdu export


def test_urdu_pdf_embeds_shaped_nastaliq_when_font_present() -> None:
    """P06-036: shaped Urdu headings, embedded licensed font, /Lang ur."""
    from app.modules.m6_evidence.domain.urdu_pdf_font import find_urdu_font

    pdf = bundle_to_pdf(_bundle(), language="ur")
    if find_urdu_font() is None:
        # Deployment without the free font: honest limit, no garbled text.
        assert "Urdu note" in _pdf_text(pdf)
        return
    assert b"/FontFile2" in pdf
    assert b"/ToUnicode" in pdf
    assert b"/Lang (ur" in pdf or b"/Lang(ur" in pdf
    assert "embedded" in _pdf_text(pdf)
