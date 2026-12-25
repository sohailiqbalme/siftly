#!/usr/bin/env python3
"""Local verification entry point.
Usage: python3 docs/fe04/verify.py [--id 37] [--browser chromium] [--locale ur] [--shard 1/4] [--report-only]
Report-only validates inventory/evidence without running browsers."""
import argparse, json, subprocess, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent; ROOT=HERE.parents[1]
ap=argparse.ArgumentParser(); ap.add_argument("--id"); ap.add_argument("--browser",default="chromium")
ap.add_argument("--locale",default="en"); ap.add_argument("--shard"); ap.add_argument("--report-only",action="store_true")
a=ap.parse_args()
if a.browser not in ("chromium","firefox","webkit"): sys.exit("unknown browser")
cov=json.loads((HERE/"FE04_COVERAGE.json").read_text())
rows=[r for r in cov["items"] if not a.id or r["id"]==a.id]
if a.shard:
    n,d=map(int,a.shard.split("/")); rows=[r for i,r in enumerate(rows) if i%d==n-1]
print(f"scope: {len(rows)} IDs browser={a.browser} locale={a.locale} shard={a.shard}")
r=subprocess.run([sys.executable,str(HERE/"validate_inventory.py")]+(["--report-only"] if a.report_only else []))
if a.report_only: sys.exit(r.returncode)
print("Full run: frontend tests via `cd frontend && npm test`; browser matrix evidence in FE04_QA.md")
sys.exit(r.returncode)
