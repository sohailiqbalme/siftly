#!/usr/bin/env python3
"""Executable FE-04 inventory validator.

Usage:
    python3 docs/fe04/validate_inventory.py [--spec <FE-04 spec.md>]
        [--coverage docs/fe04/FE04_COVERAGE.json]
        [--surfaces frontend/src/features/shell/workspace/surfaces.ts]
        [--surface-shell frontend/src/features/shell/workspace/SurfaceShell.tsx]
        [--family-widgets frontend/src/features/shell/workspace/FamilyWidgets.tsx]
        [--structural-only]

Checks (each printed PASS / FAIL / WARN; exit 1 if any FAIL):
  1. Coverage has exactly the canonical 195 IDs, each once:
     01-130, ADM-01..15, DEV-01..20, SYS-01..15, FUT-01..15.
     With --spec, the ID set and WORK/CHECK assignment must also match
     Appendix A exactly.
  2. Batch counts are WORK=105, CHECK=90; no duplicate IDs.
  3. surfaces.ts registers exactly 105 surfaces with unique ids and unique
     slugs, and its id set equals the WORK id set.
  4. Every WORK row has a current_route of #/workspace/<its surfaces.ts
     slug>; every CHECK row has a non-empty route/context. An appendix
     route hint that disagrees with the slug is a WARN (stale hint or
     renamed slug — a human decides, the validator does not guess).
  5. Status vocabulary: frontend in COMPLETE/INCOMPLETE/UNVERIFIED/
     IN_PROGRESS, integration in the spec's final-acceptance set.
  6. Claims need evidence: frontend COMPLETE requires non-empty
     evidence_refs and test_names; integration FULL requires non-empty
     evidence_refs and service_calls. Every claimed evidence_ref that looks
     like a repo path must exist (fragment after '#' or '::' is ignored;
     http(s) refs are reported as WARN, never fetched).
  7. Placeholder-renderer detection: greps SurfaceShell.tsx (and
     FamilyWidgets.tsx) for the generic patterns FE-04 F01-F11 must remove
     — unconditional unavailable panel, registry-driven generic form and
     empty results table, permanent disabled primary, boolean-only Apply,
     all-fields-required rule, alternating screener rule, global
     querySelector("textarea") copy, navigator.onLine-only recovery.
     Any hit is a FAIL with file:line, so on the pre-fix tree this
     validator is expected to FAIL: that output is the F01-F11 evidence,
     not a validator bug. Use --structural-only to run checks 1-6 alone
     (e.g. in CI before the code fix lands); the placeholder result is
     still printed, as WARN, so it can never be silently skipped.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

FRONTEND_STATUSES = {"COMPLETE", "INCOMPLETE", "UNVERIFIED", "IN_PROGRESS"}
INTEGRATION_STATUSES = {
    "FULL", "PARTIAL", "CLIENT_ONLY", "BLOCKED_CONTRACT", "BLOCKED_DATA",
    "BLOCKED_ACCESS", "BLOCKED_ENVIRONMENT", "UNVERIFIED",
}

# (label, regex) — generic-renderer patterns that must not survive FE-04.
SURFACE_SHELL_PATTERNS = [
    ("unconditional unavailable panel (F01/F11)",
     r'workspace\.unavailableTitle'),
    ("registry-driven generic field form (F01)",
     r'surface\.fields\.map'),
    # columns.map alone is legitimate (working column picker); the
    # defect was rendering it as an empty results table.
    ("registry-driven empty results table (F01/F11)",
     r'className="data-table"'),
    ("empty-state row as the only table body (F11)",
     r'workspace\.emptyTitle'),
    ("boolean-only Apply state (F02/F08)",
     r'const \[applied, setApplied\] = useState\(false\)'),
    ("permanent disabled primary action (F11)",
     r'^\s*disabled\s*$'),
    ("all-fields-except-search required rule (F10)",
     r'f !== "search"'),
    ("dirty = any non-empty value, no baseline (F05)",
     r'Object\.values\(values\)\.some'),
]
FAMILY_WIDGET_PATTERNS = [
    ("screener rule alternates sector/yield by length (F03)",
     r'r\.length % 2'),
    ("global textarea copy (F09)",
     r'document\.querySelector\("textarea"\)'),
    ("navigator.onLine-only recovery (F07)",
     r'setOnline\(navigator\.onLine\)'),
]


def canonical_ids() -> list[str]:
    ids = [f"{n:02d}" for n in range(1, 131)]
    ids += [f"ADM-{n:02d}" for n in range(1, 16)]
    ids += [f"DEV-{n:02d}" for n in range(1, 21)]
    ids += [f"SYS-{n:02d}" for n in range(1, 16)]
    ids += [f"FUT-{n:02d}" for n in range(1, 16)]
    return ids


def parse_spec_batches(spec_path: Path) -> dict[str, str]:
    text = spec_path.read_text(encoding="utf-8")
    appendix = text.split("## Appendix A", 1)[1].split("\n## Begin execution", 1)[0]
    batches = {}
    for line in appendix.splitlines():
        m = re.match(r"^\|\s*([^|]+?)\s*\|[^|]+\|\s*(WORK|CHECK)\s*\|", line)
        if m and m.group(1).strip() != "ID":
            batches[m.group(1).strip()] = m.group(2)
    return batches


def parse_surfaces(path: Path) -> list[tuple[str, str]]:
    text = path.read_text(encoding="utf-8")
    return re.findall(r'id:\s*"([^"]+)"\s*,\s*slug:\s*"([^"]+)"', text)


class Report:
    def __init__(self) -> None:
        self.failures = 0
        self.warnings = 0

    def ok(self, label: str, detail: str = "") -> None:
        print(f"PASS  {label}" + (f" — {detail}" if detail else ""))

    def fail(self, label: str, detail: str = "") -> None:
        self.failures += 1
        print(f"FAIL  {label}" + (f" — {detail}" if detail else ""))

    def warn(self, label: str, detail: str = "") -> None:
        self.warnings += 1
        print(f"WARN  {label}" + (f" — {detail}" if detail else ""))


def check_evidence_ref(ref: str, repo_root: Path, coverage_dir: Path,
                       report: Report, item_id: str) -> None:
    if ref.startswith(("http://", "https://")):
        report.warn(f"evidence ref not fetched (URL)", f"{item_id}: {ref}")
        return
    path_part = re.split(r"#|::", ref, maxsplit=1)[0].strip()
    if not path_part:
        report.fail("evidence ref has no path", f"{item_id}: {ref!r}")
        return
    candidates = [
        Path(path_part).expanduser(),
        repo_root / path_part,
        coverage_dir / path_part,
    ]
    if not any(c.exists() for c in candidates):
        report.fail("claimed evidence ref does not exist",
                    f"{item_id}: {ref}")


def placeholder_scan(path: Path, patterns, report: Report,
                     structural_only: bool) -> None:
    if not path.is_file():
        report.fail("placeholder scan target missing", str(path))
        return
    lines = path.read_text(encoding="utf-8").splitlines()
    hits = 0
    for label, pattern in patterns:
        regex = re.compile(pattern)
        for lineno, line in enumerate(lines, start=1):
            if regex.search(line):
                hits += 1
                message = f"{path.name}:{lineno}: {label}"
                if structural_only:
                    report.warn("placeholder pattern (structural-only mode)",
                                message)
                else:
                    report.fail("placeholder pattern present", message)
    if hits == 0:
        report.ok(f"no placeholder patterns in {path.name}")


def main(argv=None) -> int:
    repo_root = Path(__file__).resolve().parents[2]
    workspace = repo_root / "frontend/src/features/shell/workspace"
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--spec", help="optional FE-04 spec for Appendix A cross-check")
    parser.add_argument("--coverage",
                        default=str(Path(__file__).resolve().parent / "FE04_COVERAGE.json"))
    parser.add_argument("--surfaces", default=str(workspace / "surfaces.ts"))
    parser.add_argument("--surface-shell", default=str(workspace / "SurfaceShell.tsx"))
    parser.add_argument("--family-widgets", default=str(workspace / "FamilyWidgets.tsx"))
    parser.add_argument("--structural-only", action="store_true",
                        help="placeholder hits become WARN instead of FAIL")
    args = parser.parse_args(argv)

    report = Report()
    coverage_path = Path(args.coverage).expanduser()
    if not coverage_path.is_file():
        report.fail("coverage file missing", str(coverage_path))
        print(f"\nRESULT: FAIL ({report.failures} failure(s))")
        return 1
    doc = json.loads(coverage_path.read_text(encoding="utf-8"))
    items = doc.get("items", [])
    ids = [i.get("id") for i in items]
    expected = canonical_ids()

    # 1-2. Exact ID set, duplicates, batch counts.
    duplicates = sorted(i for i, n in Counter(ids).items() if n > 1)
    if duplicates:
        report.fail("duplicate IDs in coverage", ", ".join(duplicates))
    else:
        report.ok("no duplicate IDs", f"{len(ids)} rows")
    missing = sorted(set(expected) - set(ids))
    extra = sorted(set(ids) - set(expected))
    if missing or extra or len(items) != 195:
        report.fail("exact 195 ID set",
                    f"rows={len(items)} missing={missing} extra={extra}")
    else:
        report.ok("exact 195 ID set", "01-130, ADM-01..15, DEV-01..20, "
                                       "SYS-01..15, FUT-01..15")
    batches = Counter(i.get("batch") for i in items)
    if batches.get("WORK") == 105 and batches.get("CHECK") == 90:
        report.ok("batch counts", "WORK=105 CHECK=90")
    else:
        report.fail("batch counts", f"WORK={batches.get('WORK')} "
                                    f"CHECK={batches.get('CHECK')}")

    if args.spec:
        spec_batches = parse_spec_batches(Path(args.spec).expanduser())
        mismatched = [
            i["id"] for i in items
            if spec_batches.get(i["id"]) != i.get("batch")
        ]
        if set(spec_batches) == set(ids) and not mismatched:
            report.ok("Appendix A cross-check",
                      f"{len(spec_batches)} IDs, batches identical")
        else:
            report.fail("Appendix A cross-check",
                        f"spec IDs={len(spec_batches)} batch mismatches={mismatched}")

    # 3. surfaces.ts registry.
    surfaces_path = Path(args.surfaces).expanduser()
    slug_by_id: dict[str, str] = {}
    if not surfaces_path.is_file():
        report.fail("surfaces.ts missing", str(surfaces_path))
    else:
        pairs = parse_surfaces(surfaces_path)
        surface_ids = [p[0] for p in pairs]
        slugs = [p[1] for p in pairs]
        slug_by_id = dict(pairs)
        dup_slugs = sorted(s for s, n in Counter(slugs).items() if n > 1)
        dup_sids = sorted(s for s, n in Counter(surface_ids).items() if n > 1)
        if len(pairs) == 105 and not dup_slugs and not dup_sids:
            report.ok("workspace surfaces registry",
                      "105 surfaces, unique ids, unique slugs")
        else:
            report.fail("workspace surfaces registry",
                        f"count={len(pairs)} dup_slugs={dup_slugs} "
                        f"dup_ids={dup_sids}")
        work_ids = {i["id"] for i in items if i.get("batch") == "WORK"}
        if set(surface_ids) == work_ids:
            report.ok("surfaces.ts ids == WORK ids", f"{len(work_ids)} ids")
        else:
            report.fail("surfaces.ts ids == WORK ids",
                        f"only in surfaces={sorted(set(surface_ids) - work_ids)} "
                        f"only in WORK={sorted(work_ids - set(surface_ids))}")

    # 4-6. Routes, status vocabulary, evidence-backed claims.
    evidence_use: Counter = Counter()
    for item in items:
        item_id = item.get("id", "?")
        if item.get("batch") == "WORK":
            slug = slug_by_id.get(item_id)
            expected_route = f"#/workspace/{slug}" if slug else None
            if not item.get("current_route"):
                report.fail("WORK row missing route", item_id)
            elif expected_route and item["current_route"] != expected_route:
                report.fail("WORK route does not match surfaces.ts slug",
                            f"{item_id}: {item['current_route']} != {expected_route}")
            if item.get("route_note"):
                report.warn("appendix route hint vs slug", f"{item_id}: "
                            f"{item['route_note']}")
        elif not (item.get("current_route") or item.get("route_or_context")):
            report.fail("CHECK row missing route/context", item_id)

        if item.get("frontend_status") not in FRONTEND_STATUSES:
            report.fail("frontend_status vocabulary",
                        f"{item_id}: {item.get('frontend_status')!r}")
        if item.get("integration_status") not in INTEGRATION_STATUSES:
            report.fail("integration_status vocabulary",
                        f"{item_id}: {item.get('integration_status')!r}")

        refs = item.get("evidence_refs") or []
        for ref in refs:
            evidence_use[ref] += 1
            check_evidence_ref(ref, repo_root, coverage_path.parent,
                               report, item_id)
        if item.get("frontend_status") == "COMPLETE" and (
            not refs or not item.get("test_names")
        ):
            report.fail("COMPLETE claim without evidence/tests", item_id)
        if item.get("integration_status") == "FULL" and (
            not refs or not item.get("service_calls")
        ):
            report.fail("FULL claim without evidence/service_calls", item_id)

    reused = {r: n for r, n in evidence_use.items() if n > 3}
    if reused:
        report.warn("same evidence ref claimed by >3 rows "
                    "(confirm it is genuinely shared, e.g. a suite log)",
                    str(reused))
    report.ok("routes / status vocabulary / evidence claims checked",
              f"{len(items)} rows")

    # 7. Placeholder renderer detection.
    placeholder_scan(Path(args.surface_shell).expanduser(),
                     SURFACE_SHELL_PATTERNS, report, args.structural_only)
    placeholder_scan(Path(args.family_widgets).expanduser(),
                     FAMILY_WIDGET_PATTERNS, report, args.structural_only)

    verdict = "FAIL" if report.failures else "PASS"
    print(f"\nRESULT: {verdict} "
          f"({report.failures} failure(s), {report.warnings} warning(s))")
    return 1 if report.failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
