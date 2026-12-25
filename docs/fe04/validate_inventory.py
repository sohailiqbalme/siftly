#!/usr/bin/env python3
"""FE-04 validator: inventory integrity + evidence honesty (F33).

Independent of build_coverage.py: every status and aggregate is
recomputed here from the inventory and the recorded cases, so a forged
or hand-edited coverage file fails even if it was produced by a broken
builder. Rejects, among others: wrong/non-distinct expected case keys,
arbitrary routes/actions, wrong evidence status, copied integration
labels, completion inferred from two case names, missing recovery,
duplicate/orphan/failed/skipped cases presented as verified, stale
baseline, unlabelled evidence and forged aggregate counts.

Malformed input is reported as failures, never a crash.
Exit codes: 0 valid, 1 validation failed, 2 invalid request/unreadable.
Validation is structural only: it executes nothing and confers no
fresh pass and no product acceptance.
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
TOP_KEYS = {"schema_version", "baseline_sha", "denominator", "evidence", "counts", "items"}
ROW_EXTRA_KEYS = {"primary_key", "recovery_key", "frontend_status",
                  "integration_status", "evidence_status", "test_cases"}
SPEC_RE = re.compile(r"^frontend/(src/.+\.test\.tsx?|e2e/.+\.spec\.ts)$")


def _expected_keys(item_id):
    return f"fe04.{item_id}.primary", f"fe04.{item_id}.recovery"


def _allowed_routes(item):
    routes = set()
    if item.get("workspace_slug"):
        routes.add(f"#/workspace/{item['workspace_slug']}")
    for token in re.findall(r"#[^\s,]+", item.get("current_route") or ""):
        if "<" not in token and ">" not in token:
            routes.add(token)
    return routes


def _expected_evidence_status(cases, meta, item_id):
    if not cases:
        return "PENDING"
    if any(not isinstance(c, dict) or c.get("outcome") != "passed" for c in cases):
        return "INCOMPLETE"
    if {c.get("case_id") for c in cases} != set(_expected_keys(item_id)):
        return "INCOMPLETE"
    if isinstance(meta, dict) and meta.get("historical") is True:
        return "HISTORICAL"
    if isinstance(meta, dict) and meta.get("historical") is False:
        return "VERIFIED"
    return "INCOMPLETE"


def validate(cov, inv):
    fails = []
    if not isinstance(cov, dict):
        return ["coverage is not an object"]
    if not isinstance(inv, dict) or not isinstance(inv.get("items"), list):
        return ["inventory is not an object with an items list"]
    if set(cov) != TOP_KEYS:
        fails.append(f"top-level keys {sorted(cov)} != {sorted(TOP_KEYS)} "
                     "(legacy/unlabelled coverage must be regenerated, not trusted as current)")
    if cov.get("schema_version") != SCHEMA_VERSION:
        fails.append(f"schema_version {cov.get('schema_version')!r} != {SCHEMA_VERSION} (stale coverage schema)")
    if cov.get("baseline_sha") != inv.get("baseline_sha"):
        fails.append("stale baseline SHA")
    if cov.get("denominator") != 195:
        fails.append(f"denominator {cov.get('denominator')!r} != 195")
    rows = cov.get("items")
    if not isinstance(rows, list):
        return fails + ["items is not a list"]
    want_items = inv["items"]
    want_ids = [i.get("id") for i in want_items]
    ids = [r.get("id") if isinstance(r, dict) else None for r in rows]
    if len(ids) != 195:
        fails.append(f"total {len(ids)} != 195")
    if ids != want_ids:
        fails.append("ID sequence mismatch vs inventory (missing, duplicate, extra or reordered IDs)")
    dup = [k for k, v in collections.Counter(ids).items() if v > 1]
    if dup:
        fails.append(f"duplicate IDs {dup}")

    meta = cov.get("evidence")
    if meta is not None:
        if not isinstance(meta, dict) or not isinstance(meta.get("historical"), bool):
            fails.append("evidence metadata must label historical true/false")
            meta = None
        elif meta["historical"] is False:
            for field in ("run_id", "source_fingerprint", "build_id"):
                if not meta.get(field):
                    fails.append(f"current evidence metadata missing {field}")
        elif not (meta.get("run") and meta.get("mode")):
            fails.append("historical evidence metadata missing run/mode label")

    all_case_keys = []
    for row, item in zip(rows, want_items):
        if not isinstance(row, dict):
            fails.append(f"row for {item.get('id')} is not an object")
            continue
        item_id = item["id"]
        if set(row) != set(item) | ROW_EXTRA_KEYS:
            fails.append(f"{item_id} row keys {sorted(row)} do not match inventory + status fields")
        for field in item:
            if row.get(field) != item[field]:
                fails.append(f"{item_id} field {field} differs from inventory "
                             f"({row.get(field)!r} != {item[field]!r})")
        primary, recovery = _expected_keys(item_id)
        if row.get("primary_key") != primary:
            fails.append(f"{item_id} wrong primary key {row.get('primary_key')!r} != {primary!r}")
        if row.get("recovery_key") != recovery:
            fails.append(f"{item_id} wrong recovery key {row.get('recovery_key')!r} != {recovery!r}")
        if row.get("primary_key") == row.get("recovery_key"):
            fails.append(f"{item_id} primary/recovery keys are not distinct")
        all_case_keys += [row.get("primary_key"), row.get("recovery_key")]
        # Completion/connectivity are never inferred from case names and
        # previous integration labels are never copied as current proof.
        if row.get("frontend_status") != "UNVERIFIED":
            fails.append(f"{item_id} frontend_status {row.get('frontend_status')!r}: "
                         "completion cannot be inferred from case names")
        if row.get("integration_status") != "UNVERIFIED":
            copied = " (copied historical label)" if row.get("integration_status") == item.get("previous_integration") else ""
            fails.append(f"{item_id} integration_status {row.get('integration_status')!r}: "
                         f"live connectivity cannot be inferred from case names{copied}")
        cases = row.get("test_cases")
        if not isinstance(cases, list):
            fails.append(f"{item_id} test_cases is not a list")
            cases = []
        if cases and meta is None:
            fails.append(f"{item_id} has evidence cases but coverage evidence is unlabelled")
        seen = set()
        for case in cases:
            if not isinstance(case, dict):
                fails.append(f"{item_id} malformed case {case!r}")
                continue
            unknown = set(case) - CASE_KEYS
            if unknown:
                fails.append(f"{item_id} case {case.get('case_id')!r} unknown fields {sorted(unknown)}")
            if case.get("id") != item_id:
                fails.append(f"{item_id} orphan case belonging to {case.get('id')!r}")
            if case.get("case_id") not in (primary, recovery):
                fails.append(f"{item_id} orphan/wrong case key {case.get('case_id')!r} "
                             f"(exact expected: {primary} / {recovery})")
            if case.get("case_id") in seen:
                fails.append(f"{item_id} duplicate case {case.get('case_id')!r}")
            seen.add(case.get("case_id"))
            if case.get("outcome") not in OUTCOMES:
                fails.append(f"{case.get('case_id')} outcome {case.get('outcome')!r} not in {OUTCOMES}")
            action = case.get("action")
            if action is not None and isinstance(case.get("case_id"), str) \
                    and action != case["case_id"].rsplit(".", 1)[-1]:
                fails.append(f"{case.get('case_id')} arbitrary/mismatched action {action!r}")
            route = case.get("route")
            if route is not None and route not in _allowed_routes(item):
                fails.append(f"{case.get('case_id')} arbitrary route {route!r} for task {item_id}")
            trigger = case.get("trigger")
            if trigger is not None and trigger != item.get("current_route"):
                fails.append(f"{case.get('case_id')} arbitrary trigger {trigger!r} for task {item_id}")
            for field, vocab in (("browser", BROWSERS), ("locale", LOCALES),
                                 ("theme", THEMES), ("viewport", VIEWPORTS), ("mode", MODES)):
                if case.get(field) is not None and case[field] not in vocab:
                    fails.append(f"{case.get('case_id')} invalid {field} {case[field]!r}")
            if meta is not None and meta.get("historical") is False:
                for field in ("browser", "locale", "theme", "viewport", "mode"):
                    if case.get(field) is None:
                        fails.append(f"{case.get('case_id')} current evidence missing {field}; scope not reflected")
            if case.get("spec") is not None and not SPEC_RE.match(str(case["spec"])):
                fails.append(f"{case.get('case_id')} spec {case['spec']!r} is not a repo test path")
            duration = case.get("duration_ms")
            if duration is not None and (not isinstance(duration, (int, float)) or duration < 0):
                fails.append(f"{case.get('case_id')} invalid duration_ms {duration!r}")
        expected_status = _expected_evidence_status(cases, meta, item_id)
        if row.get("evidence_status") != expected_status:
            fails.append(f"{item_id} evidence_status {row.get('evidence_status')!r} != "
                         f"recomputed {expected_status!r} "
                         "(missing recovery, failed/skipped case, or historical evidence "
                         "presented as current all land here)")
    if len(set(all_case_keys)) != 390:
        fails.append(f"expected 390 distinct case keys, got {len(set(all_case_keys))}")

    def counter(field):
        return dict(sorted(collections.Counter(
            r.get(field) for r in rows if isinstance(r, dict)).items()))

    expected_counts = {
        "total": len(rows),
        "WORK": sum(1 for r in rows if isinstance(r, dict) and r.get("batch") == "WORK"),
        "CHECK": sum(1 for r in rows if isinstance(r, dict) and r.get("batch") == "CHECK"),
        "frontend": counter("frontend_status"),
        "integration": counter("integration_status"),
        "evidence": counter("evidence_status"),
    }
    if cov.get("counts") != expected_counts:
        fails.append(f"forged/inconsistent aggregate counts: {cov.get('counts')!r} != recomputed {expected_counts!r}")
    return fails


def main(argv=None):
    ap = argparse.ArgumentParser(description="Validate FE-04 coverage against the frozen inventory.")
    ap.add_argument("--coverage", default=str(HERE / "FE04_COVERAGE.json"))
    ap.add_argument("--inventory", default=str(HERE / "inventory.json"))
    ap.add_argument("--report-only", action="store_true",
                    help="validate existing evidence only; executes nothing, confers no fresh pass")
    a = ap.parse_args(argv)
    try:
        cov = json.loads(Path(a.coverage).read_text())
        inv = json.loads(Path(a.inventory).read_text())
    except (OSError, json.JSONDecodeError) as exc:
        print(f"INVALID: cannot read coverage/inventory: {exc}", file=sys.stderr)
        return 2
    fails = validate(cov, inv)
    for f in fails[:20]:
        print("FAIL", f)
    if len(fails) > 20:
        print(f"FAIL ... and {len(fails) - 20} more failure(s)")
    if fails:
        print(f"VALIDATION FAILED: {len(fails)} failure(s); no pass conferred")
        return 1
    meta = cov.get("evidence")
    label = "historical evidence" if meta and meta.get("historical") else \
        "current-schema evidence" if meta else "no evidence"
    print(f"VALIDATION PASS ({label}; structure only, no fresh execution, "
          "no product acceptance implied)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
