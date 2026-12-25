#!/usr/bin/env python3
"""Deterministic FE-04 coverage builder (reporting utility, F33).

Reads inventory.json (195 frozen IDs) + an optional evidence manifest and
emits FE04_COVERAGE.json/.md. Same inputs -> byte-identical outputs.

Honesty rules (never weaken):
- Two passed case names never infer implementation completion or live
  connectivity. `frontend_status` and `integration_status` are therefore
  always UNVERIFIED here; completion/connectivity need a separate
  assessment this builder does not perform. The inventory's
  `previous_integration` is carried through only as a labelled
  historical field, never copied into the current integration status.
- Evidence is labelled HISTORICAL unless the manifest uses the current
  schema (schema_version 2 with run_id, source_fingerprint, build_id and
  per-case browser/locale/theme/viewport/mode). Historical evidence is
  preserved and labelled, never presented as current proof.
- Exact expected case keys `fe04.<id>.primary` / `fe04.<id>.recovery`
  only; duplicates, orphans, arbitrary routes/actions, unknown fields
  and malformed cases are rejected before anything is written.

Exit codes: 0 success, 2 invalid input. (1/3 are used by the execution
entry point verify.py for failed / unsupported-incomplete scopes.)
"""
import argparse, collections, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCHEMA_VERSION = 2
OUTCOMES = ("passed", "failed", "skipped", "blocked", "pending")
BROWSERS = ("chromium", "firefox", "webkit")
LOCALES = ("en", "ur")
THEMES = ("light", "dark")
VIEWPORTS = ("1440x900", "400x844")
MODES = ("unit", "screenshot", "scenario", "browser-smoke")
CASE_KEYS = {
    "id", "case_id", "title", "spec", "outcome", "duration_ms", "route",
    "trigger", "action", "browser", "locale", "theme", "viewport", "mode",
    "role",
}
SPEC_RE = re.compile(r"^frontend/(src/.+\.test\.tsx?|e2e/.+\.spec\.ts)$")


class InvalidInput(ValueError):
    pass


def expected_keys(item_id):
    return f"fe04.{item_id}.primary", f"fe04.{item_id}.recovery"


def allowed_routes(item):
    """Concrete routes a case for this task may claim to have observed."""
    routes = set()
    if item.get("workspace_slug"):
        routes.add(f"#/workspace/{item['workspace_slug']}")
    for token in re.findall(r"#[^\s,]+", item.get("current_route") or ""):
        if "<" not in token and ">" not in token:
            routes.add(token)
    return routes


def validate_case(case, item):
    if not isinstance(case, dict):
        raise InvalidInput(f"malformed evidence case: {case!r}")
    unknown = set(case) - CASE_KEYS
    if unknown:
        raise InvalidInput(f"evidence case {case.get('case_id')!r} has unknown fields {sorted(unknown)}")
    if case.get("id") != item["id"]:
        raise InvalidInput(f"orphan evidence case for id {case.get('id')!r}")
    primary, recovery = expected_keys(item["id"])
    if case.get("case_id") not in (primary, recovery):
        raise InvalidInput(
            f"{item['id']} case key {case.get('case_id')!r} is not an exact expected key "
            f"({primary} / {recovery})"
        )
    if case.get("outcome") not in OUTCOMES:
        raise InvalidInput(f"{case['case_id']} outcome {case.get('outcome')!r} not in {OUTCOMES}")
    action = case.get("action")
    if action is not None and action != case["case_id"].rsplit(".", 1)[1]:
        raise InvalidInput(f"{case['case_id']} arbitrary/mismatched action {action!r}")
    route = case.get("route")
    if route is not None and route not in allowed_routes(item):
        raise InvalidInput(f"{case['case_id']} arbitrary route {route!r} for task {item['id']}")
    trigger = case.get("trigger")
    if trigger is not None and trigger != item.get("current_route"):
        raise InvalidInput(f"{case['case_id']} arbitrary trigger {trigger!r} for task {item['id']}")
    for field, vocab in (("browser", BROWSERS), ("locale", LOCALES),
                         ("theme", THEMES), ("viewport", VIEWPORTS), ("mode", MODES)):
        if case.get(field) is not None and case[field] not in vocab:
            raise InvalidInput(f"{case['case_id']} invalid {field} {case[field]!r}")
    if case.get("spec") is not None and not SPEC_RE.match(str(case["spec"])):
        raise InvalidInput(f"{case['case_id']} spec {case['spec']!r} is not a repo test path")
    duration = case.get("duration_ms")
    if duration is not None and (not isinstance(duration, (int, float)) or duration < 0):
        raise InvalidInput(f"{case['case_id']} invalid duration_ms {duration!r}")


def manifest_meta(manifest):
    """Return (evidence metadata dict or None, is_current). Reject unlabelled evidence."""
    if manifest is None:
        return None, False
    if not isinstance(manifest, dict) or not isinstance(manifest.get("cases"), list):
        raise InvalidInput("evidence manifest must be an object with a cases list")
    if manifest.get("schema_version") == SCHEMA_VERSION:
        for field in ("run_id", "source_fingerprint", "build_id"):
            if not manifest.get(field):
                raise InvalidInput(f"current-schema manifest missing {field}; cannot claim current evidence")
        return {
            "historical": False,
            "schema_version": SCHEMA_VERSION,
            "run_id": manifest["run_id"],
            "source_fingerprint": manifest["source_fingerprint"],
            "build_id": manifest["build_id"],
            "mode": manifest.get("mode"),
        }, True
    if manifest.get("run") and manifest.get("mode"):
        # Legacy manifest: preserved and labelled historical, never current.
        return {
            "historical": True,
            "schema_version": manifest.get("schema_version", 1),
            "run": manifest["run"],
            "mode": manifest["mode"],
        }, False
    raise InvalidInput("evidence manifest is unlabelled (no current schema, no historical run/mode); refusing to guess its status")


def evidence_status(cases, meta):
    if not cases:
        return "PENDING"
    if any(c["outcome"] != "passed" for c in cases):
        return "INCOMPLETE"
    keys = {c["case_id"] for c in cases}
    item_id = cases[0]["id"]
    if set(expected_keys(item_id)) != keys:
        return "INCOMPLETE"  # missing primary or missing recovery
    if meta and meta.get("historical"):
        return "HISTORICAL"
    if meta and not meta.get("historical"):
        return "VERIFIED"
    return "INCOMPLETE"


def build(inv, manifest):
    if not isinstance(inv, dict) or not isinstance(inv.get("items"), list):
        raise InvalidInput("inventory must be an object with an items list")
    items = inv["items"]
    ids = [i.get("id") for i in items]
    if len(ids) != 195 or len(set(ids)) != 195:
        raise InvalidInput(f"inventory must hold 195 distinct IDs, got {len(ids)} ({len(set(ids))} distinct)")
    meta, is_current = manifest_meta(manifest)
    by_id = {i["id"]: i for i in items}
    cases = {}
    seen_keys = set()
    for case in (manifest or {}).get("cases", []):
        if not isinstance(case, dict) or case.get("id") not in by_id:
            raise InvalidInput(f"orphan evidence case for unknown id {case.get('id') if isinstance(case, dict) else case!r}")
        validate_case(case, by_id[case["id"]])
        if case["case_id"] in seen_keys:
            raise InvalidInput(f"duplicate evidence case {case['case_id']!r}")
        seen_keys.add(case["case_id"])
        if is_current:
            for field in ("browser", "locale", "theme", "viewport", "mode"):
                if case.get(field) is None:
                    raise InvalidInput(f"current evidence case {case['case_id']} missing {field}; scope is not reflected")
        cases.setdefault(case["id"], []).append(case)
    rows = []
    for item in items:
        cs = sorted(cases.get(item["id"], []), key=lambda c: c["case_id"])
        primary, recovery = expected_keys(item["id"])
        rows.append({
            **item,
            "primary_key": primary,
            "recovery_key": recovery,
            # Never inferred from case names; see module docstring.
            "frontend_status": "UNVERIFIED",
            "integration_status": "UNVERIFIED",
            "evidence_status": evidence_status(cs, meta),
            "test_cases": cs,
        })
    counts = {
        "total": len(rows),
        "WORK": sum(r["batch"] == "WORK" for r in rows),
        "CHECK": sum(r["batch"] == "CHECK" for r in rows),
        "frontend": dict(sorted(collections.Counter(r["frontend_status"] for r in rows).items())),
        "integration": dict(sorted(collections.Counter(r["integration_status"] for r in rows).items())),
        "evidence": dict(sorted(collections.Counter(r["evidence_status"] for r in rows).items())),
    }
    return {
        "schema_version": SCHEMA_VERSION,
        "baseline_sha": inv["baseline_sha"],
        "denominator": 195,
        "evidence": meta,
        "counts": counts,
        "items": rows,
    }


def render_md(cov):
    meta = cov["evidence"]
    if meta is None:
        evidence_line = "Evidence: none supplied; every row is PENDING/UNVERIFIED."
    elif meta["historical"]:
        evidence_line = (
            f"Evidence: HISTORICAL record (run {meta['run']}, mode: {meta['mode']}). "
            "Preserved and labelled historical; it is not current proof and confers no fresh pass."
        )
    else:
        evidence_line = (
            f"Evidence: current-schema run {meta['run_id']} "
            f"(source fingerprint {meta['source_fingerprint']}, build {meta['build_id']})."
        )
    lines = [
        "# FE-04 coverage (generated by build_coverage.py; do not hand-edit)",
        "",
        f"Baseline `{cov['baseline_sha']}`. Denominator 195 = 105 WORK + 90 CHECK.",
        evidence_line,
        "Frontend and integration status are UNVERIFIED for every row: this builder "
        "never infers completion or live connectivity from case names, and the "
        "'historical previous integration' column is a dated record, not current proof.",
        f"Counts: `{json.dumps(cov['counts'], sort_keys=True)}`",
        "",
        "| ID | Task | Batch | Historical previous integration | Frontend | Integration | Evidence | Route |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in cov["items"]:
        route = f"#/workspace/{r['workspace_slug']}" if r.get("workspace_slug") else r["current_route"]
        lines.append(
            f"| {r['id']} | {r['task']} | {r['batch']} | {r['previous_integration']} (historical) "
            f"| {r['frontend_status']} | {r['integration_status']} | {r['evidence_status']} | {route} |"
        )
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build deterministic FE-04 coverage from inventory + evidence manifest.")
    ap.add_argument("--out-dir", default=str(HERE))
    ap.add_argument("--manifest", default=str(HERE / "evidence-manifest.json"),
                    help="evidence manifest path, or 'none' for no evidence")
    ap.add_argument("--inventory", default=str(HERE / "inventory.json"))
    a = ap.parse_args(argv)
    try:
        inv = json.loads(Path(a.inventory).read_text())
        if a.manifest == "none":
            man = None
        elif Path(a.manifest).exists():
            man = json.loads(Path(a.manifest).read_text())
        else:
            raise InvalidInput(f"manifest not found: {a.manifest} (pass --manifest none for no evidence)")
        cov = build(inv, man)
    except (InvalidInput, json.JSONDecodeError, OSError, KeyError) as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 2
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "FE04_COVERAGE.json").write_text(
        json.dumps(cov, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
    (out / "FE04_COVERAGE.md").write_text(render_md(cov))
    print(json.dumps(cov["counts"], sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
