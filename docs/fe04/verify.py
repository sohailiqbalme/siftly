#!/usr/bin/env python3
"""Local verification entry point.

Usage: python3 docs/fe04/verify.py [--id 37] [--browser chromium]
       [--locale en|ur] [--shard 1/4] [--report-only]

Report-only validates inventory/evidence and confers no fresh pass.
A full run executes the real frontend test suite; filters narrow
the declared scope and an unsupported browser is an incomplete
result (nonzero), never a printed command counted as execution.
"""
import argparse, json, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def fail(message):
    print(f"INCOMPLETE: {message}")
    return 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id")
    ap.add_argument("--browser", default="chromium")
    ap.add_argument("--locale", default="en")
    ap.add_argument("--shard")
    ap.add_argument("--report-only", action="store_true")
    a = ap.parse_args()

    if a.browser not in ("chromium", "firefox", "webkit"):
        return fail(f"unknown browser {a.browser!r}")
    if a.locale not in ("en", "ur"):
        return fail(f"unknown locale {a.locale!r}")

    cov = json.loads((HERE / "FE04_COVERAGE.json").read_text())
    rows = cov["items"]
    if a.id:
        rows = [r for r in rows if r["id"] == a.id]
        if not rows:
            return fail(f"unknown id {a.id!r}")
    if a.shard:
        parts = a.shard.split("/")
        if len(parts) != 2 or not all(p.isdigit() for p in parts):
            return fail(f"invalid shard {a.shard!r}, expected N/D")
        n, d = int(parts[0]), int(parts[1])
        if d < 1 or n < 1 or n > d:
            return fail(f"invalid shard {a.shard!r}, expected 1<=N<=D")
        rows = [r for i, r in enumerate(rows) if i % d == n - 1]
    if not rows:
        return fail("empty selection")

    print(f"scope: {len(rows)} IDs browser={a.browser} locale={a.locale} shard={a.shard}")
    r = subprocess.run(
        [sys.executable, str(HERE / "validate_inventory.py")]
        + (["--report-only"] if a.report_only else [])
    )
    if r.returncode != 0:
        return r.returncode
    if a.report_only:
        print("report-only: evidence validated; no fresh execution, no new pass conferred")
        return 0
    if a.browser != "chromium":
        return fail(
            f"no {a.browser} runner is wired in this repository; "
            "browser matrix remains unexecuted"
        )
    # Real execution: the existing unmodified frontend suite.
    test = subprocess.run(["npm", "test"], cwd=ROOT / "frontend")
    if test.returncode != 0:
        return test.returncode
    print(f"executed frontend suite for scope of {len(rows)} IDs (locale={a.locale})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
