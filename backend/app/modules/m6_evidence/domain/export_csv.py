# m6_evidence — flat CSV rendering of an evidence bundle (T7).

"""One row per figure input (figure columns repeated), plus one row for
a figure with no inputs, so the CSV opens cleanly in a spreadsheet and
filters by metric, period or filing. The JSON bundle stays the full
record (validation, peers, notices); the CSV carries figures, formula
ids/versions, inputs with source filing/period/filed date, and rule
findings with threshold versions. The raw close is never a cell: the
share_price input value is the withheld marker (D99).
"""

import csv
import io

from app.contracts.export_bundle import EvidenceBundle

CSV_COLUMNS = (
    "section",
    "figure_id",
    "id",
    "name",
    "period_end",
    "status_or_label",
    "value",
    "unit",
    "formula",
    "version",
    "threshold_version",
    "input_name",
    "input_value",
    "input_role",
    "source_filing",
    "input_period_end",
    "filed_at",
    "provider",
    "source_concept",
)


def _safe_cell(text: str) -> str:
    """Neutralise spreadsheet formula injection in free-text cells."""
    if text[:1] in ("=", "+", "@", "\t", "\r"):
        return "'" + text
    return text


def bundle_to_csv(bundle: EvidenceBundle) -> str:
    """Render `bundle` as CSV text with a header row (UTF-8, LF endings)."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(CSV_COLUMNS)
    for metric in bundle.metrics:
        base = [
            "metric",
            metric.figure_id,
            metric.metric_id,
            _safe_cell(metric.name),
            metric.period_end.isoformat(),
            metric.status,
            metric.value or "",
            metric.unit,
            _safe_cell(metric.formula),
            metric.formula_version,
            "",
        ]
        if not metric.inputs:
            writer.writerow(base + ["", "", "", "", "", "", "", ""])
        for item in metric.inputs:
            writer.writerow(
                base
                + [
                    item.name,
                    item.value,
                    item.role,
                    item.source_filing,
                    item.period_end.isoformat() if item.period_end else "",
                    item.filed_at.isoformat() if item.filed_at else "",
                    item.provider,
                    _safe_cell(item.source_concept),
                ]
            )
    for finding in bundle.findings:
        base = [
            "finding",
            finding.figure_id,
            finding.rule_id,
            _safe_cell(finding.name),
            finding.period_end.isoformat(),
            finding.label,
            "triggered" if finding.triggered else "not_triggered",
            "",
            _safe_cell(finding.evidence.formula),
            finding.evidence.version,
            finding.threshold_version,
        ]
        if not finding.inputs:
            writer.writerow(base + ["", "", "", "", "", "", "", ""])
        for item in finding.inputs:
            writer.writerow(
                base
                + [
                    item.name,
                    item.value,
                    item.role,
                    item.source_filing,
                    item.period_end.isoformat() if item.period_end else "",
                    item.filed_at.isoformat() if item.filed_at else "",
                    item.provider,
                    _safe_cell(item.source_concept),
                ]
            )
    return buffer.getvalue()
