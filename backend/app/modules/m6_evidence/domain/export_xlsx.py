# m6_evidence — Excel workbook rendering of an evidence bundle.
"""Deterministic stdlib XLSX writer (zip + XML, no new dependency).

Formula safety by construction: the workbook contains no formulas at
all. Text cells are inline strings (a leading `=`, `+`, `-`, `@` is
inert text, never a formula), and a cell is numeric only when the
snapshot value is a plain decimal. Hyperlinks are emitted only for
http/https references plus internal sheet links. Urdu titles are
real UTF-8 text and Urdu workbooks open right-to-left, so Excel
shapes the script correctly. Every figure comes from the originating
snapshot bundle, so the workbook agrees exactly with the saved report.
"""

import re
import zipfile
from io import BytesIO
from xml.sax.saxutils import escape, quoteattr

from app.contracts.export_bundle import EvidenceBundle
from app.modules.m6_evidence.domain.export_csv import _PLAIN_NUMBER
from app.modules.m6_evidence.domain.plain_labels import plain_label, plain_text

Cell = str | None


def _column_name(index: int) -> str:
    name = ""
    index += 1
    while index:
        index, remainder = divmod(index - 1, 26)
        name = chr(65 + remainder) + name
    return name


def _cell_xml(row: int, column: int, value: Cell, *, numeric: bool = False) -> str:
    ref = f"{_column_name(column)}{row}"
    if value is None or value == "":
        return f'<c r="{ref}"/>'
    if numeric and _PLAIN_NUMBER.match(value):
        return f'<c r="{ref}"><v>{escape(value)}</v></c>'
    cleaned = plain_text(
        re.sub(r"\b(?:MET|RULE|FR|AUD|RM)-\d+:\s*|\b(?:MET|RULE|FR|AUD|RM)-\d+\b", "", value)
    )
    return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{escape(cleaned)}</t></is></c>'


def _sheet_xml(
    rows: list[list[Cell]],
    *,
    numeric_columns: set[int],
    rtl: bool,
    hyperlinks: list[tuple[str, str, str]] | None = None,
) -> str:
    """One worksheet: frozen header, filter, print titles, links."""
    body: list[str] = []
    for row_index, row in enumerate(rows, start=1):
        cells = "".join(
            _cell_xml(row_index, column, value, numeric=column in numeric_columns and row_index > 1)
            for column, value in enumerate(row)
        )
        body.append(f'<row r="{row_index}">{cells}</row>')
    last_column = _column_name(max((len(row) for row in rows), default=1) - 1)
    # Column widths from content (capped) so printed sheets stay readable.
    widths: list[int] = []
    for column in range(max((len(row) for row in rows), default=0)):
        longest = max(
            (len(row[column] or "") for row in rows if column < len(row)),
            default=10,
        )
        widths.append(max(12, min(64, longest + 2)))
    cols_xml = (
        "<cols>"
        + "".join(
            f'<col min="{index + 1}" max="{index + 1}" width="{width}" customWidth="1"/>'
            for index, width in enumerate(widths)
        )
        + "</cols>"
    )
    links_xml = ""
    if hyperlinks:
        entries = []
        for ref, target, display in hyperlinks:
            if target.startswith(("http://", "https://")):
                entries.append(
                    f"<hyperlink ref={quoteattr(ref)} r:id={quoteattr('rId' + ref)} "
                    f"display={quoteattr(display)}/>"
                )
            else:  # internal sheet link, e.g. Metrics!A1
                entries.append(
                    f"<hyperlink ref={quoteattr(ref)} location={quoteattr(target)} "
                    f"display={quoteattr(display)}/>"
                )
        links_xml = "<hyperlinks>" + "".join(entries) + "</hyperlinks>"
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheetViews><sheetView workbookViewId="0"{' rightToLeft="1"' if rtl else ""}>'
        '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
        "</sheetView></sheetViews>"
        + cols_xml
        + f'<autoFilter ref="A1:{last_column}{max(len(rows), 1)}"/>'
        "<sheetData>" + "".join(body) + "</sheetData>" + links_xml + "</worksheet>"
    )


def _sheet_rels(hyperlinks: list[tuple[str, str, str]]) -> str | None:
    external = [
        (ref, target) for ref, target, _ in hyperlinks if target.startswith(("http://", "https://"))
    ]
    if not external:
        return None
    entries = "".join(
        f'<Relationship Id="rId{ref}" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" '
        f'Target={quoteattr(target)} TargetMode="External"/>'
        for ref, target in external
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + entries
        + "</Relationships>"
    )


def bundle_to_xlsx(bundle: EvidenceBundle, *, language: str = "en") -> bytes:
    """Render `bundle` as an XLSX workbook (EN or UR titles, RTL for UR)."""
    urdu = language == "ur"
    sheets: list[tuple[str, list[list[Cell]], set[int], list[tuple[str, str, str]]]] = []

    cover: list[list[Cell]] = [
        ["field", "value"],
        ["company", bundle.company.name],
        ["sector", bundle.company.sector],
        ["market", bundle.company.market_code],
        ["report_created_at", bundle.report_created_at.isoformat()],
        ["exported_at", bundle.exported_at.isoformat()],
        [
            "custom_period",
            f"{bundle.period_start or 'earliest'} to {bundle.period_end or 'latest'}",
        ],
        ["freshness", bundle.freshness_note or "not recorded in this snapshot"],
        ["data_quality", bundle.quality_note or "not recorded in this snapshot"],
        ["notices", "; ".join(notice.replace("_", " ") for notice in bundle.notices)],
        ["language", "ur" if urdu else "en"],
        ["note", "Educational only. No advice, prediction, ranking or best company."],
    ]
    cover_links = [
        (f"A{len(cover) + 1}", "Sections!A1", "Sections"),
        (f"A{len(cover) + 2}", "Metrics!A1", "Metrics"),
        (f"A{len(cover) + 3}", "Peers!A1", "Peers"),
    ]
    cover += [["link", "Sections"], ["link", "Metrics"], ["link", "Peers"]]
    sheets.append(("Cover", cover, set(), cover_links))

    section_rows: list[list[Cell]] = [
        ["title", "kind", "status", "summary_or_reason", "evidence_refs", "as_of"]
    ]
    for section in bundle.sections:
        section_rows.append(
            [
                section.title_ur if urdu else section.title_en,
                plain_label(section.kind),
                plain_label(section.status),
                section.summary or section.reason,
                "; ".join(re.sub(r" v[0-9][0-9.]*$", "", ref) for ref in section.evidence_refs),
                section.freshness_as_of.isoformat() if section.freshness_as_of else "",
            ]
        )
    if len(section_rows) == 1:
        section_rows.append(
            ["snapshot predates section records", "", plain_label("not_available"), "", "", ""]
        )
    sheets.append(("Sections", section_rows, set(), []))

    metric_rows: list[list[Cell]] = [
        ["name", "period_end", "status", "value", "unit", "formula", "reason"]
    ]
    for metric in bundle.metrics:
        metric_rows.append(
            [
                metric.name,
                metric.period_end.isoformat(),
                plain_label(metric.status),
                metric.value or "",
                metric.unit,
                metric.formula,
                metric.reason,
            ]
        )
    sheets.append(("Metrics", metric_rows, {3}, []))

    chart_rows: list[list[Cell]] = [["name", "period_end", "value", "unit"]]
    for metric in bundle.metrics:
        if metric.status == "computed" and metric.value is not None:
            chart_rows.append(
                [metric.name, metric.period_end.isoformat(), metric.value, metric.unit]
            )
    sheets.append(("ChartData", chart_rows, {2}, []))

    finding_rows: list[list[Cell]] = [["name", "period_end", "triggered", "reason"]]
    for finding in bundle.findings:
        finding_rows.append(
            [
                finding.name,
                finding.period_end.isoformat(),
                plain_label("triggered" if finding.triggered else "not_triggered"),
                finding.reason,
            ]
        )
    sheets.append(("Findings", finding_rows, set(), []))

    peer_rows: list[list[Cell]] = [
        [
            "name",
            "status",
            "target_value",
            "peer_median",
            "peer_min",
            "peer_max",
            "eligible",
            "excluded",
            "minimum",
            "peer_ticker",
            "peer_value",
            "peer_status",
            "peer_reason",
            "normalization",
        ]
    ]
    if bundle.peers is not None:
        for comparison in bundle.peers.comparisons:
            base: list[Cell] = [
                comparison.name,
                plain_label(comparison.status),
                str(comparison.target_value) if comparison.target_value is not None else "",
                str(comparison.peer_median) if comparison.peer_median is not None else "",
                str(comparison.peer_min) if comparison.peer_min is not None else "",
                str(comparison.peer_max) if comparison.peer_max is not None else "",
                str(comparison.eligible_peer_count),
                str(comparison.excluded_peer_count),
                str(comparison.min_peers),
            ]
            if not comparison.peer_values:
                peer_rows.append(base + ["", "", "", "", comparison.normalization])
            for peer_value in comparison.peer_values:
                peer_rows.append(
                    base
                    + [
                        peer_value.ticker,
                        str(peer_value.value) if peer_value.value is not None else "",
                        plain_label(peer_value.status),
                        peer_value.reason,
                        comparison.normalization,
                    ]
                )
        for member in bundle.peers.cohort:
            peer_rows.append(
                [
                    member.name,
                    plain_label("included" if member.included else "excluded"),
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    member.ticker,
                    "",
                    member.sector,
                    "; ".join(member.reasons),
                    "; ".join(f"{c.criterion}={c.status}: {c.detail}" for c in member.criteria),
                ]
            )
    sheets.append(("Peers", peer_rows, {2, 3, 4, 5, 10}, []))

    refs: set[str] = set()
    for section in bundle.sections:
        refs.update(re.sub(r" v[0-9][0-9.]*$", "", ref) for ref in section.evidence_refs)
    for statement in bundle.validation.statements:
        suffix = statement.source_url or (
            f"(no permitted source link: {statement.link_reason})" if statement.link_reason else ""
        )
        refs.add(
            f"{statement.provider} {statement.filing_type} {statement.filing_reference} "
            f"period {statement.period_end.isoformat()} filed "
            f"{statement.filed_at.date().isoformat()} {suffix}".strip()
        )
    reference_rows: list[list[Cell]] = [["reference"]]
    reference_links: list[tuple[str, str, str]] = []
    for index, ref in enumerate(sorted(refs), start=2):
        reference_rows.append([ref])
        url_match = re.search(r"https?://\S+", ref)
        if url_match:
            reference_links.append((f"A{index}", url_match.group(0), ref[:80]))
    if len(reference_rows) == 1:
        reference_rows.append(["not available: no source reference in this snapshot"])
    sheets.append(("References", reference_rows, set(), reference_links))

    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        content_types = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" '
            'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        ]
        for index in range(1, len(sheets) + 1):
            content_types.append(
                f'<Override PartName="/xl/worksheets/sheet{index}.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.'
                'spreadsheetml.worksheet+xml"/>'
            )
        content_types.append("</Types>")
        archive.writestr("[Content_Types].xml", "".join(content_types))
        archive.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/'
            'relationships/officeDocument" '
            'Target="xl/workbook.xml"/>'
            "</Relationships>",
        )
        workbook_sheets = "".join(
            f'<sheet name={quoteattr(name)} sheetId="{index}" r:id="rId{index}"/>'
            for index, (name, _rows, _numeric, _links) in enumerate(sheets, start=1)
        )
        archive.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f"<sheets>{workbook_sheets}</sheets></workbook>",
        )
        workbook_rels = "".join(
            f'<Relationship Id="rId{index}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            f'Target="worksheets/sheet{index}.xml"/>'
            for index in range(1, len(sheets) + 1)
        )
        archive.writestr(
            "xl/_rels/workbook.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + workbook_rels
            + "</Relationships>",
        )
        for index, (_name, rows, numeric, links) in enumerate(sheets, start=1):
            archive.writestr(
                f"xl/worksheets/sheet{index}.xml",
                _sheet_xml(rows, numeric_columns=numeric, rtl=urdu, hyperlinks=links),
            )
            rels = _sheet_rels(links)
            if rels is not None:
                archive.writestr(f"xl/worksheets/_rels/sheet{index}.xml.rels", rels)
    return buffer.getvalue()
