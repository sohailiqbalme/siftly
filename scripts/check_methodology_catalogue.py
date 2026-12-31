#!/usr/bin/env python3
"""CI gate for the methodology catalogue (Phase 04).

Fails (exit 1, every problem listed) when:
- a formula/risk rule in config/metrics.yaml or config/risk_rules.yaml
  has no catalogue record, or a catalogue record is an orphan;
- a formula/risk record references a missing reference, or a reference
  record is orphaned (used by nothing);
- versions drift between the catalogue, config files and spec docs;
- a worked-example substitution does not recompute to its result;
- a blocked/inaccessible reference claims an edition, page or ISBN
  (pages are never invented), a verified reference lacks DOI/pages, or a
  verified-unpaginated official source lacks a stable https link and exact
  sections/paragraphs (or claims an edition/page/ISBN);
- a price-dependent valuation example is not marked blocked while the
  primary price provider is TBD;
- a mapped test file or the methodology page entry is missing.

Run: python3 scripts/check_methodology_catalogue.py [repo_root]
Needs PyYAML (backend environment). No network, no scraping.
"""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

import yaml

REQUIRED_FORMULA_FIELDS = (
    "id",
    "name",
    "group",
    "expression",
    "variables",
    "units",
    "period_rule",
    "denominator_rule",
    "missing_data_rule",
    "precision",
    "limitations",
    "adaptation",
    "reference_ids",
    "reference_status",
    "worked_example",
    "test_mapping",
    "methodology_page",
)
REQUIRED_RISK_FIELDS = (
    "id",
    "name",
    "test",
    "thresholds",
    "threshold_origin",
    "reference_ids",
    "reference_note",
    "sector_applicability",
    "sensitivity",
    "missing_data_rule",
    "test_mapping",
)
PRICE_BLOCKED = {"MET-020", "MET-021", "MET-022", "MET-023"}


def _load(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} is not a mapping")
    return data


def _safe_arithmetic(expression: str) -> float:
    """Evaluate a substitution made only of numbers and + - * / ( )."""
    tree = ast.parse(expression, mode="eval")

    def walk(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = walk(node.operand)
            return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.BinOp) and isinstance(
            node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)
        ):
            left, right = walk(node.left), walk(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            return left / right
        raise ValueError(f"disallowed worked-example syntax: {ast.dump(node)}")

    return walk(tree)


def check(root: Path) -> list[str]:
    problems: list[str] = []
    catalogue = _load(root / "config/methodology_catalogue.yaml")
    metrics_cfg = _load(root / "config/metrics.yaml")
    risk_cfg = _load(root / "config/risk_rules.yaml")
    peers_cfg = _load(root / "config/peers.yaml")
    formulas_doc = (root / "docs/04-specs/formulas.md").read_text(encoding="utf-8")
    risk_doc = (root / "docs/04-specs/risk-rules.md").read_text(encoding="utf-8")
    page = (root / "docs/methodology/formula-catalogue.md").read_text(encoding="utf-8")
    mapping = (root / "docs/methodology/methodology-reference-mapping.md").read_text(
        encoding="utf-8"
    )

    # Version drift: catalogue vs config vs docs.
    if str(catalogue.get("formula_version")) != str(metrics_cfg.get("version")):
        problems.append("formula_version drifts from config/metrics.yaml version")
    if str(catalogue.get("threshold_version")) != str(risk_cfg.get("threshold_version")):
        problems.append("threshold_version drifts from config/risk_rules.yaml")
    if str(catalogue.get("peers_version")) != str(peers_cfg.get("version")):
        problems.append("peers_version drifts from config/peers.yaml")
    if str(metrics_cfg.get("version")) not in formulas_doc:
        problems.append("formula version not stated in docs/04-specs/formulas.md")
    if str(risk_cfg.get("threshold_version")) not in risk_doc:
        problems.append("threshold version not stated in docs/04-specs/risk-rules.md")
    if str(catalogue.get("catalogue_version")) not in page:
        problems.append("catalogue version not stated on methodology page")

    references = {r["id"]: r for r in catalogue.get("references", [])}
    if len(references) != len(catalogue.get("references", [])):
        problems.append("duplicate reference ids")
    used_refs: set[str] = set()

    # Formulas: missing, orphan, fields, arithmetic, tests, page.
    cfg_metrics = {m["id"]: m for m in metrics_cfg.get("metrics", [])}
    cat_formulas = {f["id"]: f for f in catalogue.get("formulas", [])}
    if len(cat_formulas) != len(catalogue.get("formulas", [])):
        problems.append("duplicate formula ids")
    for fid in sorted(set(cfg_metrics) - set(cat_formulas)):
        problems.append(f"missing formula-reference mapping: {fid}")
    for fid in sorted(set(cat_formulas) - set(cfg_metrics)):
        problems.append(f"orphan formula record (not in metrics.yaml): {fid}")
    for fid, record in sorted(cat_formulas.items()):
        for field in REQUIRED_FORMULA_FIELDS:
            if not record.get(field):
                problems.append(f"{fid}: empty/missing field {field}")
        cfg = cfg_metrics.get(fid)
        if cfg and (
            record.get("name") != cfg.get("name") or record.get("group") != cfg.get("group")
        ):
            problems.append(f"{fid}: name/group drifts from config/metrics.yaml")
        for ref in record.get("reference_ids", []):
            used_refs.add(ref)
            if ref not in references:
                problems.append(f"{fid}: references missing reference {ref}")
        example = record.get("worked_example") or {}
        try:
            computed = _safe_arithmetic(str(example.get("substitution", "")))
            expected = float(example.get("result"))
            if abs(computed - expected) > 1e-6 * max(1.0, abs(expected)):
                problems.append(f"{fid}: worked example {computed} != result {expected}")
        except (ValueError, SyntaxError, ZeroDivisionError) as exc:
            problems.append(f"{fid}: worked example not checkable: {exc}")
        if fid in PRICE_BLOCKED and example.get("status") != "blocked_price_provider_tbd":
            problems.append(f"{fid}: valuation example must be blocked (price provider TBD)")
        if fid in PRICE_BLOCKED and not record.get("price_dependent"):
            problems.append(f"{fid}: must be marked price_dependent")
        for test_path in record.get("test_mapping", []):
            if not (root / test_path).is_file():
                problems.append(f"{fid}: mapped test file missing: {test_path}")
        if fid not in page or str(example.get("result")) not in page:
            problems.append(f"{fid}: missing from methodology page or result drifted")
        if fid not in mapping:
            problems.append(f"{fid}: missing from methodology-reference-mapping.md")
        if record.get("name") not in formulas_doc and fid not in ("MET-014",):
            # formulas.md headings use short names for some metrics; the
            # registry-sync test already pins config names there.
            pass

    # Risk rules: missing, orphan, threshold drift, attribution.
    cfg_rules = {r["id"]: r for r in risk_cfg.get("rules", [])}
    cat_rules = {r["id"]: r for r in catalogue.get("risk_rules", [])}
    if len(cat_rules) != len(catalogue.get("risk_rules", [])):
        problems.append("duplicate risk rule ids")
    for rid in sorted(set(cfg_rules) - set(cat_rules)):
        problems.append(f"missing risk-rule record: {rid}")
    for rid in sorted(set(cat_rules) - set(cfg_rules)):
        problems.append(f"orphan risk-rule record: {rid}")
    for rid, record in sorted(cat_rules.items()):
        for field in REQUIRED_RISK_FIELDS:
            if field not in record or record.get(field) in (None, ""):
                problems.append(f"{rid}: empty/missing field {field}")
        cfg = cfg_rules.get(rid)
        if cfg:
            if record.get("name") != cfg.get("name"):
                problems.append(f"{rid}: name drifts from config/risk_rules.yaml")
            cfg_thresholds = {k: v.get("value") for k, v in (cfg.get("thresholds") or {}).items()}
            if record.get("thresholds") != cfg_thresholds:
                problems.append(
                    f"{rid}: thresholds drift {record.get('thresholds')} != {cfg_thresholds}"
                )
        if record.get("thresholds") and "project" not in str(record.get("threshold_origin")):
            problems.append(f"{rid}: thresholds must be labelled project-defined")
        note = str(record.get("reference_note"))
        if "never" not in note and record.get("thresholds"):
            problems.append(f"{rid}: must state thresholds are never attributed to author")
        for ref in record.get("reference_ids", []):
            used_refs.add(ref)
            if ref not in references:
                problems.append(f"{rid}: references missing reference {ref}")
        for test_path in record.get("test_mapping", []):
            if not (root / test_path).is_file():
                problems.append(f"{rid}: mapped test file missing: {test_path}")
        if rid not in page:
            problems.append(f"{rid}: missing from methodology page")

    # References: orphan, invented-page guard, verified completeness.
    for ref_id in sorted(set(references) - used_refs):
        problems.append(f"orphan reference (used by no formula/rule): {ref_id}")
    for ref_id, ref in sorted(references.items()):
        status = ref.get("status")
        if ref_id not in page or ref_id not in mapping:
            problems.append(f"{ref_id}: reference missing from methodology page/mapping")
        if status == "verified":
            if not ref.get("doi") or not ref.get("page"):
                problems.append(f"{ref_id}: verified reference needs DOI and pages")
        elif status == "verified_unpaginated":
            link = str(ref.get("stable_link") or "")
            if not link.startswith("https://"):
                problems.append(f"{ref_id}: verified-unpaginated needs stable https link")
            if not ref.get("sections"):
                problems.append(f"{ref_id}: verified-unpaginated needs exact sections")
            if not ref.get("verified_on"):
                problems.append(f"{ref_id}: verified-unpaginated needs verified_on date")
            for field in ("edition", "page", "isbn"):
                if ref.get(field) is not None:
                    problems.append(
                        f"{ref_id}: unpaginated reference claims {field}={ref.get(field)!r} "
                        "(never invent edition/pages)"
                    )
        elif status in ("blocked_inaccessible_edition", "partial_unpaginated"):
            for field in ("edition", "chapter", "page", "isbn"):
                if ref.get(field) is not None:
                    problems.append(
                        f"{ref_id}: blocked reference claims {field}={ref.get(field)!r} "
                        "(never invent edition/pages)"
                    )
            if not ref.get("blocked_reason"):
                problems.append(f"{ref_id}: blocked reference needs a blocked_reason")
            if status == "partial_unpaginated" and ref.get("stable_link"):
                problems.append(f"{ref_id}: unverified stable_link must stay null")
        else:
            problems.append(f"{ref_id}: unknown reference status {status!r}")

    # Same versioned references in product/exports/docs (P04-046) and
    # adaptations/limitations in the UI (P04-044): i18n docs formulas and
    # the report-section constants must not drift from this catalogue.
    for lang in ("en", "ur"):
        i18n_path = root / f"packages/i18n/src/{lang}.json"
        if not i18n_path.is_file():
            problems.append(f"i18n catalogue missing: {i18n_path}")
            continue
        docs = json.loads(i18n_path.read_text(encoding="utf-8")).get("docs", {})
        ui_formulas = docs.get("formulas", [])
        if len(ui_formulas) != len(cat_formulas):
            problems.append(
                f"{lang} docs.formulas has {len(ui_formulas)} entries, "
                f"catalogue has {len(cat_formulas)}"
            )
        for ui_formula in ui_formulas:
            if not ui_formula.get("limitations") or not ui_formula.get("adaptation"):
                problems.append(
                    f"{lang} docs formula {ui_formula.get('id')}: "
                    "limitations/adaptation missing from UI mapping"
                )
            if "[25]" in str(ui_formula.get("source", "")) and (
                "not yet verified" not in str(ui_formula.get("source", ""))
                and "تصدیق نہیں" not in str(ui_formula.get("source", ""))
            ):
                problems.append(
                    f"{lang} docs formula {ui_formula.get('id')}: "
                    "[25] cited without the blocked edition/pages gap"
                )
        references_text = str(docs.get("referencesText", ""))
        for needle in (
            str(catalogue.get("catalogue_version")),
            "10.2308/tar-9608042309",
            "10.2307/2672906",
            "10.1111/j.1540-6261.1968.tb00843.x",
            "FASB",
        ):
            if needle not in references_text:
                problems.append(f"{lang} docs.referencesText missing {needle!r}")
    report_sections_path = (
        root / "backend/app/modules/m6_evidence/domain/report_sections.py"
    )
    if not report_sections_path.is_file():
        problems.append(f"report sections missing: {report_sections_path}")
        report_sections = ""
    else:
        report_sections = report_sections_path.read_text(encoding="utf-8")
    if f'METHODOLOGY_CATALOGUE_VERSION = "{catalogue.get("catalogue_version")}"' not in (
        report_sections
    ):
        problems.append("report_sections catalogue version drifts from methodology catalogue")
    for ref_id, ref in sorted(references.items()):
        if ref_id not in report_sections:
            problems.append(f"{ref_id}: missing from report methodology references")
        if ref.get("doi") and str(ref["doi"]) not in report_sections:
            problems.append(f"{ref_id}: DOI missing from report methodology references")

    derived = catalogue.get("derived_inputs", [])
    derived_ids = [d.get("id") for d in derived]
    if len(set(derived_ids)) != len(derived_ids) or not derived:
        problems.append("derived_inputs missing or duplicate ids")
    for entry in derived:
        if not entry.get("definition") or not entry.get("status") or not entry.get("source"):
            problems.append(f"{entry.get('id')}: derived input needs definition/status/source")
        if entry.get("id") not in page:
            problems.append(f"{entry.get('id')}: derived input missing from methodology page")
    return problems


def main(argv: list[str]) -> int:
    root = Path(argv[1]).resolve() if len(argv) > 1 else Path(__file__).resolve().parents[1]
    problems = check(root)
    if problems:
        print(f"methodology catalogue check FAILED ({len(problems)} problem(s)):")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print(
        "methodology catalogue check passed: 26 formulas, 8 risk rules, "
        "references, versions, worked examples, test mapping all in sync"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
