#!/usr/bin/env python3
"""Deterministic FE-04 coverage builder. Repo-relative inputs only.
Reads inventory.json (195 frozen IDs) + optional evidence-manifest.json.
Without evidence every row is UNVERIFIED. Same inputs -> identical output."""
import argparse, json, collections
from pathlib import Path
HERE = Path(__file__).resolve().parent
def build(inv, manifest):
    cases = {}
    known = {i["id"] for i in inv["items"]}
    seen_keys = set()
    for c in (manifest or {}).get("cases", []):
        if not isinstance(c, dict) or "id" not in c or "case_id" not in c:
            raise SystemExit(f"malformed evidence case: {c!r}")
        if c["id"] not in known:
            raise SystemExit(f"orphan evidence case for unknown id {c['id']!r}")
        if c["case_id"] in seen_keys:
            raise SystemExit(f"duplicate evidence case {c['case_id']!r}")
        seen_keys.add(c["case_id"])
        cases.setdefault(c["id"], []).append(c)
    rows = []
    for i in inv["items"]:
        cs = sorted(cases.get(i["id"], []), key=lambda c: c["case_id"])
        keys = {c["case_id"] for c in cs if c.get("outcome") == "passed"}
        verified = {f"fe04.{i['id']}.primary", f"fe04.{i['id']}.recovery"} <= keys
        rows.append({**i, "primary_key": f"fe04.{i['id']}.primary",
            "recovery_key": f"fe04.{i['id']}.recovery",
            "frontend_status": "COMPLETE" if verified else "UNVERIFIED",
            "integration_status": i["previous_integration"],
            "evidence_status": "VERIFIED" if verified else "PENDING",
            "test_cases": cs})
    counts = {"total": len(rows),
        "WORK": sum(r["batch"] == "WORK" for r in rows),
        "CHECK": sum(r["batch"] == "CHECK" for r in rows),
        "integration": dict(sorted(collections.Counter(r["integration_status"] for r in rows).items())),
        "frontend": dict(sorted(collections.Counter(r["frontend_status"] for r in rows).items()))}
    return {"baseline_sha": inv["baseline_sha"], "denominator": 195, "counts": counts, "items": rows}
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out-dir", default=str(HERE))
    ap.add_argument("--manifest", default=str(HERE / "evidence-manifest.json")); a = ap.parse_args()
    inv = json.loads((HERE / "inventory.json").read_text())
    man = json.loads(Path(a.manifest).read_text()) if Path(a.manifest).exists() else None
    cov = build(inv, man); out = Path(a.out_dir); out.mkdir(parents=True, exist_ok=True)
    (out / "FE04_COVERAGE.json").write_text(json.dumps(cov, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
    lines = ["# FE-04 coverage (generated; do not hand-edit)", "",
        f"Baseline `{cov['baseline_sha']}`. Denominator 195 = 105 WORK + 90 CHECK.",
        f"Counts: `{json.dumps(cov['counts'], sort_keys=True)}`", "",
        "| ID | Task | Batch | Integration | Frontend | Evidence | Route |",
        "|---|---|---|---|---|---|---|"]
    for r in cov["items"]:
        route = f"#/workspace/{r['workspace_slug']}" if r.get("workspace_slug") else r["current_route"]
        lines.append(f"| {r['id']} | {r['task']} | {r['batch']} | {r['integration_status']} | {r['frontend_status']} | {r['evidence_status']} | {route} |")
    (out / "FE04_COVERAGE.md").write_text("\n".join(lines) + "\n")
    print(json.dumps(cov["counts"], sort_keys=True))
if __name__ == "__main__":
    main()
