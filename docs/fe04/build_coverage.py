#!/usr/bin/env python3
"""Build FE04_COVERAGE.json + FE04_COVERAGE.md from the FE-04 spec Appendix A.

Usage:
    python3 docs/fe04/build_coverage.py <path-to-Siftly-FE-04-Frontend-Fixes.md>
        [--out-dir docs/fe04] [--fe03 docs/fe03/FE03_COVERAGE.json]
        [--surfaces frontend/src/features/shell/workspace/surfaces.ts]
        [--force-reset]

The spec file is not in this repository, so its path is a required argument;
nothing about the 195 rows is hard-coded here beyond the expected totals
(195 = 105 WORK + 90 CHECK), which are asserted so a truncated or edited
appendix fails loudly instead of silently shrinking the register.

Defaults for --fe03 / --surfaces are resolved relative to the repository
root (two levels above this script) and are optional enrichments:
  * FE03_COVERAGE.json supplies the per-ID remaining_dependency text carried
    forward as a claim to recheck (not as verified FE-04 fact).
  * surfaces.ts supplies the current workspace slug/family/kind/access for
    WORK rows, so a stale appendix route hint is flagged in route_note
    instead of being copied as current truth.

Initial FE-04 status is honest, not inherited from FE-03 claims:
  * WORK  -> frontend_status IN_PROGRESS (code repair pending), integration
             UNVERIFIED.
  * CHECK -> frontend_status UNVERIFIED (regression review pending),
             integration UNVERIFIED.
previous_integration preserves the Appendix A / FE-03 classification.

Re-running preserves manually filled fields (statuses, evidence_refs,
components, controls, service_calls, test_names, observed_outcome,
responsive/localization checks) from an existing FE04_COVERAGE.json in the
output directory, keyed by ID, unless --force-reset is given. Appendix-owned
fields (task, batch, group, route hint, outcome) always come from the spec.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

BASELINE_SHA = "e7b4494bd7086b4816768ea77dd59997868ddff1"
EXPECTED_TOTAL = 195
EXPECTED_WORK = 105
EXPECTED_CHECK = 90

# Fields a human/worker fills in after generation; preserved on re-run.
PRESERVED_FIELDS = (
    "frontend_status",
    "integration_status",
    "evidence_refs",
    "evidence_status",
    "components",
    "controls",
    "service_calls",
    "test_names",
    "observed_outcome",
    "responsive_check",
    "localization_check",
    "remaining_dependency",
)

ROW_RE = re.compile(
    r"^\|\s*(?P<id>[^|]+?)\s*\|\s*(?P<task>[^|]+?)\s*\|\s*"
    r"(?P<batch>WORK|CHECK)\s*\|\s*(?P<prev>[^|]+?)\s*\|\s*"
    r"(?P<route>[^|]+?)\s*\|\s*(?P<outcome>[^|]+?)\s*\|\s*$"
)


def parse_appendix(spec_text: str) -> list[dict]:
    """Extract Appendix A rows with their ### group heading."""
    if "## Appendix A" not in spec_text:
        raise SystemExit("spec has no '## Appendix A' section")
    appendix = spec_text.split("## Appendix A", 1)[1]
    # Stop at the next top-level section after the register, if any.
    appendix = appendix.split("\n## Begin execution", 1)[0]

    rows: list[dict] = []
    group = None
    for line in appendix.splitlines():
        if line.startswith("### "):
            group = line[4:].strip()
            continue
        match = ROW_RE.match(line)
        if not match:
            continue
        row = {k: v.strip() for k, v in match.groupdict().items()}
        if row["id"] == "ID":  # table header
            continue
        row["group"] = group
        row["route"] = row["route"].strip("`").strip()
        rows.append(row)
    return rows


def parse_surfaces(path: Path) -> dict[str, dict]:
    """Map surface id -> {slug, family, kind, access} from surfaces.ts.

    Deliberately a narrow regex over the manifest's object literals; this is
    an inventory cross-check, not a TypeScript parser. Entries are matched as
    whole blocks so a field can never bleed in from a neighbouring surface.
    """
    if not path.is_file():
        return {}
    text = path.read_text(encoding="utf-8")
    block_re = re.compile(
        r'id:\s*"(?P<id>[^"]+)"\s*,\s*slug:\s*"(?P<slug>[^"]+)"\s*,\s*'
        r'family:\s*"(?P<family>[^"]+)"\s*,\s*kind:\s*"(?P<kind>[^"]+)"\s*,\s*'
        r'access:\s*"(?P<access>[^"]+)"'
    )
    return {m.group("id"): m.groupdict() for m in block_re.finditer(text)}


def load_fe03_dependencies(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {
        item["id"]: item.get("remaining_dependency", "")
        for item in data.get("items", [])
        if item.get("id")
    }


def default_dependency(previous_integration: str, batch: str) -> str:
    if previous_integration in ("BLOCKED_CONTRACT", "BLOCKED_DATA"):
        return (
            f"PENDING recheck: previous integration {previous_integration}; "
            "exact missing contract/data to be confirmed in FE04_INTEGRATION.md"
        )
    if batch == "CHECK":
        return "PENDING regression review; no dependency claimed until rechecked"
    return "PENDING code repair and recheck"


def build_items(rows, surfaces, fe03_deps, preserved):
    items = []
    for row in rows:
        surface = surfaces.get(row["id"])
        slug = surface["slug"] if surface else None
        current_route = f"#/workspace/{slug}" if slug else row["route"]
        route_note = ""
        if slug and current_route not in row["route"]:
            route_note = (
                f"Appendix route hint '{row['route']}' does not match current "
                f"surfaces.ts slug route '{current_route}'; confirm which is "
                "the intended deep link before claiming either."
            )
        item = {
            "id": row["id"],
            "group": row["group"],
            "task": row["task"],
            "batch": row["batch"],
            "previous_integration": row["prev"],
            "route_or_context": row["route"],
            "current_route": current_route,
            "route_note": route_note,
            "workspace_slug": slug,
            "family": surface["family"] if surface else None,
            "kind": surface["kind"] if surface else None,
            "access": surface["access"] if surface else None,
            "outcome_to_verify": row["outcome"],
            "frontend_status": (
                "IN_PROGRESS" if row["batch"] == "WORK" else "UNVERIFIED"
            ),
            "integration_status": "UNVERIFIED",
            "evidence_refs": [],
            "evidence_status": "PENDING",
            "components": [],
            "controls": [],
            "service_calls": [],
            "test_names": [],
            "observed_outcome": "PENDING",
            "responsive_check": "PENDING",
            "localization_check": "PENDING",
            "remaining_dependency": fe03_deps.get(row["id"])
            or default_dependency(row["prev"], row["batch"]),
        }
        old = preserved.get(row["id"], {})
        for field in PRESERVED_FIELDS:
            if field in old and old[field] not in (None, "", [], "PENDING"):
                item[field] = old[field]
        items.append(item)
    return items


def render_markdown(doc: dict) -> str:
    counts = doc["counts"]
    lines = [
        "# FE-04 coverage",
        "",
        f"Baseline: `{doc['baseline_sha']}` (origin/main at FE-04 start). "
        "Generated by `docs/fe04/build_coverage.py` from the FE-04 spec "
        "Appendix A; do not hand-edit rows here — edit the JSON (or re-run "
        "the generator, which preserves filled fields) and regenerate.",
        "",
        f"Total **{counts['total']}** = WORK {counts['WORK']} + "
        f"CHECK {counts['CHECK']}. Previous integration (FE-03 claim, to "
        f"recheck): {counts['previous_integration']}.",
        "",
        "Frontend status starts honest: WORK = `IN_PROGRESS` (repair "
        "pending), CHECK = `UNVERIFIED` (regression pending). Integration "
        "starts `UNVERIFIED` for every row; `previous_integration` is the "
        "inherited claim, not an FE-04 result. Final frontend vocabulary "
        "is COMPLETE / INCOMPLETE / UNVERIFIED and final integration "
        "vocabulary is FULL / PARTIAL / CLIENT_ONLY / BLOCKED_CONTRACT / "
        "BLOCKED_DATA / BLOCKED_ACCESS / BLOCKED_ENVIRONMENT / UNVERIFIED "
        "(spec §Final acceptance). A row may only move to COMPLETE/FULL "
        "with evidence_refs and test_names filled — "
        "`validate_inventory.py` enforces that.",
        "",
        "| ID | Task | Group | Batch | Previous integration | "
        "Route / context | Frontend | Integration | Evidence | "
        "Remaining dependency |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for item in doc["items"]:
        evidence = (
            ", ".join(item["evidence_refs"]) if item["evidence_refs"] else "PENDING"
        )
        route = item["current_route"]
        if item["route_note"]:
            route += " (see route_note in JSON)"
        dependency = item["remaining_dependency"].replace("|", "\\|")
        lines.append(
            f"| {item['id']} | {item['task']} | {item['group']} | "
            f"{item['batch']} | {item['previous_integration']} | {route} | "
            f"{item['frontend_status']} | {item['integration_status']} | "
            f"{evidence} | {dependency} |"
        )
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    repo_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("spec", help="path to Siftly-FE-04-Frontend-Fixes.md")
    parser.add_argument("--out-dir", default=str(Path(__file__).resolve().parent))
    parser.add_argument(
        "--fe03", default=str(repo_root / "docs/fe03/FE03_COVERAGE.json")
    )
    parser.add_argument(
        "--surfaces",
        default=str(
            repo_root
            / "frontend/src/features/shell/workspace/surfaces.ts"
        ),
    )
    parser.add_argument(
        "--force-reset",
        action="store_true",
        help="discard previously filled fields instead of preserving them",
    )
    args = parser.parse_args(argv)

    spec_path = Path(args.spec).expanduser()
    if not spec_path.is_file():
        print(f"ERROR: spec not found: {spec_path}", file=sys.stderr)
        return 2
    rows = parse_appendix(spec_path.read_text(encoding="utf-8"))

    ids = [r["id"] for r in rows]
    batches = Counter(r["batch"] for r in rows)
    problems = []
    if len(rows) != EXPECTED_TOTAL:
        problems.append(f"expected {EXPECTED_TOTAL} rows, parsed {len(rows)}")
    if batches.get("WORK") != EXPECTED_WORK:
        problems.append(f"expected {EXPECTED_WORK} WORK, parsed {batches.get('WORK')}")
    if batches.get("CHECK") != EXPECTED_CHECK:
        problems.append(
            f"expected {EXPECTED_CHECK} CHECK, parsed {batches.get('CHECK')}"
        )
    duplicates = [i for i, n in Counter(ids).items() if n > 1]
    if duplicates:
        problems.append(f"duplicate IDs in appendix: {sorted(duplicates)}")
    if problems:
        for problem in problems:
            print(f"ERROR: {problem}", file=sys.stderr)
        return 1

    out_dir = Path(args.out_dir).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "FE04_COVERAGE.json"

    preserved: dict[str, dict] = {}
    if json_path.is_file() and not args.force_reset:
        try:
            old_doc = json.loads(json_path.read_text(encoding="utf-8"))
            preserved = {i["id"]: i for i in old_doc.get("items", []) if i.get("id")}
        except (json.JSONDecodeError, KeyError) as exc:
            print(f"WARNING: ignoring unreadable existing {json_path}: {exc}",
                  file=sys.stderr)

    surfaces = parse_surfaces(Path(args.surfaces).expanduser())
    fe03_deps = load_fe03_dependencies(Path(args.fe03).expanduser())
    items = build_items(rows, surfaces, fe03_deps, preserved)

    doc = {
        "baseline_sha": BASELINE_SHA,
        "denominator": EXPECTED_TOTAL,
        "counts": {
            "total": len(items),
            "WORK": batches["WORK"],
            "CHECK": batches["CHECK"],
            "previous_integration": dict(
                sorted(Counter(r["prev"] for r in rows).items())
            ),
            "frontend_status": dict(
                sorted(Counter(i["frontend_status"] for i in items).items())
            ),
            "integration_status": dict(
                sorted(Counter(i["integration_status"] for i in items).items())
            ),
        },
        "status_vocabulary": {
            "frontend_final": ["COMPLETE", "INCOMPLETE", "UNVERIFIED"],
            "frontend_interim": ["IN_PROGRESS"],
            "integration": [
                "FULL", "PARTIAL", "CLIENT_ONLY", "BLOCKED_CONTRACT",
                "BLOCKED_DATA", "BLOCKED_ACCESS", "BLOCKED_ENVIRONMENT",
                "UNVERIFIED",
            ],
        },
        "items": items,
    }

    json_path.write_text(
        json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    md_path = out_dir / "FE04_COVERAGE.md"
    md_path.write_text(render_markdown(doc), encoding="utf-8")
    print(
        f"wrote {json_path} and {md_path}: {len(items)} items "
        f"(WORK {batches['WORK']}, CHECK {batches['CHECK']}); "
        f"surfaces matched {sum(1 for i in items if i['workspace_slug'])}, "
        f"FE03 dependencies carried {len(fe03_deps)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
