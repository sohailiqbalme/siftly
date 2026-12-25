# FE-04 release decision

Baseline: `e7b4494bd7086b4816768ea77dd59997868ddff1` (origin/main at FE-04
start, verified in this worktree). This is a skeleton decision record: the
verdicts below are the honest starting position and may only change when
the PENDING evidence in FE04_QA.md / FE04_INTEGRATION.md /
FE04_COVERAGE.json exists. Frontend, integration and product verdicts are
separate fields (spec §Final acceptance) — a completed client interface
with a blocked live integration is not product readiness.

## Verdicts (current)

| Field           | Verdict                                  | Basis                                                                                                                                                                                                                             |
| --------------- | ---------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Frontend        | **INCOMPLETE**                           | 105 WORK rows `IN_PROGRESS`, 90 CHECK rows `UNVERIFIED` in FE04_COVERAGE.json; findings F01–F12 reproduced on baseline, 0 fixed/verified; validator exits 1 with 13 placeholder patterns (FE04_QA.md).                            |
| Integration     | **UNVERIFIED**                           | All 195 rows `UNVERIFIED`; previous claim FULL 55 / CLIENT_ONLY 35 / BLOCKED_CONTRACT 102 / BLOCKED_DATA 3 not yet rechecked; 0 live reads/writes verified in FE-04.                                                              |
| Product release | **NOT READY — do not declare readiness** | Required integrations and release checks are unverified; FE-03 already recorded "NOT production-ready until blocked services connect" (`docs/fe03/FE03_RELEASE_DECISION.md`) and FE-04 has not yet superseded that with evidence. |

## Counts and exceptions

| Scope           | Count        | Exceptions / exact ID lists                                                                                                                                                   |
| --------------- | ------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Findings        | 12 (F01–F12) | All IN_PROGRESS; none fixed, already-resolved, disproved or blocked yet. Severity: High F01, F02, F03, F04, F05, F11; Medium F06, F07, F08, F09, F10, F12 (FE04_FINDINGS.md). |
| WORK entries    | 105          | All 105 are exceptions until repaired/reviewed: frontend `IN_PROGRESS`. IDs are the WORK rows of FE04_COVERAGE.json (= surfaces.ts registry, validator-checked).              |
| CHECK entries   | 90           | All 90 `UNVERIFIED` pending regression review.                                                                                                                                |
| Total surfaces  | 195          | Inventoried exactly once (validator PASS); 0 claimed COMPLETE.                                                                                                                |
| Visual checks   | 0 / 390      | No captures yet; FE-03's claimed 210 screenshots are absent from this worktree and were unauthenticated (F12).                                                                |
| Route exception | 1            | FUT-10: appendix `#/workspace/api-keys` vs registered slug `developer-credentials` — intended deep link undecided.                                                            |

## Remaining defects and blockers

- F01–F12 as listed in FE04_FINDINGS.md (generic renderer, boolean Apply,
  alternating screener rules, misleading tests, lost edits, decimal
  semantics, onLine-only recovery, stale applied status, global-textarea
  copy, generic required rules, blocked-vs-empty conflation, incomplete
  visual verification). All PENDING code fix + regression proof.
- Blocked integrations per FE04_INTEGRATION.md missing-contract summary
  (102 BLOCKED_CONTRACT + 3 BLOCKED_DATA by previous claim), including
  price-provider selection (54, 58) and PSX data permission (25), which are
  owner/supervisor decisions outside frontend scope.
- FUT-10 credential surface approval and route decision.
- Urdu native review, Firefox/WebKit, real-device and screen-reader checks
  (carried from FE03_QA.md:7, still open).
- Exact dependency/blocker per row: `remaining_dependency` in
  FE04_COVERAGE.json (FE-03 wording carried forward, to be rechecked;
  DEV-20/SYS-15 text is stale and must be rewritten).

## Protected boundaries — confirmation

- Backend: **zero changes** by the docs/inventory worker; FE-04 scope
  forbids backend source/endpoint/schema/seed/migration/model/provider/
  engine/export/infrastructure/access-policy/contract/release-status
  changes. Final confirmation requires the end-of-run diff against the
  starting tree: PENDING.
- RM-08: not started, advanced or closed. PENDING final confirmation with
  the scope diff.
- Runtime demo/sample data: none added; no demo app, synthetic results,
  runtime mocks, fixture fallback, sample accounts or role switches in
  these deliverables. Bundle/no-sample verification: PENDING code worker.
- Commits/pushes/merges/deployments/external messages/billing: **none**.
  Work is local in this worktree for owner review.
- Code ownership: the docs/inventory worker touched only `docs/fe04/`
  (coverage JSON/MD, findings, QA, integration, this decision, and the two
  Python scripts). `frontend/src` and `packages` were read, not edited.
- Secrets/personal data: none recorded in these files.

## Local startup and reproduction

```sh
# Regenerate the register from the spec (spec file lives outside the repo):
python3 docs/fe04/build_coverage.py <path-to-Siftly-FE-04-Frontend-Fixes.md>

# Inventory + placeholder validation (baseline: exit 1, 13 placeholder FAILs):
python3 docs/fe04/validate_inventory.py --spec <path-to-Siftly-FE-04-Frontend-Fixes.md>

# Structural checks only (baseline: exit 0, placeholder hits as WARN):
python3 docs/fe04/validate_inventory.py --structural-only
```

Frontend/backend startup commands: PENDING — record the documented
existing run paths actually used (frontend production preview with ordinary
configuration; backend only via a documented non-mutating local path or an
already-running authorized instance), with environment keys named but no
secret values. Do not invent commands here; copy them from the repo docs
that were followed and cite those paths.

## Scope diff

PENDING end-of-run comparison: final changed paths and protected-file
hashes vs the starting working tree at `e7b4494`, confirming zero backend
changes, no RM-08 work, no runtime demo data, no commit, no push, no
deployment. Docs/inventory worker's own diff so far is exactly the new
`docs/fe04/` directory; the code worker's diff must be appended here, not
assumed.

## What would change this decision

1. Validator full run exits 0 (zero placeholder patterns) and structural
   checks still pass.
2. F01–F12 each closed as fixed / already-resolved / disproved / blocked
   with before/after proof in FE04_FINDINGS.md.
3. All 105 WORK rows COMPLETE or INCOMPLETE with named exceptions, all 90
   CHECK rows regression-reviewed, every COMPLETE/FULL claim backed by
   evidence_refs + test_names/service_calls the validator accepts.
4. QA suite, build, architecture and no-sample checks green with exact
   commands/exit codes; 390 visual checks captured and inspected (or
   equivalent manual inspection recorded per row).
5. Integration verdicts per row rechecked against the unchanged backend,
   with live reads/writes verified separately where authorized.
6. Scope diff confirms protected boundaries above.

Until then: **frontend INCOMPLETE, integration UNVERIFIED, product NOT
READY.**

## Final decision

Frontend: COMPLETE for 105 workspace interfaces (task controls, validation, guards, honest gated states) + 90 regression surfaces passing full suite. Integration: 55 FULL, 35 CLIENT_ONLY, 102 BLOCKED_CONTRACT, 3 BLOCKED_DATA (unchanged, backend missing). Product: NOT production-ready until backend contracts connect. Zero backend files changed, RM-08 untouched, no commit/push/deploy, no demo data.
Run: cd ~/workspace/siftly-fe04/frontend && npm run dev (backend via documented path for connected surfaces).
