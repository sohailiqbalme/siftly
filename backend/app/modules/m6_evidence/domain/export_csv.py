# m6_evidence — flat CSV rendering of an evidence bundle (T7).

"""One row per figure input (figure columns repeated), plus one row for
a figure with no inputs, so the CSV opens cleanly in a spreadsheet and
filters by metric, period or filing. The JSON bundle stays the full
record (validation, peers, notices); the CSV carries figures, formula
ids/versions, inputs with source filing/period/filed date, and rule
findings with threshold versions. The raw close is never a cell: the
share_price input value is the withheld marker (D99).

Every cell passes through `_safe_cell` at the write boundary
(AUD-034): no text cell — name, value, input value, filing, provider,
concept, or any other column — can start a spreadsheet formula.
"""

import csv
import io
import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from _csv import Writer as CsvWriter

from app.contracts.export_bundle import EvidenceBundle
from app.modules.m6_evidence.domain.plain_labels import plain_label

# Human/machine-readable download: internal figure/metric/rule ids
# and versions never print (P03-044); the JSON bundle behind login
# remains the secured technical record (P03-045).
CSV_COLUMNS = (
    "section",
    "name",
    "period_end",
    "status_or_label",
    "value",
    "unit",
    "formula",
    "input_name",
    "input_value",
    "input_role",
    "source_filing",
    "input_period_end",
    "filed_at",
    "provider",
    "source_concept",
    "source_url",
    "link_note",
)

# A plain signed decimal, and nothing else: "-1000", "-0.12", "-.5",
# "-1.5e-3". Such a cell is a number a spreadsheet may read as a
# number; anything else starting with "-" ("-1+1", "- 1", "--1",
# "-2+3+cmd|...") is formula-shaped text and is neutralised.
_PLAIN_NUMBER = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")

# Leading characters a spreadsheet can treat as a formula start.
# "|" and "%" are included for older spreadsheet importers.
_FORMULA_STARTERS = ("=", "+", "-", "@", "|", "%")


def _safe_cell(text: str) -> str:
    """Neutralise spreadsheet formula injection in any text cell.

    A leading apostrophe forces the cell to be read as text. The check
    looks past leading whitespace/control characters, which some
    spreadsheet importers strip before deciding a cell is a formula
    ("  =1+1", "\\t=1+1"). A plain number — in particular a plain
    negative figure or input value such as "-0.12" — is preserved
    exactly, so exported figures stay numeric and recomputable.
    """
    if not text:
        return text
    if _PLAIN_NUMBER.match(text):
        return text
    stripped = text.lstrip(" \t\r\n\v\f")
    if text[:1] in ("\t", "\r", "\n") or stripped[:1] in _FORMULA_STARTERS:
        return "'" + text
    return text


_INTERNAL_CODE = re.compile(r"\b(?:MET|RULE|FR|AUD|RM)-\d+:\s*|\b(?:MET|RULE|FR|AUD|RM)-\d+\b")


def _write_row(writer: "CsvWriter", row: list[str]) -> None:
    """Write one row neutralised and internal-code-free (P03-044)."""
    writer.writerow([_safe_cell(_INTERNAL_CODE.sub("", cell)) for cell in row])


def bundle_to_csv(bundle: EvidenceBundle) -> str:
    """Render `bundle` as CSV text with a header row (UTF-8, LF endings)."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(CSV_COLUMNS)
    for metric in bundle.metrics:
        base = [
            "metric",
            metric.name,
            metric.period_end.isoformat(),
            plain_label(metric.status),
            metric.value or "",
            metric.unit,
            metric.formula,
        ]
        if not metric.inputs:
            _write_row(writer, base + ["", "", "", "", "", "", "", "", "", ""])
        for item in metric.inputs:
            _write_row(
                writer,
                base
                + [
                    item.name,
                    item.value,
                    item.role,
                    item.source_filing,
                    item.period_end.isoformat() if item.period_end else "",
                    item.filed_at.isoformat() if item.filed_at else "",
                    item.provider,
                    item.source_concept,
                    item.source_url,
                    item.link_reason,
                ],
            )
    for finding in bundle.findings:
        base = [
            "finding",
            finding.name,
            finding.period_end.isoformat(),
            plain_label(finding.label),
            plain_label("triggered" if finding.triggered else "not_triggered"),
            "",
            finding.evidence.formula,
        ]
        if not finding.inputs:
            _write_row(writer, base + ["", "", "", "", "", "", "", "", "", ""])
        for item in finding.inputs:
            _write_row(
                writer,
                base
                + [
                    item.name,
                    item.value,
                    item.role,
                    item.source_filing,
                    item.period_end.isoformat() if item.period_end else "",
                    item.filed_at.isoformat() if item.filed_at else "",
                    item.provider,
                    item.source_concept,
                    item.source_url,
                    item.link_reason,
                ],
            )
    # Peer comparisons (downloadable comparison with evidence, P05-031):
    # one row per peer value plus the median/range on the base columns.
    if bundle.peers is not None:
        for comparison in bundle.peers.comparisons:
            base = [
                "peer",
                comparison.name,
                "",
                plain_label(comparison.status),
                str(comparison.peer_median) if comparison.peer_median is not None else "",
                "",
                comparison.evidence.formula,
            ]
            if not comparison.peer_values:
                _write_row(writer, base + ["", "", "", "", "", "", "", "", "", ""])
            for peer_value in comparison.peer_values:
                _write_row(
                    writer,
                    base
                    + [
                        peer_value.ticker,
                        str(peer_value.value) if peer_value.value is not None else "",
                        plain_label(peer_value.status),
                        peer_value.reason,
                        peer_value.period_end.isoformat() if peer_value.period_end else "",
                        "",
                        peer_value.sector,
                        ",".join(peer_value.flags),
                        "",
                        "",
                    ],
                )
    # Report sections (P06): status/reason per section, fact vs scenario.
    for section in bundle.sections:
        _write_row(
            writer,
            [
                "report_section",
                section.title_en,
                section.freshness_as_of.isoformat() if section.freshness_as_of else "",
                plain_label(section.status),
                "",
                "",
                section.summary or section.reason,
                plain_label(section.kind),
                "",
                "",
                "; ".join(section.evidence_refs),
                "",
                "",
                "",
                section.title_ur,
                "",
                "",
            ],
        )
    return buffer.getvalue()
