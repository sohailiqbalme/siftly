#!/usr/bin/env python3
"""Public verification interface (reporting/orchestration utility, F33).

Modes have distinct commands and distinct verdicts; none borrows
another mode's pass:

  --mode scenario       (default) Real scenario execution. This repo
                        ships no scenario runner, so without a separately
                        supplied authorized runner the request is
                        INCOMPLETE (exit 3) before execution. Supply one
                        explicitly: --runner /path/to/runner or
                        $SIFTLY_VERIFICATION_RUNNER. The runner is invoked
                        directly (no shell) with the forwarded filters
                        --id/--browser/--locale/--theme/--viewport/
                        --shard/--resume and --results-file PATH, and
                        must write JSON Lines results (schema below).
                        Results are validated against the exact expected
                        case keys and cell matrix; forged, duplicate,
                        orphan, failed, skipped or missing cells never
                        pass. The existing smoke suite is never counted
                        as scenario acceptance.
  --mode browser-smoke  Real dispatch to the supported browser command
                        `npx playwright test --project=chromium`.
                        Firefox/WebKit have no configured project and
                        id/locale/theme/viewport/shard filters cannot be
                        honoured by the smoke suite: those scopes are
                        rejected INCOMPLETE before execution.
  --mode unit           `npx vitest run` with --id forwarded as a test
                        name pattern and --shard forwarded to Vitest.
                        Browser/locale/theme/viewport are unsupported
                        for unit scope (exit 3, before execution).
  --mode screenshot     Dispatches capture_screenshots.mjs with all
                        filters forwarded. Screenshot verdict only.
  --report-only         Validates existing coverage evidence only.
                        Executes nothing, confers no fresh pass, and
                        report validity never implies product acceptance.

Filters: --id, --browser chromium|firefox|webkit, --locale en|ur,
--theme light|dark, --viewport 1440x900|400x844, --shard N/D (one-based,
deterministic), --resume (scenario runner / screenshot). Invalid or
empty filters never widen the run. Unset scenario dimensions mean all
assigned cells for that dimension.

Exit codes: 0 requested scope succeeded, 1 execution/validation failed,
2 invalid request, 3 unsupported or incomplete scope.

Runner results schema (one JSON object per line, schema_version 2):
build_id, run_id, timestamp_utc, id, case_id (exact fe04.<id>.primary
or fe04.<id>.recovery), route (inventory route) or trigger (inventory
contextual trigger), role, browser, browser_version, viewport, locale,
theme, mode="scenario", expected, actual, outcome
(passed|failed|skipped|blocked), duration_ms, retry_index,
artifact_ref, artifact_digest (sha256 hex). One run_id/build_id per
file; retries are retained and the final attempt decides the cell.
"""
import argparse, collections, json, os, re, subprocess, sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BROWSERS = ("chromium", "firefox", "webkit")
LOCALES = ("en", "ur")
THEMES = ("light", "dark")
VIEWPORTS = ("1440x900", "400x844")
RESULT_KEYS = {
    "schema_version", "build_id", "run_id", "timestamp_utc", "id", "case_id",
    "route", "trigger", "role", "browser", "browser_version", "viewport",
    "locale", "theme", "mode", "expected", "actual", "outcome",
    "duration_ms", "retry_index", "artifact_ref", "artifact_digest",
}
EXIT_OK, EXIT_FAILED, EXIT_INVALID, EXIT_INCOMPLETE = 0, 1, 2, 3


def invalid(message):
    print(f"INVALID: {message}", file=sys.stderr)
    return EXIT_INVALID


def incomplete(verdict, message):
    print(f"{verdict}: INCOMPLETE: {message}")
    return EXIT_INCOMPLETE


def parse_shard(text):
    m = re.fullmatch(r"(\d+)/(\d+)", text or "")
    if not m:
        return None
    n, d = int(m.group(1)), int(m.group(2))
    return (n, d) if 1 <= n <= d else None


def allowed_routes(item):
    routes = set()
    if item.get("workspace_slug"):
        routes.add(f"#/workspace/{item['workspace_slug']}")
    for token in re.findall(r"#[^\s,]+", item.get("current_route") or ""):
        if "<" not in token and ">" not in token:
            routes.add(token)
    return routes


def run_command(cmd, cwd):
    print("command:", " ".join(cmd), f"(cwd={cwd})", flush=True)
    return subprocess.run(cmd, cwd=cwd).returncode


def validate_results(path, expected_cells, by_id):
    """Return (errors, incomplete_cells, summary). Recomputes all counts."""
    errors, records = [], []
    try:
        lines = [ln for ln in Path(path).read_text().splitlines() if ln.strip()]
    except OSError as exc:
        return [f"results file unreadable: {exc}"], set(expected_cells), {}
    for lineno, line in enumerate(lines, 1):
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            errors.append(f"line {lineno}: malformed JSON")
            continue
        if not isinstance(rec, dict):
            errors.append(f"line {lineno}: record is not an object")
            continue
        unknown = set(rec) - RESULT_KEYS
        if unknown:
            errors.append(f"line {lineno}: unknown fields {sorted(unknown)}")
        missing = RESULT_KEYS - set(rec) - {"trigger"}
        if missing:
            errors.append(f"line {lineno}: missing fields {sorted(missing)}")
        records.append(rec)
    run_ids = {r.get("run_id") for r in records}
    build_ids = {r.get("build_id") for r in records}
    if len(run_ids) > 1 or len(build_ids) > 1:
        errors.append("mixed run_id/build_id in one results file (candidates must never mix)")
    attempts = {}
    seen_attempts = set()
    for rec in records:
        item = by_id.get(rec.get("id"))
        if item is None:
            errors.append(f"orphan result for unknown id {rec.get('id')!r}")
            continue
        primary, recovery = f"fe04.{item['id']}.primary", f"fe04.{item['id']}.recovery"
        if rec.get("case_id") not in (primary, recovery):
            errors.append(f"{item['id']} wrong case key {rec.get('case_id')!r} "
                          f"(exact expected: {primary} / {recovery})")
            continue
        if rec.get("schema_version") != 2:
            errors.append(f"{rec['case_id']} schema_version {rec.get('schema_version')!r} != 2")
        if rec.get("mode") != "scenario":
            errors.append(f"{rec['case_id']} mode {rec.get('mode')!r} != 'scenario' (modes must not mix)")
        route, trigger = rec.get("route"), rec.get("trigger")
        if route is not None and route not in allowed_routes(item):
            errors.append(f"{rec['case_id']} arbitrary route {route!r}")
        if route is None and trigger != item.get("current_route"):
            errors.append(f"{rec['case_id']} arbitrary/missing trigger {trigger!r}")
        if rec.get("role") != (item.get("access") or "public"):
            errors.append(f"{rec['case_id']} role {rec.get('role')!r} != inventory role "
                          f"{(item.get('access') or 'public')!r}")
        for field, vocab in (("browser", BROWSERS), ("locale", LOCALES),
                             ("theme", THEMES), ("viewport", VIEWPORTS)):
            if rec.get(field) not in vocab:
                errors.append(f"{rec['case_id']} invalid {field} {rec.get(field)!r}")
        if rec.get("outcome") not in ("passed", "failed", "skipped", "blocked"):
            errors.append(f"{rec['case_id']} invalid outcome {rec.get('outcome')!r}")
        if not isinstance(rec.get("retry_index"), int) or rec["retry_index"] < 0:
            errors.append(f"{rec['case_id']} invalid retry_index {rec.get('retry_index')!r}")
        if not isinstance(rec.get("duration_ms"), (int, float)) or rec["duration_ms"] < 0:
            errors.append(f"{rec['case_id']} invalid duration_ms {rec.get('duration_ms')!r}")
        if not re.fullmatch(r"[0-9a-f]{64}", str(rec.get("artifact_digest") or "")):
            errors.append(f"{rec['case_id']} artifact_digest is not a sha256 hex digest")
        if not rec.get("artifact_ref") or not rec.get("browser_version") \
                or not rec.get("expected") or not rec.get("actual"):
            errors.append(f"{rec['case_id']} missing artifact_ref/browser_version/expected/actual")
        try:
            datetime.strptime(str(rec.get("timestamp_utc")), "%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            errors.append(f"{rec['case_id']} timestamp_utc {rec.get('timestamp_utc')!r} is not UTC ISO seconds")
        cell = (rec["case_id"], rec.get("browser"), rec.get("locale"),
                rec.get("theme"), rec.get("viewport"))
        if cell not in expected_cells:
            errors.append(f"orphan/out-of-scope cell {cell} (filters not reflected or scope widened)")
            continue
        attempt_key = cell + (rec.get("retry_index"),)
        if attempt_key in seen_attempts:
            errors.append(f"duplicate attempt {attempt_key}")
            continue
        seen_attempts.add(attempt_key)
        attempts.setdefault(cell, []).append(rec)
    final = {cell: max(recs, key=lambda r: r["retry_index"]) for cell, recs in attempts.items()}
    summary = {
        "planned_cells": len(expected_cells),
        "executed_cells": len(final),
        "attempts": sum(len(v) for v in attempts.values()),
        "passed": sum(r["outcome"] == "passed" for r in final.values()),
        "failed": sum(r["outcome"] == "failed" for r in final.values()),
        "skipped": sum(r["outcome"] == "skipped" for r in final.values()),
        "blocked": sum(r["outcome"] == "blocked" for r in final.values()),
        "flaky": sum(1 for recs in attempts.values()
                     if len(recs) > 1 and max(recs, key=lambda r: r["retry_index"])["outcome"] == "passed"
                     and any(r["outcome"] != "passed" for r in recs)),
        "unexecuted": len(expected_cells) - len(final),
    }
    return errors, expected_cells - set(final), summary


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", default="scenario",
                    choices=("scenario", "browser-smoke", "unit", "screenshot"))
    ap.add_argument("--id", dest="task_id")
    ap.add_argument("--browser")
    ap.add_argument("--locale")
    ap.add_argument("--theme")
    ap.add_argument("--viewport")
    ap.add_argument("--shard")
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--runner", help="explicit local entry point of a separately supplied "
                                     "authorized scenario runner (or $SIFTLY_VERIFICATION_RUNNER)")
    ap.add_argument("--results-file", help="where the scenario runner writes JSON Lines results")
    ap.add_argument("--coverage", default=str(HERE / "FE04_COVERAGE.json"))
    ap.add_argument("--preview-url", help="screenshot mode only (or $PREVIEW_URL)")
    ap.add_argument("--out-dir", help="screenshot mode only")
    a = ap.parse_args(argv)

    # --- filter validation: invalid/empty never widens the run ---
    for field, vocab in (("browser", BROWSERS), ("locale", LOCALES),
                         ("theme", THEMES), ("viewport", VIEWPORTS)):
        value = getattr(a, field)
        if value is not None and value not in vocab:
            return invalid(f"unknown {field} {value!r} (valid: {', '.join(vocab)})")
    shard = None
    if a.shard is not None:
        shard = parse_shard(a.shard)
        if shard is None:
            return invalid(f"invalid shard {a.shard!r}, expected N/D with 1<=N<=D")
    if a.report_only and a.resume:
        return invalid("--report-only and --resume conflict (reporting cannot resume execution)")
    if a.report_only and a.runner:
        return invalid("--report-only takes no runner (reporting cannot manufacture executions)")
    if a.runner and a.mode != "scenario":
        return invalid("--runner is the scenario entry point; it does not apply to other modes")
    if a.results_file and a.mode != "scenario":
        return invalid("--results-file applies to scenario mode only")
    if (a.preview_url or a.out_dir) and a.mode != "screenshot":
        return invalid("--preview-url/--out-dir apply to screenshot mode only")

    try:
        inv = json.loads((HERE / "inventory.json").read_text())
    except (OSError, json.JSONDecodeError) as exc:
        return invalid(f"cannot read inventory: {exc}")
    by_id = {i["id"]: i for i in inv["items"]}
    ids = [i["id"] for i in inv["items"]]
    if a.task_id is not None:
        if a.task_id not in by_id:
            return invalid(f"unknown id {a.task_id!r}")
        ids = [a.task_id]
    if shard:
        ids = [tid for i, tid in enumerate(ids) if i % shard[1] == shard[0] - 1]
    if not ids:
        return invalid("empty selection")
    scope = {
        "mode": "report-only" if a.report_only else a.mode,
        "ids": len(ids), "id": a.task_id, "browser": a.browser, "locale": a.locale,
        "theme": a.theme, "viewport": a.viewport, "shard": a.shard, "resume": a.resume,
    }
    print("scope:", json.dumps(scope, sort_keys=True), flush=True)

    # --- report-only: validate existing evidence, confer nothing ---
    if a.report_only:
        code = run_command([sys.executable, str(HERE / "validate_inventory.py"),
                            "--coverage", a.coverage, "--report-only"], ROOT)
        if code != 0:
            print("REPORT_ONLY verdict: existing evidence is invalid/stale; "
                  "no fresh pass conferred. Regenerate with build_coverage.py "
                  "before trusting any status in it.")
            return EXIT_INVALID if code == 2 else EXIT_FAILED
        cov = json.loads(Path(a.coverage).read_text())
        rows = [r for r in cov["items"] if r["id"] in set(ids)]
        statuses = dict(sorted(collections.Counter(r["evidence_status"] for r in rows).items()))
        cell_filters = {f: getattr(a, f) for f in ("browser", "locale", "theme", "viewport")
                        if getattr(a, f) is not None}
        reflected = all(
            case.get(field) == value
            for r in rows for case in r["test_cases"] for field, value in cell_filters.items()
        ) and (not cell_filters or all(r["test_cases"] for r in rows))
        print(f"REPORT_ONLY verdict: evidence structure valid; selected evidence {statuses}; "
              "no fresh execution, no new pass conferred, product acceptance not implied")
        if statuses == {"VERIFIED": len(rows)} and reflected:
            return EXIT_OK
        print("REPORT_ONLY completeness: INCOMPLETE (historical/pending evidence or "
              "requested cell filters not reflected in recorded cases)")
        return EXIT_INCOMPLETE

    # --- unit: distinct verdict, browser/locale/theme/viewport unsupported ---
    if a.mode == "unit":
        unsupported = [f for f in ("browser", "locale", "theme", "viewport")
                       if getattr(a, f) is not None]
        if unsupported or a.resume:
            return incomplete("UNIT verdict",
                              f"unit scope cannot honour {unsupported + (['resume'] if a.resume else [])}; "
                              "rejected before execution, not silently ignored")
        cmd = ["npx", "vitest", "run"]
        if a.task_id:
            cmd += ["-t", rf"fe04\.{re.escape(a.task_id)}\."]
        if shard:
            cmd += [f"--shard={shard[0]}/{shard[1]}"]
        code = run_command(cmd, ROOT / "frontend")
        print(f"UNIT verdict: {'PASS' if code == 0 else 'FAILED'} "
              f"(scope {len(ids)} IDs; unit results are not browser/scenario evidence)")
        return EXIT_OK if code == 0 else EXIT_FAILED

    # --- browser smoke: real supported browser command, smoke verdict only ---
    if a.mode == "browser-smoke":
        browser = a.browser or "chromium"
        unsupported = [f for f in ("task_id", "locale", "theme", "viewport", "shard")
                       if getattr(a, f) is not None]
        if unsupported or a.resume:
            return incomplete("BROWSER_SMOKE verdict",
                              f"smoke suite cannot honour {unsupported + (['resume'] if a.resume else [])}; "
                              "rejected before execution. Use scenario mode with an authorized runner.")
        if browser != "chromium":
            return incomplete("BROWSER_SMOKE verdict",
                              f"no {browser} project is configured in frontend/playwright.config.ts; "
                              "browser matrix remains unexecuted")
        code = run_command(["npx", "playwright", "test", "--project=chromium"], ROOT / "frontend")
        print(f"BROWSER_SMOKE verdict: {'PASS' if code == 0 else 'FAILED'} "
              "(existing smoke suite only; not full interface acceptance, "
              "not per-ID/locale/theme/viewport evidence)")
        return EXIT_OK if code == 0 else EXIT_FAILED

    # --- screenshot: forward every filter to the capture utility ---
    if a.mode == "screenshot":
        cmd = ["node", str(HERE / "capture_screenshots.mjs"),
               "--browser", a.browser or "chromium",
               "--locale", a.locale or "en",
               "--theme", a.theme or "light",
               "--viewport", a.viewport or "1440x900"]
        if a.task_id:
            cmd += ["--id", a.task_id]
        if shard:
            cmd += ["--shard", f"{shard[0]}/{shard[1]}"]
        if a.resume:
            cmd += ["--resume"]
        if a.preview_url:
            cmd += ["--preview-url", a.preview_url]
        if a.out_dir:
            cmd += ["--out-dir", a.out_dir]
        code = run_command(cmd, ROOT)
        verdict = {0: "PASS (captured)", 1: "FAILED", 2: "INVALID",
                   3: "INCOMPLETE"}.get(code, "FAILED")
        print(f"SCREENSHOT verdict: {verdict} (rendering evidence only, not a scenario pass)")
        return code if code in (0, 1, 2, 3) else EXIT_FAILED

    # --- scenario: authorized runner or honest incomplete ---
    browsers = [a.browser] if a.browser else list(BROWSERS)
    locales = [a.locale] if a.locale else list(LOCALES)
    themes = [a.theme] if a.theme else list(THEMES)
    viewports = [a.viewport] if a.viewport else list(VIEWPORTS)
    expected_cells = {
        (f"fe04.{tid}.{kind}", browser, locale, theme, viewport)
        for tid in ids for kind in ("primary", "recovery")
        for browser in browsers for locale in locales
        for theme in themes for viewport in viewports
    }
    print(f"planned scenario cells: {len(expected_cells)} "
          f"({len(ids)} IDs x primary/recovery x {len(browsers)} browser(s) x "
          f"{len(locales)} locale(s) x {len(themes)} theme(s) x {len(viewports)} viewport(s))")
    runner = a.runner or os.environ.get("SIFTLY_VERIFICATION_RUNNER")
    if not runner:
        return incomplete(
            "SCENARIO verdict",
            "no authorized scenario runner is supplied in this repository; "
            "supply one via --runner PATH or $SIFTLY_VERIFICATION_RUNNER. "
            "Unit, screenshot and browser-smoke modes are separate verdicts "
            "and are not counted as scenario execution.")
    runner_path = Path(runner).expanduser()
    if not runner_path.is_file() or not os.access(runner_path, os.X_OK):
        return invalid(f"runner {runner!r} is not an executable local file")
    results_file = a.results_file or "/tmp/siftly-verification-results.jsonl"
    Path(results_file).unlink(missing_ok=True)  # never validate stale results
    cmd = [str(runner_path), "--mode", "scenario", "--results-file", results_file]
    for flag, value in (("--id", a.task_id), ("--browser", a.browser),
                        ("--locale", a.locale), ("--theme", a.theme),
                        ("--viewport", a.viewport), ("--shard", a.shard)):
        if value is not None:
            cmd += [flag, value]
    if a.resume:
        cmd += ["--resume"]
    code = run_command(cmd, ROOT)
    errors, missing, summary = validate_results(results_file, expected_cells, by_id)
    print("scenario counts:", json.dumps(summary, sort_keys=True))
    for error in errors[:20]:
        print("FAIL", error)
    if errors:
        print("SCENARIO verdict: FAILED (results do not match the exact expected "
              "scope/keys; aggregates recomputed, runner claims not trusted)")
        return EXIT_FAILED
    if code == EXIT_INCOMPLETE or missing:
        return incomplete("SCENARIO verdict",
                          f"runner exit {code}; {len(missing)} planned cell(s) unexecuted")
    if code != 0:
        print(f"SCENARIO verdict: FAILED (runner exit {code})")
        return EXIT_FAILED
    if summary["failed"] or summary["skipped"] or summary["blocked"]:
        print("SCENARIO verdict: FAILED (failed/skipped/blocked cells present)")
        return EXIT_FAILED
    print("SCENARIO verdict: PASS (all planned cells executed and passed; "
          f"results: {results_file})")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
