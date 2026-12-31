# m6_evidence — accessible-text PDF rendering of an evidence bundle.
"""Deterministic stdlib PDF writer (no new dependency).

The PDF is built only from the originating snapshot bundle, so every
figure agrees exactly with the saved report. It carries: cover with
company/period/freshness/quality, all report sections in order with
fact/scenario separation, metric/finding/peer tables with units,
chart data tables (the numbers behind every chart), printed
references, page numbers, PDF bookmarks per section, and hyperlinks
only for http/https references. Text is real selectable text (not an
image), which is the accessible baseline; full tagged-PDF structure
and Urdu Nastaliq shaping need an embedded font/shaping library this
stack does not carry, so Urdu titles are exported in the XLSX/CSV
(where the spreadsheet shapes them) and the PDF states that limit
instead of printing garbled glyphs.
"""

import re
import textwrap
import zlib
from dataclasses import dataclass, field

from app.contracts.export_bundle import EvidenceBundle

_PAGE_W, _PAGE_H = 595, 842  # A4 points
_MARGIN = 48
_LINE_H = 13


@dataclass
class _Line:
    text: str
    size: int = 10
    bold: bool = False
    bookmark: str = ""
    link: str = ""


@dataclass
class _Page:
    lines: list[_Line] = field(default_factory=list)


def _clean(text: str) -> str:
    """Keep PDF text printable ASCII; non-ASCII becomes a named marker."""
    out: list[str] = []
    for char in text:
        if 32 <= ord(char) < 127:
            out.append(char)
        elif char in "—–":
            out.append("-")
        elif char == "≈":
            out.append("~")
        elif ord(char) > 127:
            out.append("?")
    return "".join(out)


def _wrap(text: str, width: int = 96) -> list[str]:
    return textwrap.wrap(_clean(text), width=width) or [""]


def _bundle_lines(bundle: EvidenceBundle, language: str) -> list[_Line]:
    lines: list[_Line] = []

    def add(text: str, *, size: int = 10, bold: bool = False, bookmark: str = "") -> None:
        for chunk in _wrap(text, width=96 if size <= 10 else 72):
            lines.append(_Line(chunk, size=size, bold=bold, bookmark=bookmark))
            bookmark = ""

    add(f"Company report - {bundle.company.name}", size=16, bold=True, bookmark="Cover")
    add(
        f"Sector {bundle.company.sector} | Market {bundle.company.market_code} | "
        f"Report {bundle.report_id} | Snapshot {bundle.snapshot_id}"
    )
    add(
        f"Report created {bundle.report_created_at.isoformat()} | "
        f"Exported {bundle.exported_at.isoformat()}"
    )
    if bundle.period_start or bundle.period_end:
        add(
            f"Custom period: {bundle.period_start or 'earliest'} to {bundle.period_end or 'latest'}"
        )
    add(f"Freshness: {bundle.freshness_note or 'not recorded in this snapshot'}")
    add(f"Data quality: {bundle.quality_note or 'not recorded in this snapshot'}")
    add(
        "Educational only. No investment advice, price prediction, ranking "
        "or best company. Raw close withheld. PSX data is not licensed and "
        "stays not available."
    )
    if language == "ur":
        add(
            "Urdu note: Urdu section titles are in the Excel/CSV export, "
            "where they are shaped correctly. This PDF does not embed an "
            "Urdu font, so it prints English titles rather than garbled text."
        )
    add("")

    if bundle.sections:
        for section in bundle.sections:
            add(
                f"{section.title_en} [{section.kind}] - {section.status}",
                size=13,
                bold=True,
                bookmark=section.title_en,
            )
            if section.summary:
                add(section.summary)
            if section.reason:
                add(f"Not available: {section.reason}")
            if section.freshness_as_of:
                add(f"As of period {section.freshness_as_of.isoformat()}")
            for ref in section.evidence_refs:
                add(f"Evidence: {ref}")
            add("")
    else:
        add("Report sections", size=13, bold=True, bookmark="Report sections")
        add("This snapshot predates section records; tables below are complete.")
        add("")

    add("Metric figures (value, unit, period, formula)", size=13, bold=True, bookmark="Metrics")
    if not bundle.metrics:
        add(f"Not available: {bundle.metrics_reason or 'no metric figures in this snapshot'}")
    for metric in bundle.metrics:
        value = metric.value if metric.value is not None else "not available"
        add(
            f"{metric.metric_id} {metric.name} | {metric.period_end.isoformat()} | "
            f"{value} {metric.unit} | {metric.status} | formula {metric.formula} "
            f"v{metric.formula_version}" + (f" | {metric.reason}" if metric.reason else "")
        )
    add("")

    add("Chart data tables", size=13, bold=True, bookmark="Chart data")
    by_metric: dict[str, list[str]] = {}
    for metric in bundle.metrics:
        if metric.status == "computed" and metric.value is not None:
            by_metric.setdefault(metric.metric_id, []).append(
                f"{metric.period_end.isoformat()}={metric.value} {metric.unit}"
            )
    if not by_metric:
        add("Not available: no computed metric series in this snapshot")
    for metric_id in sorted(by_metric):
        add(f"{metric_id}: " + "; ".join(by_metric[metric_id]))
    add("")

    add("Risk findings", size=13, bold=True, bookmark="Findings")
    if not bundle.findings:
        add(f"Not available: {bundle.findings_reason or 'no findings in this snapshot'}")
    for finding in bundle.findings:
        add(
            f"{finding.rule_id} {finding.name} | {finding.period_end.isoformat()} | "
            f"{'triggered' if finding.triggered else 'not triggered'} | "
            f"threshold v{finding.threshold_version} | {finding.reason}"
        )
    add("")

    add("Peer comparison (median and range only)", size=13, bold=True, bookmark="Peers")
    if bundle.peers is None or not bundle.peers.comparisons:
        add(f"Not available: {bundle.peers_reason or 'no peer comparison in this snapshot'}")
    else:
        add(
            f"Selection {bundle.peers.selection_mode}; peers "
            f"{', '.join(bundle.peers.peer_company_ids)}"
        )
        for member in bundle.peers.cohort:
            add(
                f"Cohort {'included' if member.included else 'excluded'} "
                f"{member.ticker or member.company_id} {member.name}: "
                f"{'; '.join(member.reasons)}"
            )
        for comparison in bundle.peers.comparisons:
            add(
                f"{comparison.metric_id} {comparison.name} | target "
                f"{comparison.target_value} | median {comparison.peer_median} | "
                f"range {comparison.peer_min} to {comparison.peer_max} | "
                f"eligible {comparison.eligible_peer_count} excluded "
                f"{comparison.excluded_peer_count} (minimum {comparison.min_peers}) | "
                f"{comparison.status}"
            )
            if comparison.normalization:
                add(f"Normalisation: {comparison.normalization}")
            if comparison.driver_note:
                add(comparison.driver_note)
            for peer_value in comparison.peer_values:
                add(
                    f"  {peer_value.ticker} {peer_value.status} value "
                    f"{peer_value.value} period {peer_value.period_end} "
                    f"{peer_value.reason}"
                )
    add("")

    add("References", size=13, bold=True, bookmark="References")
    refs: set[str] = set()
    for section in bundle.sections:
        refs.update(section.evidence_refs)
    for statement in bundle.validation.statements:
        refs.add(
            f"{statement.provider} {statement.filing_type} "
            f"{statement.filing_reference} period "
            f"{statement.period_end.isoformat()} filed "
            f"{statement.filed_at.date().isoformat()}"
        )
    if not refs:
        add("Not available: no source reference is stored in this snapshot")
    for ref in sorted(refs):
        url_match = re.search(r"https?://\S+", ref)
        for chunk in _wrap(ref):
            lines.append(_Line(chunk, link=url_match.group(0) if url_match else ""))
    add("")
    add("Notices: " + ", ".join(bundle.notices))
    return lines


def _paginate(lines: list[_Line]) -> list[_Page]:
    pages: list[_Page] = []
    page = _Page()
    y: float = _PAGE_H - _MARGIN
    for line in lines:
        needed = _LINE_H + (6 if line.size > 10 else 0)
        if y - needed < _MARGIN + _LINE_H and page.lines:
            pages.append(page)
            page = _Page()
            y = _PAGE_H - _MARGIN
        page.lines.append(line)
        y -= needed
    if page.lines or not pages:
        pages.append(page)
    return pages


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def bundle_to_pdf(bundle: EvidenceBundle, *, language: str = "en") -> bytes:
    """Render `bundle` as a multi-page PDF with bookmarks and links."""
    pages = _paginate(_bundle_lines(bundle, language))

    # Object layout: 1 catalog, 2 pages, 3/4 fonts, then per page
    # (page, content), then outline objects.
    objects: dict[int, bytes] = {}
    font_regular, font_bold = 3, 4
    page_obj_ids = [5 + index * 2 for index in range(len(pages))]
    content_obj_ids = [6 + index * 2 for index in range(len(pages))]
    next_id = 5 + len(pages) * 2

    bookmarks: list[tuple[str, int, float]] = []  # title, page index, y
    for page_index, page in enumerate(pages):
        y = float(_PAGE_H - _MARGIN)
        stream: list[str] = []
        annots: list[int] = []
        for line in page.lines:
            needed = _LINE_H + (6 if line.size > 10 else 0)
            y -= needed
            if line.bookmark:
                bookmarks.append((line.bookmark, page_index, y + line.size))
            font = "F2" if line.bold else "F1"
            stream.append(
                f"BT /{font} {line.size} Tf {_MARGIN} {y:.0f} Td "
                f"({_escape(_clean(line.text))}) Tj ET"
            )
            if line.link.startswith(("http://", "https://")):
                annot_id = next_id
                next_id += 1
                objects[annot_id] = (
                    f"<< /Type /Annot /Subtype /Link "
                    f"/Rect [{_MARGIN} {y:.0f} {_PAGE_W - _MARGIN} {y + line.size:.0f}] "
                    f"/Border [0 0 0] /A << /S /URI /URI ({_escape(line.link)}) >> >>"
                ).encode()
                annots.append(annot_id)
        footer = f"Page {page_index + 1} of {len(pages)} - educational only, no advice"
        stream.append(f"BT /F1 8 Tf {_MARGIN} {_MARGIN - 18} Td ({_escape(footer)}) Tj ET")
        content = zlib.compress("\n".join(stream).encode("ascii", "replace"))
        objects[content_obj_ids[page_index]] = (
            b"<< /Length "
            + str(len(content)).encode()
            + b" /Filter /FlateDecode >>\nstream\n"
            + content
            + b"\nendstream"
        )
        annots_text = (
            " /Annots [" + " ".join(f"{annot} 0 R" for annot in annots) + "]" if annots else ""
        )
        objects[page_obj_ids[page_index]] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {_PAGE_W} {_PAGE_H}] "
            f"/Resources << /Font << /F1 {font_regular} 0 R /F2 {font_bold} 0 R >> >> "
            f"/Contents {content_obj_ids[page_index]} 0 R{annots_text} >>"
        ).encode()

    # Outline (bookmarks).
    outline_id = next_id
    next_id += 1
    outline_item_ids = list(range(next_id, next_id + len(bookmarks)))
    next_id += len(bookmarks)
    for index, (title, page_index, y) in enumerate(bookmarks):
        prev = f" /Prev {outline_item_ids[index - 1]} 0 R" if index > 0 else ""
        nxt = f" /Next {outline_item_ids[index + 1]} 0 R" if index + 1 < len(bookmarks) else ""
        objects[outline_item_ids[index]] = (
            f"<< /Title ({_escape(_clean(title))}) /Parent {outline_id} 0 R{prev}{nxt} "
            f"/Dest [{page_obj_ids[page_index]} 0 R /XYZ {_MARGIN} {y:.0f} null] >>"
        ).encode()
    if bookmarks:
        objects[outline_id] = (
            f"<< /Type /Outlines /First {outline_item_ids[0]} 0 R "
            f"/Last {outline_item_ids[-1]} 0 R /Count {len(bookmarks)} >>"
        ).encode()
        outlines_ref = f" /Outlines {outline_id} 0 R /PageMode /UseOutlines"
    else:
        outlines_ref = ""

    title = _escape(_clean(f"Company report - {bundle.company.name}"))
    objects[1] = (f"<< /Type /Catalog /Pages 2 0 R{outlines_ref} /Lang (en) >>").encode()
    kids = " ".join(f"{page_id} 0 R" for page_id in page_obj_ids)
    objects[2] = f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode()
    objects[font_regular] = (
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    )
    objects[font_bold] = (
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"
    )
    info_id = next_id
    objects[info_id] = (
        f"<< /Title ({title}) /Subject (Educational company report, no advice) "
        f"/Creator (Siftly evidence export) >>"
    ).encode()

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: dict[int, int] = {}
    for object_id in sorted(objects):
        offsets[object_id] = len(out)
        out += f"{object_id} 0 obj\n".encode() + objects[object_id] + b"\nendobj\n"
    xref_start = len(out)
    max_id = max(objects)
    out += f"xref\n0 {max_id + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for object_id in range(1, max_id + 1):
        out += f"{offsets.get(object_id, 0):010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {max_id + 1} /Root 1 0 R /Info {info_id} 0 R >>\n"
        f"startxref\n{xref_start}\n%%EOF\n"
    ).encode()
    return bytes(out)
