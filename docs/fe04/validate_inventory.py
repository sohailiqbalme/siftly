#!/usr/bin/env python3
"""FE-04 validator: inventory integrity + evidence honesty. Exit 1 on FAIL."""
import argparse, json, collections, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
def validate(cov, inv):
    fails=[]
    ids=[r["id"] for r in cov["items"]]; want=[i["id"] for i in inv["items"]]
    if len(ids)!=195: fails.append(f"total {len(ids)} != 195")
    if sorted(ids)!=sorted(want): fails.append("ID set mismatch vs inventory")
    dup=[k for k,v in collections.Counter(ids).items() if v>1]
    if dup: fails.append(f"duplicate IDs {dup}")
    if sum(r["batch"]=="WORK" for r in cov["items"])!=105: fails.append("WORK != 105")
    if sum(r["batch"]=="CHECK" for r in cov["items"])!=90: fails.append("CHECK != 90")
    if cov.get("baseline_sha")!=inv["baseline_sha"]: fails.append("stale baseline SHA")
    primaries=[r.get("primary_key") for r in cov["items"]]
    if len(set(primaries))!=195: fails.append("duplicate/missing primary keys")
    for r in cov["items"]:
        if r["primary_key"]!=f"fe04.{r['id']}.primary": fails.append(f"{r['id']} wrong primary key")
        passed={c["case_id"] for c in r.get("test_cases",[]) if c.get("outcome")=="passed"}
        for c in r.get("test_cases",[]):
            if c.get("outcome") in ("skipped","pending") and c["case_id"] in passed: fails.append(f"{r['id']} skipped-as-pass")
            if c["case_id"] not in (r["primary_key"],r["recovery_key"]): fails.append(f"{r['id']} orphan case {c['case_id']}")
        if r["frontend_status"]=="COMPLETE" and not {r["primary_key"],r["recovery_key"]}<=passed:
            fails.append(f"{r['id']} COMPLETE without both passed cases")
    c=cov.get("counts",{})
    if c.get("total")!=len(ids): fails.append("embedded counts inconsistent")
    return fails
def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--coverage",default=str(HERE/"FE04_COVERAGE.json"))
    ap.add_argument("--report-only",action="store_true"); a=ap.parse_args()
    cov=json.loads(Path(a.coverage).read_text()); inv=json.loads((HERE/"inventory.json").read_text())
    fails=validate(cov,inv)
    for f in fails: print("FAIL",f)
    print("PASS inventory" if not fails else f"{len(fails)} failures")
    # Report-only still fails on malformed evidence; it only
    # skips execution, it never converts a failure into a pass.
    return 0 if not fails else 1
if __name__=="__main__": sys.exit(main())
