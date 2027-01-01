# m6_evidence — tagged accessible PDF rendering of an evidence bundle.
"""Deterministic stdlib PDF writer (no new dependency).

The PDF is built only from the originating snapshot bundle, so every
figure agrees exactly with the saved report. It carries: cover with
company/period/freshness/quality, all report sections in order with
fact/scenario separation, metric/finding/peer tables with units,
chart data tables (the numbers behind every chart), printed
references, page numbers, PDF bookmarks per section, and hyperlinks
only for http/https references.

Accessibility (P06-026): text is real selectable text and the file
is tagged — a structure tree (Document > H1/H2/P/Link) with marked
content (MCID per line), a ParentTree, document language, display
title and link annotations bound into the structure via OBJR, all
written with the standard library. Internal labels (report/snapshot
ids, metric/rule codes, versions) never print in this human export;
tickers and filing accessions stay (P03-044/045).

Urdu (P06-036): when a free system Nastaliq font and HarfBuzz are
present, Urdu section titles are shaped and the font embedded (see
urdu_pdf_font.py). Otherwise the PDF states that limit and prints
English titles rather than garbled glyphs; Urdu titles remain in
the XLSX/CSV exports either way.
"""

import re
import textwrap
import zlib
from dataclasses import dataclass, field

from app.contracts.export_bundle import EvidenceBundle
from app.modules.m6_evidence.domain.plain_labels import plain_label
from app.modules.m6_evidence.domain.urdu_pdf_font import ShapedGlyph, UrduFont, find_urdu_font

_PAGE_W, _PAGE_H = 595, 842  # A4 points
_MARGIN = 48
_LINE_H = 13
_INTERNAL_CODE = re.compile(r"\b(?:RM|AUD|FR|MET|RULE|M\d{1,2})-\d+\b")


@dataclass
class _Line:
    text: str
    size: int = 10
    bold: bool = False
    bookmark: str = ""
    link: str = ""
    role: str = "P"  # H1 | H2 | P | Link (tagged structure)
    urdu_text: str = ""  # shaped Nastaliq heading when available


@dataclass
class _Page:
    lines: list[_Line] = field(default_factory=list)


def _plain(text: str) -> str:
    """Strip internal project codes from human-export text."""
    cleaned = text.replace("legacy snapshot stored before frozen provenance (RM-08); ", "")
    cleaned = _INTERNAL_CODE.sub("", cleaned)
    cleaned = re.sub(r"\(\s*\)", "", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    return cleaned.strip(" ;")


def _clean(text: str) -> str:
    """Keep PDF text printable ASCII; non-ASCII becomes a marker."""
    out: list[str] = []
    for char in _plain(text):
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


def _bundle_lines(bundle: EvidenceBundle, language: str, urdu_font: UrduFont | None) -> list[_Line]:
    lines: list[_Line] = []

    def add(
        text: str,
        *,
        size: int = 10,
        bold: bool = False,
        bookmark: str = "",
        role: str = "P",
        urdu_text: str = "",
    ) -> None:
        chunks = _wrap(text, width=96 if size <= 10 else 72)
        for index, chunk in enumerate(chunks):
            lines.append(
                _Line(
                    chunk,
                    size=size,
                    bold=bold,
                    bookmark=bookmark if index == 0 else "",
                    role=role if index == 0 else "P",
                    urdu_text=urdu_text if index == 0 else "",
                )
            )

    add(
        f"Company report - {bundle.company.name}",
        size=16,
        bold=True,
        bookmark="Cover",
        role="H1",
    )
    add(f"Sector {bundle.company.sector} | Market {bundle.company.market_code}")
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
    if language == "ur" and urdu_font is not None:
        add(
            "Urdu section titles are printed in Nastaliq with an embedded "
            f"free font ({urdu_font.licence_note}). Figures and references "
            "stay in the same order as the English report."
        )
    elif language == "ur":
        add(
            "Urdu note: Urdu section titles are in the Excel/CSV export, "
            "where they are shaped correctly. This PDF could not embed an "
            "Urdu font on this server, so it prints English titles rather "
            "than garbled text."
        )
    add("")

    if bundle.sections:
        for section in bundle.sections:
            add(
                f"{section.title_en} [{plain_label(section.kind)}] - {plain_label(section.status)}",
                size=13,
                bold=True,
                bookmark=section.title_en,
                role="H2",
                urdu_text=section.title_ur if language == "ur" else "",
            )
            if section.summary:
                add(section.summary)
            if section.reason:
                add(f"Not available: {section.reason}")
            if section.freshness_as_of:
                add(f"As of period {section.freshness_as_of.isoformat()}")
            for ref in section.evidence_refs:
                add(f"Evidence: {re.sub(r' v[0-9][0-9.]*$', '', ref)}")
            add("")
    else:
        add("Report sections", size=13, bold=True, bookmark="Report sections", role="H2")
        add("This snapshot predates section records; tables below are complete.")
        add("")

    add(
        "Metric figures (value, unit, period, formula)",
        size=13,
        bold=True,
        bookmark="Metrics",
        role="H2",
    )
    if not bundle.metrics:
        add(f"Not available: {bundle.metrics_reason or 'no metric figures in this snapshot'}")
    for metric in bundle.metrics:
        value = metric.value if metric.value is not None else "not available"
        add(
            f"{metric.name} | {metric.period_end.isoformat()} | "
            f"{value} {metric.unit} | {plain_label(metric.status)} | formula {metric.formula}"
            + (f" | {metric.reason}" if metric.reason else "")
        )
    add("")

    add("Chart data tables", size=13, bold=True, bookmark="Chart data", role="H2")
    by_metric: dict[str, list[str]] = {}
    for metric in bundle.metrics:
        if metric.status == "computed" and metric.value is not None:
            by_metric.setdefault(metric.name, []).append(
                f"{metric.period_end.isoformat()}={metric.value} {metric.unit}"
            )
    if not by_metric:
        add("Not available: no computed metric series in this snapshot")
    for name in sorted(by_metric):
        add(f"{name}: " + "; ".join(by_metric[name]))
    add("")

    add("Risk findings", size=13, bold=True, bookmark="Findings", role="H2")
    if not bundle.findings:
        add(f"Not available: {bundle.findings_reason or 'no findings in this snapshot'}")
    for finding in bundle.findings:
        add(
            f"{finding.name} | {finding.period_end.isoformat()} | "
            f"{plain_label('triggered' if finding.triggered else 'not_triggered')} "
            f"| {finding.reason}"
        )
    add("")

    add(
        "Peer comparison (median and range only)",
        size=13,
        bold=True,
        bookmark="Peers",
        role="H2",
    )
    if bundle.peers is None or not bundle.peers.comparisons:
        add(f"Not available: {bundle.peers_reason or 'no peer comparison in this snapshot'}")
    else:
        for member in bundle.peers.cohort:
            ticker = f"{member.ticker} " if member.ticker else ""
            add(
                f"Cohort {'included' if member.included else 'excluded'} "
                f"{ticker}{member.name}: {'; '.join(member.reasons)}"
            )
        for comparison in bundle.peers.comparisons:
            add(
                f"{comparison.name} | target {comparison.target_value} | "
                f"median {comparison.peer_median} | "
                f"range {comparison.peer_min} to {comparison.peer_max} | "
                f"eligible {comparison.eligible_peer_count} excluded "
                f"{comparison.excluded_peer_count} (minimum {comparison.min_peers}) | "
                f"{plain_label(comparison.status)}"
            )
            if comparison.normalization:
                add(f"Normalisation: {comparison.normalization}")
            if comparison.driver_note:
                add(comparison.driver_note)
            for peer_value in comparison.peer_values:
                add(
                    f"  {peer_value.ticker} {plain_label(peer_value.status)} value "
                    f"{peer_value.value} period {peer_value.period_end} "
                    f"{peer_value.reason}"
                )
    add("")

    add("References", size=13, bold=True, bookmark="References", role="H2")
    refs: set[str] = set()
    for section in bundle.sections:
        refs.update(re.sub(r" v[0-9][0-9.]*$", "", ref) for ref in section.evidence_refs)
    for statement in bundle.validation.statements:
        suffix = statement.source_url or (
            f"(no permitted source link: {statement.link_reason})" if statement.link_reason else ""
        )
        refs.add(
            f"{statement.provider} {statement.filing_type} "
            f"{statement.filing_reference} period "
            f"{statement.period_end.isoformat()} filed "
            f"{statement.filed_at.date().isoformat()} {suffix}".strip()
        )
    if not refs:
        add("Not available: no source reference is stored in this snapshot")
    for ref in sorted(refs):
        url_match = re.search(r"https?://\S+", ref)
        for chunk in _wrap(ref):
            lines.append(
                _Line(
                    chunk,
                    link=url_match.group(0) if url_match else "",
                    role="Link" if url_match else "P",
                )
            )
    add("")
    plain_notices = {
        "educational_only_no_advice": "Educational only; no investment advice",
        "raw_close_withheld_non_display": "Raw closing price withheld",
        "psx_data_not_licensed_not_available": "PSX data is not licensed and stays not available",
        "no_ranking_or_best_company": "No ranking or best company",
    }
    add(
        "Notices: "
        + "; ".join(
            plain_notices.get(notice, _plain(notice.replace("_", " "))) for notice in bundle.notices
        )
    )
    return lines


def _line_height(line: _Line) -> float:
    # Nastaliq headings need extra leading for stacked forms.
    return _LINE_H + (14 if line.urdu_text else 6 if line.size > 10 else 0)


def _paginate(lines: list[_Line]) -> list[_Page]:
    pages: list[_Page] = []
    page = _Page()
    y: float = _PAGE_H - _MARGIN
    for line in lines:
        needed = _line_height(line)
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
    """Render `bundle` as a tagged multi-page PDF with bookmarks/links."""
    urdu_font = find_urdu_font() if language == "ur" else None
    pages = _paginate(_bundle_lines(bundle, language, urdu_font))

    # Shape Urdu headings once; collect glyphs for embedding/ToUnicode.
    shaped: dict[int, list[ShapedGlyph]] = {}
    used_glyphs: dict[int, str] = {}
    if urdu_font is not None:
        for page in pages:
            for line in page.lines:
                if line.urdu_text:
                    glyphs = urdu_font.shape(line.urdu_text)
                    if glyphs:
                        shaped[id(line)] = glyphs
                        for glyph in glyphs:
                            used_glyphs.setdefault(glyph.glyph_id, glyph.cluster_text)
        if not shaped:
            urdu_font = None

    objects: dict[int, bytes] = {}
    next_id = 1

    def alloc() -> int:
        nonlocal next_id
        object_id = next_id
        next_id += 1
        return object_id

    catalog_id, pages_id = alloc(), alloc()
    font_regular, font_bold = alloc(), alloc()
    urdu_type0 = alloc() if urdu_font else 0
    page_obj_ids = [alloc() for _ in pages]
    content_obj_ids = [alloc() for _ in pages]

    bookmarks: list[tuple[str, int, float]] = []
    # Structure elements are allocated after content so link annots
    # (created while writing content) can be bound via OBJR.
    page_struct_elems: list[list[int]] = []
    annot_struct_parent: dict[int, int] = {}  # annot id -> struct elem id
    struct_parent_counter = len(pages)  # 0..len(pages)-1 are pages

    for page_index, page in enumerate(pages):
        y = float(_PAGE_H - _MARGIN)
        stream: list[str] = []
        annots: list[int] = []
        elems: list[int] = []
        for mcid, line in enumerate(page.lines):
            y -= _line_height(line)
            if line.bookmark:
                bookmarks.append((line.bookmark, page_index, y + line.size))
            role = line.role if line.role in ("H1", "H2", "P", "Link") else "P"
            elem_id = alloc()
            elems.append(elem_id)
            stream.append(f"/{role} <</MCID {mcid}>> BDC")
            glyphs = shaped.get(id(line))
            if glyphs and urdu_font is not None:
                # Urdu heading: shaped glyphs placed explicitly,
                # right-aligned; English title follows as the
                # bookmark/accessible name in the structure element.
                size = 15
                total = sum(g.x_advance for g in glyphs) * size / 1000
                x = _PAGE_W - _MARGIN - total
                for glyph in glyphs:
                    gx = x + glyph.x_offset * size / 1000
                    gy = y + 4 + glyph.y_offset * size / 1000
                    stream.append(
                        f"BT /F3 {size} Tf {gx:.1f} {gy:.1f} Td <{glyph.glyph_id:04X}> Tj ET"
                    )
                    x += glyph.x_advance * size / 1000
                stream.append(
                    f"BT /F2 9 Tf {_MARGIN} {y - 2:.0f} Td ({_escape(_clean(line.text))}) Tj ET"
                )
            else:
                font = "F2" if line.bold else "F1"
                stream.append(
                    f"BT /{font} {line.size} Tf {_MARGIN} {y:.0f} Td "
                    f"({_escape(_clean(line.text))}) Tj ET"
                )
            stream.append("EMC")
            annot_id = 0
            if line.link.startswith(("http://", "https://")):
                annot_id = alloc()
                parent_key = struct_parent_counter
                struct_parent_counter += 1
                annot_struct_parent[annot_id] = elem_id
                objects[annot_id] = (
                    f"<< /Type /Annot /Subtype /Link "
                    f"/Rect [{_MARGIN} {y:.0f} {_PAGE_W - _MARGIN} {y + line.size:.0f}] "
                    f"/Border [0 0 0] /StructParent {parent_key} "
                    f"/A << /S /URI /URI ({_escape(line.link)}) >> >>"
                ).encode()
                annots.append(annot_id)
            if role == "Link" and annot_id:
                objects[elem_id] = (
                    f"<< /Type /StructElem /S /Link /P STRUCT_ROOT /Pg "
                    f"{page_obj_ids[page_index]} 0 R /K [{mcid} "
                    f"<< /Type /OBJR /Pg {page_obj_ids[page_index]} 0 R "
                    f"/Obj {annot_id} 0 R >>] >>"
                ).encode()
            else:
                objects[elem_id] = (
                    f"<< /Type /StructElem /S /{role} /P STRUCT_ROOT /Pg "
                    f"{page_obj_ids[page_index]} 0 R /K {mcid} >>"
                ).encode()
        page_struct_elems.append(elems)
        footer = f"Page {page_index + 1} of {len(pages)} - educational only, no advice"
        stream.append("/Artifact BMC")
        stream.append(f"BT /F1 8 Tf {_MARGIN} {_MARGIN - 18} Td ({_escape(footer)}) Tj ET")
        stream.append("EMC")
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
        urdu_font_ref = f" /F3 {urdu_type0} 0 R" if urdu_font else ""
        objects[page_obj_ids[page_index]] = (
            f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 {_PAGE_W} {_PAGE_H}] "
            f"/StructParents {page_index} "
            f"/Resources << /Font << /F1 {font_regular} 0 R /F2 {font_bold} 0 R"
            f"{urdu_font_ref} >> >> "
            f"/Contents {content_obj_ids[page_index]} 0 R{annots_text} >>"
        ).encode()

    # Structure tree root + ParentTree (pages, then link annots).
    struct_root_id = alloc()
    parent_tree_id = alloc()
    document_elem_id = alloc()
    all_elems = [elem for elems in page_struct_elems for elem in elems]
    for elem_id in all_elems:
        objects[elem_id] = objects[elem_id].replace(b"STRUCT_ROOT", f"{document_elem_id}".encode())
    objects[document_elem_id] = (
        f"<< /Type /StructElem /S /Document /P {struct_root_id} 0 R /K ["
        + " ".join(f"{elem} 0 R" for elem in all_elems)
        + "] >>"
    ).encode()
    nums: list[str] = []
    for page_index, elems in enumerate(page_struct_elems):
        nums.append(f"{page_index} [" + " ".join(f"{elem} 0 R" for elem in elems) + "]")
    # Annot StructParent keys were assigned in creation order after pages.
    annot_keys = sorted(
        (
            int(re.search(rb"/StructParent (\d+)", objects[annot]).group(1)),  # type: ignore[union-attr]
            elem,
        )
        for annot, elem in annot_struct_parent.items()
    )
    for key, elem in annot_keys:
        nums.append(f"{key} {elem} 0 R")
    objects[parent_tree_id] = ("<< /Nums [" + " ".join(nums) + "] >>").encode()
    objects[struct_root_id] = (
        f"<< /Type /StructTreeRoot /K {document_elem_id} 0 R "
        f"/ParentTree {parent_tree_id} 0 R "
        f"/ParentTreeNextKey {struct_parent_counter} >>"
    ).encode()

    # Outline (bookmarks).
    outline_id = alloc()
    outline_item_ids = [alloc() for _ in bookmarks]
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

    # Embedded Urdu font (Type0/CIDFontType2 + ToUnicode).
    if urdu_font is not None:
        descendant_id, descriptor_id, fontfile_id, tounicode_id = (
            alloc(),
            alloc(),
            alloc(),
            alloc(),
        )
        compressed_font = zlib.compress(urdu_font.font_bytes)
        objects[fontfile_id] = (
            b"<< /Length "
            + str(len(compressed_font)).encode()
            + b" /Length1 "
            + str(len(urdu_font.font_bytes)).encode()
            + b" /Filter /FlateDecode >>\nstream\n"
            + compressed_font
            + b"\nendstream"
        )
        objects[descriptor_id] = (
            f"<< /Type /FontDescriptor /FontName /{urdu_font.font_name} /Flags 4 "
            f"/FontBBox [0 -600 1000 1600] /Ascent 1100 /Descent -600 "
            f"/CapHeight 700 /StemV 80 /FontFile2 {fontfile_id} 0 R >>"
        ).encode()
        widths = " ".join(f"{glyph} [1000]" for glyph in sorted(used_glyphs))
        objects[descendant_id] = (
            f"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /{urdu_font.font_name} "
            f"/CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> "
            f"/FontDescriptor {descriptor_id} 0 R /DW 1000 /W [{widths}] >>"
        ).encode()
        cmap_lines = [
            "/CIDInit /ProcSet findresource begin",
            "12 dict begin",
            "begincmap",
            "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def",
            "/CMapName /Adobe-Identity-UCS def",
            "/CMapType 2 def",
            "1 begincodespacerange",
            "<0000> <FFFF>",
            "endcodespacerange",
        ]
        entries = sorted(used_glyphs.items())
        for start in range(0, len(entries), 100):
            chunk = entries[start : start + 100]
            cmap_lines.append(f"{len(chunk)} beginbfchar")
            for glyph_id, char in chunk:
                cmap_lines.append(f"<{glyph_id:04X}> <{ord(char):04X}>")
            cmap_lines.append("endbfchar")
        cmap_lines += [
            "endcmap",
            "CMapName currentdict /CMap defineresource pop",
            "end",
            "end",
        ]
        cmap = zlib.compress("\n".join(cmap_lines).encode("ascii"))
        objects[tounicode_id] = (
            b"<< /Length "
            + str(len(cmap)).encode()
            + b" /Filter /FlateDecode >>\nstream\n"
            + cmap
            + b"\nendstream"
        )
        objects[urdu_type0] = (
            f"<< /Type /Font /Subtype /Type0 /BaseFont /{urdu_font.font_name} "
            f"/Encoding /Identity-H /DescendantFonts [{descendant_id} 0 R] "
            f"/ToUnicode {tounicode_id} 0 R >>"
        ).encode()

    title = _escape(_clean(f"Company report - {bundle.company.name}"))
    lang = "ur" if language == "ur" else "en"
    objects[catalog_id] = (
        f"<< /Type /Catalog /Pages {pages_id} 0 R{outlines_ref} /Lang ({lang}) "
        f"/MarkInfo << /Marked true >> /StructTreeRoot {struct_root_id} 0 R "
        f"/ViewerPreferences << /DisplayDocTitle true >> >>"
    ).encode()
    kids = " ".join(f"{page_id} 0 R" for page_id in page_obj_ids)
    objects[pages_id] = f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode()
    objects[font_regular] = (
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    )
    objects[font_bold] = (
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"
    )
    info_id = alloc()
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
        f"trailer\n<< /Size {max_id + 1} /Root {catalog_id} 0 R /Info {info_id} 0 R >>\n"
        f"startxref\n{xref_start}\n%%EOF\n"
    ).encode()
    return bytes(out)
