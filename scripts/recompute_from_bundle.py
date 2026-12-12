#!/usr/bin/env python3
"""Recompute every metric in an evidence bundle and flag mismatches.

Usage (from the repo root):

    cd backend && uv run python ../scripts/recompute_from_bundle.py BUNDLE.json
    cd backend && uv run python ../scripts/recompute_from_bundle.py BUNDLE.json --json

The bundle is the JSON evidence export of one saved report snapshot
(`GET /api/v1/evidence/companies/{id}/reports/{id}/export.json`).
Every non-price metric is recomputed from the bundle's own inputs with
the real formula code (M3 `recompute_metric`) and compared with the
exported figure at the stored precision (6 decimal places, the same
comparison the provenance check uses). A tampered value, a tampered
input, a status that no longer follows from the inputs, a formula
version this code does not know, or an evidence result that disagrees
with the figure is flagged as a mismatch.

Price metrics (MET-020/021/022/023/025) consume the raw close, which
is withheld from exports under the provider non-display terms (D99):
they are reported as `not_recomputable_withheld_close` — never
guessed, never silently passed — after checking that the calculated
figure carries its price labelling (provider + as-of trade date) and
that no numeric share_price leaked into the bundle. A numeric
share_price anywhere is a hard mismatch.

Exit codes: 0 = no mismatches, 1 = mismatches found, 2 = the bundle
could not be read or parsed. Educational only; no advice is produced.
"""

from __future__ import annotations

import argparse
import json
import sys
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

# Run from anywhere: the backend package lives in ../backend.
_REPO_ROOT = Path(__file__).resolve().parent.parent
_BACKEND = _REPO_ROOT / "backend"
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from app.contracts.export_bundle import EvidenceBundle  # noqa: E402
from app.modules.m3_analysis.api import (  # noqa: E402
    FORMULA_VERSION,
    PRICE_METRIC_IDS,
    AnalysisDomainError,
    recompute_metric,
)

_STORED_SCALE = Decimal("0.000001")


def _matches_at_stored_precision(left: Decimal, right: Decimal) -> bool:
    try:
        return left.quantize(_STORED_SCALE, rounding=ROUND_HALF_UP) == right.quantize(
            _STORED_SCALE, rounding=ROUND_HALF_UP
        )
    except InvalidOperation:
        return False


def _inputs_by_role(metric: object) -> dict[str, dict[str, Decimal] | None]:
    """Decimal input maps per period role; price inputs never included."""
    roles: dict[str, dict[str, Decimal]] = {"current": {}, "prior": {}, "prior2": {}}
    for item in metric.inputs:  # type: ignore[attr-defined]
        if item.role == "price" or item.name == "share_price":
            continue
        try:
            roles[item.role][item.name] = Decimal(item.value)
        except InvalidOperation:
            continue
    return {
        "current": roles["current"],
        "prior": roles["prior"] or None,
        "prior2": roles["prior2"] or None,
    }


def check_bundle(bundle: EvidenceBundle) -> list[dict[str, str]]:
    """Return one verdict row per metric: ok / mismatch / not recomputable."""
    rows: list[dict[str, str]] = []
    for metric in bundle.metrics:
        row = {
            "figure_id": metric.figure_id,
            "metric_id": metric.metric_id,
            "period_end": metric.period_end.isoformat(),
            "status": metric.status,
            "value": metric.value or "",
            "verdict": "ok",
            "detail": "",
        }

        def flag(detail: str, row: dict[str, str] = row) -> None:
            row["verdict"] = "mismatch"
            row["detail"] = detail

        # A numeric raw close in the bundle is a D99 leak, full stop.
        leaked = [
            item
            for item in metric.inputs
            if item.name == "share_price" and item.value != "withheld"
        ]
        if leaked:
            flag("raw share_price present in bundle (D99 non-display breach)")
            rows.append(row)
            continue
        if metric.formula_version != FORMULA_VERSION:
            flag(
                f"formula version {metric.formula_version} != code {FORMULA_VERSION}; "
                "cannot recompute under a different version"
            )
            rows.append(row)
            continue
        # Evidence result must agree with the figure it supports.
        if metric.status == "computed" and metric.value is not None:
            try:
                evidence_value = Decimal(metric.evidence.result)
                figure_value = Decimal(metric.value)
            except InvalidOperation:
                flag("evidence result or figure value is not a number")
                rows.append(row)
                continue
            if not _matches_at_stored_precision(evidence_value, figure_value):
                flag(f"evidence result {metric.evidence.result} != figure {metric.value}")
                rows.append(row)
                continue
        elif metric.evidence.result != metric.status:
            flag(f"evidence result {metric.evidence.result} != status {metric.status}")
            rows.append(row)
            continue

        if metric.metric_id in PRICE_METRIC_IDS and metric.status == "computed":
            if metric.price_provenance is None:
                flag("computed price metric without price labelling (provider/as-of)")
            else:
                row["verdict"] = "not_recomputable_withheld_close"
                row["detail"] = (
                    f"raw close withheld (D99); provider "
                    f"{metric.price_provenance.provider}, as of "
                    f"{metric.price_provenance.trade_date.isoformat()}"
                )
            rows.append(row)
            continue

        inputs = _inputs_by_role(metric)
        try:
            status, value, reason = recompute_metric(
                metric.metric_id,
                current=inputs["current"] or {},
                prior=inputs["prior"],
                prior2=inputs["prior2"],
                sector=bundle.company.sector,
            )
        except AnalysisDomainError:
            flag(f"unknown metric id {metric.metric_id}")
            rows.append(row)
            continue
        if status != metric.status:
            flag(
                f"recomputed status {status} ({reason}) != exported {metric.status} "
                f"({metric.reason})"
            )
        elif status == "computed":
            if value is None or metric.value is None:
                flag("computed status without a value")
            elif not _matches_at_stored_precision(value, Decimal(metric.value)):
                flag(f"recomputed {value} != exported {metric.value}")
            else:
                row["detail"] = f"recomputed {value}"
        else:
            row["detail"] = f"recomputed status {status}"
        rows.append(row)
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("bundle", type=Path, help="path to the JSON evidence bundle")
    parser.add_argument("--json", action="store_true", help="print verdicts as JSON")
    args = parser.parse_args(argv)
    try:
        raw = args.bundle.read_text(encoding="utf-8")
        bundle = EvidenceBundle.model_validate_json(raw)
    except (OSError, ValueError) as exc:
        print(f"error: cannot read bundle {args.bundle}: {exc}", file=sys.stderr)
        return 2
    rows = check_bundle(bundle)
    mismatches = [row for row in rows if row["verdict"] == "mismatch"]
    not_recomputable = [row for row in rows if row["verdict"] == "not_recomputable_withheld_close"]
    if args.json:
        print(
            json.dumps(
                {
                    "report_id": bundle.report_id,
                    "company_id": bundle.company.company_id,
                    "metrics_checked": len(rows),
                    "mismatches": len(mismatches),
                    "not_recomputable_withheld_close": len(not_recomputable),
                    "rows": rows,
                },
                indent=2,
            )
        )
    else:
        for row in rows:
            print(
                f"{row['verdict']:36s} {row['figure_id']:32s} "
                f"{row['status']:18s} {row['value']:>16s}  {row['detail']}"
            )
        print(
            f"\n{len(rows)} metrics checked, {len(mismatches)} mismatch(es), "
            f"{len(not_recomputable)} not recomputable (raw close withheld, D99)."
        )
        if mismatches:
            print("MISMATCHES FOUND — the bundle does not recompute from its inputs.")
    return 1 if mismatches else 0


if __name__ == "__main__":
    raise SystemExit(main())
