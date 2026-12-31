# Siftly Master Implementation Ledger

Intended repo path: `docs/06-management/master-implementation-ledger.md` (existing docs structure).
Staged outside the repo on 2026-12-31 pending explicit user go-ahead to execute/write inside the cloned repo (execution-risk check). Move verbatim once approved; do not treat staging as committed.

- Baseline: origin/main `fbf745e9764155a6720d3ca5f7e906930bc1db87` (2026-12-27T13:39:20+05:00), repo sohailiqbalme/siftly, worktree `~/workspace/siftly-master`
- Closure candidate `~/workspace/fyp-ai-investment-analysis` (108 paths) preserved untouched; not a source for this ledger's PASS claims.
- Constraints: PSX no scraping/collection, authorized data only, free providers only, primary price provider TBD, no demo/sample production data, no advice/prediction/trading, median+range peers only, EN/UR RTL + voice + web/mobile parity, FR-1..24 preserved, FR-25..30 traced with approval status, RS-1/commercial separate.
- Discipline: exactly one ACTIVE or VERIFYING row total. Statuses: TODO, ACTIVE, VERIFYING, PASS, FAIL, BLOCKED, N/A (justified). Blocked != pass. Historical counts are leads, regenerated before use.
- Commit references go in the next ledger update / external run summary to avoid circular hashes. Reviewer column: independent QA agent per Phase 11, else disclose same-agent.

## Counts by status

| Status | Count |
|---|---:|
| TODO | 423 |
| ACTIVE | 1 |
| VERIFYING | 0 |
| PASS | 11 |
| FAIL | 4 |
| BLOCKED | 40 |
| N/A | 4 |
| **Total** | **483** |

## Counts by phase

| Phase | Rows |
|---|---:|
| 01 Baseline | 56 |
| 02 RM-08 evidence | 35 |
| 03 Evidence usable | 46 |
| 04 Methodology refs | 46 |
| 05 Peers | 38 |
| 06 Reports | 42 |
| 07 Retrieval+tools | 33 |
| 08 M7 explanations | 19 |
| 09 M8 assistant | 44 |
| 10 Security/privacy | 21 |
| 11 Independent QA | 47 |
| 12 Thesis/docs | 39 |
| 13 Publish | 17 |

## Baseline evidence (Phase 01, 2026-12-31)

- `git ls-remote https://github.com/sohailiqbalme/siftly.git refs/heads/main` exit 0 -> fbf745e9764155a6720d3ca5f7e906930bc1db87
- Clone to ~/workspace/siftly-master exit 0; HEAD fbf745e; clean at creation. Then execution-risk security notice: no running/installing/building/testing/git-in-repo until user confirms.
- CI run 52082719205 on fbf745e (GitHub notification 2026-12-27 13:43 PKT): backend PASS, generated-files PASS, frontend-and-mobile FAIL, playwright FAIL, secret-scan FAIL.
- Env: git 2.43.0, Python 3.12.3, Node v24.22.1, npm 10.9.4; pnpm/yarn/docker/psql absent.
- Exact baseline commands (not yet run, BLOCKED rows): make setup; make fmt-check; make lint; make typecheck; make import-linter; (backend) uv run pytest -q; npm test --workspace=frontend --workspace=mobile; make test-golden; make drift; npm run build --workspace=frontend; npm run test:e2e --workspace=frontend; (backend) uvx pip-audit; npm audit --audit-level=high; gitleaks (secret-scan job, fetch-depth 0); make check.
- RM-02..07 doc reconciliation: closure report 23/25 VERIFIED (92%), AUD-024 + AUD-040 PARTIAL, on 2600d95-era uncommitted tree; STATUS.md stale 2026-12-24. Re-verify against fbf745e code/tests before any PASS.
- AUD-023/034/048 + RM-08 freeze: see P01 rows; RM-08 frozen in prior slice, Phase 02 starts only after Phase 01 prerequisites close.

## Ledger

| ID | Phase | Atomic task | Trace | Depends | Acceptance / oracle | Status | Evidence / command / exit | Changed paths | Reviewer / commit | Residual risk |
|---|---|---|---|---|---|---|---|---|---|---|
| P01-001 | 01 Baseline | Verify remote owner/repo/branch and exact origin/main SHA | Protocol 1 |  | SHA equals fbf745e9764155a6720d3ca5f7e906930bc1db87 | PASS | git ls-remote exit 0; GitHub list_commits confirms | | | |
| P01-002 | 01 Baseline | Create isolated clean worktree/clone at ~/workspace/siftly-master from origin/main; preserve closure candidate 108 paths untouched | Protocol 1 | P01-001 | Clean tree at start; closure dir unmodified | PASS | clone exit 0, HEAD fbf745e, status empty at creation; closure status count 108 before, not touched after | | | |
| P01-003 | 01 Baseline | Read AGENTS.md, Makefile, STATUS.md, docs/README.md, scope, audit roadmap, remediation closure, CI workflow (plain text) | Protocol 2 | P01-002 | Conflicts recorded, no stale doc treated as proof | PASS | Read 2026-12-31; STATUS dated 2026-12-24 stale vs fbf745e 2026-12-27 | | | |
| P01-004 | 01 Baseline | Record environment versions (git/Python/Node/npm; pnpm/yarn/docker/psql absent) | Phase 01 | P01-002 | Exact versions or absence recorded | PASS | git 2.43.0; Python 3.12.3; Node v24.22.1; npm 10.9.4; pnpm/yarn/docker/psql not found (exit 127 probe) | | | |
| P01-005 | 01 Baseline | Verify CI on fbf745e from GitHub notification (run 52082719205) | Phase 01 | P01-001 | Job-level pass/fail named | FAIL | CI red: playwright FAIL 1m55s, secret-scan FAIL 8s, frontend-and-mobile FAIL 1m59s; backend PASS 3m15s, generated-files PASS 26s | | | |
| P01-006 | 01 Baseline | CI job baseline: backend | .github/workflows/ci.yml | P01-005 | Job green on exact SHA | PASS | Run 52082719205 notification 2026-12-27T13:43+05:00 | | | |
| P01-007 | 01 Baseline | CI job baseline: generated-files | .github/workflows/ci.yml | P01-005 | Job green on exact SHA | PASS | Run 52082719205 notification 2026-12-27T13:43+05:00 | | | |
| P01-008 | 01 Baseline | CI job baseline: frontend-and-mobile | .github/workflows/ci.yml | P01-005 | Job green on exact SHA | FAIL | Run 52082719205 notification 2026-12-27T13:43+05:00 | | | |
| P01-009 | 01 Baseline | CI job baseline: playwright | .github/workflows/ci.yml | P01-005 | Job green on exact SHA | FAIL | Run 52082719205 notification 2026-12-27T13:43+05:00 | | | |
| P01-010 | 01 Baseline | CI job baseline: secret-scan | .github/workflows/ci.yml | P01-005 | Job green on exact SHA | FAIL | Run 52082719205 notification 2026-12-27T13:43+05:00 | | | |
| P01-011 | 01 Baseline | Obtain explicit user go-ahead to execute repo content after execution-risk check flagged the clone result | Safety gate | P01-002 | User says go ahead in plain words; only then run setup/tests/git inside repo | ACTIVE | BLOCKER: system security notice prohibits running/installing/building/testing/git-in-repo until user confirms. This is the sole ACTIVE row. | | | |
| P01-012 | 01 Baseline | Baseline check exact command+exit code: make setup (uv sync --all-extras; npm ci) | Makefile/CI | P01-011 | Command run on clean fbf745e, exit code + counts recorded, no pipe masking | BLOCKED | Not run: execution-risk gate P01-011 | | | |
| P01-013 | 01 Baseline | Baseline check exact command+exit code: make fmt-check | Makefile/CI | P01-011 | Command run on clean fbf745e, exit code + counts recorded, no pipe masking | BLOCKED | Not run: execution-risk gate P01-011 | | | |
| P01-014 | 01 Baseline | Baseline check exact command+exit code: make lint | Makefile/CI | P01-011 | Command run on clean fbf745e, exit code + counts recorded, no pipe masking | BLOCKED | Not run: execution-risk gate P01-011 | | | |
| P01-015 | 01 Baseline | Baseline check exact command+exit code: make typecheck | Makefile/CI | P01-011 | Command run on clean fbf745e, exit code + counts recorded, no pipe masking | BLOCKED | Not run: execution-risk gate P01-011 | | | |
| P01-016 | 01 Baseline | Baseline check exact command+exit code: make import-linter | Makefile/CI | P01-011 | Command run on clean fbf745e, exit code + counts recorded, no pipe masking | BLOCKED | Not run: execution-risk gate P01-011 | | | |
| P01-017 | 01 Baseline | Baseline check exact command+exit code: backend: uv run pytest -q | Makefile/CI | P01-011 | Command run on clean fbf745e, exit code + counts recorded, no pipe masking | BLOCKED | Not run: execution-risk gate P01-011 | | | |
| P01-018 | 01 Baseline | Baseline check exact command+exit code: frontend+mobile: npm test | Makefile/CI | P01-011 | Command run on clean fbf745e, exit code + counts recorded, no pipe masking | BLOCKED | Not run: execution-risk gate P01-011 | | | |
| P01-019 | 01 Baseline | Baseline check exact command+exit code: make test-golden | Makefile/CI | P01-011 | Command run on clean fbf745e, exit code + counts recorded, no pipe masking | BLOCKED | Not run: execution-risk gate P01-011 | | | |
| P01-020 | 01 Baseline | Baseline check exact command+exit code: make drift / generated-files check | Makefile/CI | P01-011 | Command run on clean fbf745e, exit code + counts recorded, no pipe masking | BLOCKED | Not run: execution-risk gate P01-011 | | | |
| P01-021 | 01 Baseline | Baseline check exact command+exit code: frontend production build | Makefile/CI | P01-011 | Command run on clean fbf745e, exit code + counts recorded, no pipe masking | BLOCKED | Not run: execution-risk gate P01-011 | | | |
| P01-022 | 01 Baseline | Baseline check exact command+exit code: Playwright e2e (chromium) | Makefile/CI | P01-011 | Command run on clean fbf745e, exit code + counts recorded, no pipe masking | BLOCKED | Not run: execution-risk gate P01-011 | | | |
| P01-023 | 01 Baseline | Baseline check exact command+exit code: pip-audit | Makefile/CI | P01-011 | Command run on clean fbf745e, exit code + counts recorded, no pipe masking | BLOCKED | Not run: execution-risk gate P01-011 | | | |
| P01-024 | 01 Baseline | Baseline check exact command+exit code: npm audit --audit-level=high | Makefile/CI | P01-011 | Command run on clean fbf745e, exit code + counts recorded, no pipe masking | BLOCKED | Not run: execution-risk gate P01-011 | | | |
| P01-025 | 01 Baseline | Baseline check exact command+exit code: gitleaks secret-scan (full history) | Makefile/CI | P01-011 | Command run on clean fbf745e, exit code + counts recorded, no pipe masking | BLOCKED | Not run: execution-risk gate P01-011 | | | |
| P01-026 | 01 Baseline | Baseline check exact command+exit code: make check (aggregate) | Makefile/CI | P01-011 | Command run on clean fbf745e, exit code + counts recorded, no pipe masking | BLOCKED | Not run: execution-risk gate P01-011 | | | |
| P01-027 | 01 Baseline | Reproduce before-evidence (redacted): no-company chat gating on web | Phase 01 | P01-011 | Repro steps, expected vs actual, screenshot/trace redacted | BLOCKED | Not run: execution-risk gate; no live client started | | | |
| P01-028 | 01 Baseline | Reproduce before-evidence (redacted): no-company chat gating on mobile | Phase 01 | P01-011 | Repro steps, expected vs actual, screenshot/trace redacted | BLOCKED | Not run: execution-risk gate; no live client started | | | |
| P01-029 | 01 Baseline | Reproduce before-evidence (redacted): repeated/boilerplate answers to different questions on web | Phase 01 | P01-011 | Repro steps, expected vs actual, screenshot/trace redacted | BLOCKED | Not run: execution-risk gate; no live client started | | | |
| P01-030 | 01 Baseline | Reproduce before-evidence (redacted): repeated/boilerplate answers to different questions on mobile | Phase 01 | P01-011 | Repro steps, expected vs actual, screenshot/trace redacted | BLOCKED | Not run: execution-risk gate; no live client started | | | |
| P01-031 | 01 Baseline | Reproduce before-evidence (redacted): disconnected evidence/source actions on web | Phase 01 | P01-011 | Repro steps, expected vs actual, screenshot/trace redacted | BLOCKED | Not run: execution-risk gate; no live client started | | | |
| P01-032 | 01 Baseline | Reproduce before-evidence (redacted): disconnected evidence/source actions on mobile | Phase 01 | P01-011 | Repro steps, expected vs actual, screenshot/trace redacted | BLOCKED | Not run: execution-risk gate; no live client started | | | |
| P01-033 | 01 Baseline | Reproduce before-evidence (redacted): public technical labels (FYP/FR/M/RM/audit codes) on web | Phase 01 | P01-011 | Repro steps, expected vs actual, screenshot/trace redacted | BLOCKED | Not run: execution-risk gate; no live client started | | | |
| P01-034 | 01 Baseline | Reproduce before-evidence (redacted): public technical labels (FYP/FR/M/RM/audit codes) on mobile | Phase 01 | P01-011 | Repro steps, expected vs actual, screenshot/trace redacted | BLOCKED | Not run: execution-risk gate; no live client started | | | |
| P01-035 | 01 Baseline | Reproduce before-evidence (redacted): peer selection limits on web | Phase 01 | P01-011 | Repro steps, expected vs actual, screenshot/trace redacted | BLOCKED | Not run: execution-risk gate; no live client started | | | |
| P01-036 | 01 Baseline | Reproduce before-evidence (redacted): peer selection limits on mobile | Phase 01 | P01-011 | Repro steps, expected vs actual, screenshot/trace redacted | BLOCKED | Not run: execution-risk gate; no live client started | | | |
| P01-037 | 01 Baseline | Reproduce before-evidence (redacted): exported link failures on web | Phase 01 | P01-011 | Repro steps, expected vs actual, screenshot/trace redacted | BLOCKED | Not run: execution-risk gate; no live client started | | | |
| P01-038 | 01 Baseline | Reproduce before-evidence (redacted): exported link failures on mobile | Phase 01 | P01-011 | Repro steps, expected vs actual, screenshot/trace redacted | BLOCKED | Not run: execution-risk gate; no live client started | | | |
| P01-039 | 01 Baseline | Reconcile RM-02 (AUD-005/041/049) original finding vs closure evidence vs current main code/tests | RM-02 | P01-003 | Each issue: verified/partial/open on fbf745e with test evidence, not doc claim alone | BLOCKED | Doc-level: closure report claims 23/25 verified, AUD-024+AUD-040 partial (92%, on 2600d95-era tree); code/test re-verification blocked by P01-011 | | | |
| P01-040 | 01 Baseline | Reconcile RM-03 (AUD-002/003/004/030) original finding vs closure evidence vs current main code/tests | RM-03 | P01-003 | Each issue: verified/partial/open on fbf745e with test evidence, not doc claim alone | BLOCKED | Doc-level: closure report claims 23/25 verified, AUD-024+AUD-040 partial (92%, on 2600d95-era tree); code/test re-verification blocked by P01-011 | | | |
| P01-041 | 01 Baseline | Reconcile RM-04 (AUD-008/012/024/025/040) original finding vs closure evidence vs current main code/tests | RM-04 | P01-003 | Each issue: verified/partial/open on fbf745e with test evidence, not doc claim alone | BLOCKED | Doc-level: closure report claims 23/25 verified, AUD-024+AUD-040 partial (92%, on 2600d95-era tree); code/test re-verification blocked by P01-011 | | | |
| P01-042 | 01 Baseline | Reconcile RM-05 (AUD-013/026/027/040) original finding vs closure evidence vs current main code/tests | RM-05 | P01-003 | Each issue: verified/partial/open on fbf745e with test evidence, not doc claim alone | BLOCKED | Doc-level: closure report claims 23/25 verified, AUD-024+AUD-040 partial (92%, on 2600d95-era tree); code/test re-verification blocked by P01-011 | | | |
| P01-043 | 01 Baseline | Reconcile RM-06 (AUD-006/007/009/011/029/040) original finding vs closure evidence vs current main code/tests | RM-06 | P01-003 | Each issue: verified/partial/open on fbf745e with test evidence, not doc claim alone | BLOCKED | Doc-level: closure report claims 23/25 verified, AUD-024+AUD-040 partial (92%, on 2600d95-era tree); code/test re-verification blocked by P01-011 | | | |
| P01-044 | 01 Baseline | Reconcile RM-07 (AUD-009/010/011/021/022/028/029) original finding vs closure evidence vs current main code/tests | RM-07 | P01-003 | Each issue: verified/partial/open on fbf745e with test evidence, not doc claim alone | BLOCKED | Doc-level: closure report claims 23/25 verified, AUD-024+AUD-040 partial (92%, on 2600d95-era tree); code/test re-verification blocked by P01-011 | | | |
| P01-045 | 01 Baseline | Reconcile AUD-024 partial: price-bar prior values not retained row-wise | AUD-024 | P01-011 | Versioned price-bar history or explicit residual | BLOCKED | Closure report partial; fix is Phase 02 scope | | | |
| P01-046 | 01 Baseline | Reconcile AUD-040 partial: BEA T10101/T20804 live unverified (no key); caches/unsigned/Piotroski parts | AUD-040 | P01-011 | Live BEA shape verified with free key or exact blocker | BLOCKED | No BEA key configured per closure report; free-only | | | |
| P01-047 | 01 Baseline | AUD-023 definition: export_report_bundle live-joins M2 statements for provenance+prior2 (export_bundle.py:183-185) | AUD-023/RM-08 | P01-003 | Definition pinned for Phase 02 | PASS | issues.json + register + roadmap RM-08 | | | |
| P01-048 | 01 Baseline | AUD-034 definition: CSV _safe_cell skips leading '-' and item.value (export_csv.py:40-44) | AUD-034/RM-08 | P01-003 | Definition pinned for Phase 02 | PASS | issues.json + register | | | |
| P01-049 | 01 Baseline | AUD-048 definition: check_evidence skips timestamp/inputs/output_label/contract_version + 7 hygiene items | AUD-048/RM-08/RM-11 | P01-003 | All 8 sub-items enumerated in Phase 02/10 | PASS | issues.json root_cause | | | |
| P01-050 | 01 Baseline | RM-08 freeze status: frozen in RM-02..07 slice; master spec Phase 02 orders it after Phase 01 prerequisites; unresolved authority reported | RM-08 | P01-003 | No RM-08 code until Phase 01 prerequisites close + freeze lifted by this mandate | PASS | FYP_CORE_SCOPE + closure report: 'RM-08 frozen'; parent task: reconcile, do not bypass | | | |
| P01-051 | 01 Baseline | Diagnose+fix frontend-and-mobile CI failure (fmt/lint/typecheck/test/build/audit step) without weakening | CI | P01-011 | Root cause, smallest fix, job-equivalent local pass | BLOCKED | Execution-risk gate; step unknown from notification | | | |
| P01-052 | 01 Baseline | Diagnose+fix Playwright CI failure without weakening | CI | P01-011 | Root cause, trace, local e2e pass | BLOCKED | Execution-risk gate | | | |
| P01-053 | 01 Baseline | Triage secret-scan CI failure: if real secret, STOP that item, report, rotate via owner; never expose value | CI/FR-23 | P01-011 | Finding classified real/false-positive without printing secret; no allowlist weakening | BLOCKED | Execution-risk gate; secret value not inspected/printed | | | |
| P01-054 | 01 Baseline | Inventory regeneration: interfaces (195 claim), metrics (26), risk rules (8), integration 55/35/102/3 — recount from tree | Protocol 7 | P01-011 | Counts regenerated, discrepancies explained | BLOCKED | Execution-risk gate; 26 metrics confirmed in config/metrics.yaml v1.1.0 by reading | | | |
| P01-055 | 01 Baseline | Create resumable ledger expanding all 13 phases into atomic IDs in docs structure | Protocol 4 | P01-003 | One ACTIVE row; statuses TODO/ACTIVE/VERIFYING/PASS/FAIL/BLOCKED/N/A | PASS | Staged outside repo pending P01-011; intended path docs/06-management/master-implementation-ledger.md | | | |
| P01-056 | 01 Baseline | Commit coherent Phase 01 slice locally only (no push) | Parent task | P01-011 | Local commit SHA recorded in next ledger update | BLOCKED | No git-in-repo until P01-011; nothing committed | | | |
| P02-001 | 02 RM-08 evidence | Typed versioned Source entity (publisher/title/doc-id/canonical URL/pub+retrieval times/license/display rights) | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-002 | 02 RM-08 evidence | Typed Locator (printed/PDF page, table, section, XBRL concept, accession, context, API series, observation date) | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-003 | 02 RM-08 evidence | Typed Observation (company/jurisdiction/currency/scale/original+normalized/precision/unit/validation state) | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-004 | 02 RM-08 evidence | Typed Transformation + formula-version lineage | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-005 | 02 RM-08 evidence | Typed Calculation with substituted inputs | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-006 | 02 RM-08 evidence | Typed Claim bound to calculation/observation | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-007 | 02 RM-08 evidence | Snapshot freeze: all periods incl prior2 inside immutable snapshot (AUD-023) | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-008 | 02 RM-08 evidence | Snapshot freeze: formula versions + input lineage + citations | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-009 | 02 RM-08 evidence | Export reads frozen snapshot only — zero live M2 join (AUD-023 regression) | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-010 | 02 RM-08 evidence | Source history preserved through corrections/restatements (supersession chain) | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-011 | 02 RM-08 evidence | Distinguish provider fact vs derived vs project rule vs user assumption vs explanation in schema+UI | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-012 | 02 RM-08 evidence | Integrity metadata (hash/version) on sources and snapshots | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-013 | 02 RM-08 evidence | CSV formula injection: escape leading '-' non-numeric (AUD-034) | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-014 | 02 RM-08 evidence | CSV formula injection: guard item.value and all free-text cells (=,+,-,@,tab,CR) | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-015 | 02 RM-08 evidence | check_evidence validates timestamp (AUD-048a) | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-016 | 02 RM-08 evidence | check_evidence validates inputs (AUD-048b) | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-017 | 02 RM-08 evidence | check_evidence validates output_label (AUD-048c) | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-018 | 02 RM-08 evidence | check_evidence validates contract_version (AUD-048d) | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-019 | 02 RM-08 evidence | AUD-048e M4 bulk inserts | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-020 | 02 RM-08 evidence | AUD-048f cache sa.inspect in filing_event_repository | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-021 | 02 RM-08 evidence | AUD-048g share_price withheld only on price metrics | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-022 | 02 RM-08 evidence | AUD-048h parse_volume None handling explicit | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-023 | 02 RM-08 evidence | AUD-048i rounding mode single documented convention | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-024 | 02 RM-08 evidence | AUD-048j local LLM in /health | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-025 | 02 RM-08 evidence | AUD-048k hardcoded M4 names to config/catalogue | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-026 | 02 RM-08 evidence | Backfill only provable provenance links; unknown historical provenance explicit | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-027 | 02 RM-08 evidence | Migration up on clean disposable PostgreSQL | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-028 | 02 RM-08 evidence | Migration up on upgraded disposable PostgreSQL | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-029 | 02 RM-08 evidence | Backup restore test with frozen snapshots | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-030 | 02 RM-08 evidence | Rollback test | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-031 | 02 RM-08 evidence | Previous snapshot unchanged after source revision (test) | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-032 | 02 RM-08 evidence | Previous snapshot unchanged after cache deletion (test) | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-033 | 02 RM-08 evidence | Previous snapshot unchanged after formula change (test) | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-034 | 02 RM-08 evidence | Price-bar prior-value retention versioned rows (AUD-024 residual) | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P02-035 | 02 RM-08 evidence | OpenAPI + generated clients + contract tests updated together | FR-9/AUD-023/034/048 | Phase 01 prerequisites + RM-08 freeze lift | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P03-001 | 03 Evidence usable | Surface inventory+evidence wiring: landing (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-002 | 03 Evidence usable | Surface inventory+evidence wiring: market (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-003 | 03 Evidence usable | Surface inventory+evidence wiring: search (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-004 | 03 Evidence usable | Surface inventory+evidence wiring: dashboards (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-005 | 03 Evidence usable | Surface inventory+evidence wiring: profiles (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-006 | 03 Evidence usable | Surface inventory+evidence wiring: statements (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-007 | 03 Evidence usable | Surface inventory+evidence wiring: metrics (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-008 | 03 Evidence usable | Surface inventory+evidence wiring: ratios (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-009 | 03 Evidence usable | Surface inventory+evidence wiring: valuation (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-010 | 03 Evidence usable | Surface inventory+evidence wiring: risk (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-011 | 03 Evidence usable | Surface inventory+evidence wiring: screeners (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-012 | 03 Evidence usable | Surface inventory+evidence wiring: peers (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-013 | 03 Evidence usable | Surface inventory+evidence wiring: charts (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-014 | 03 Evidence usable | Surface inventory+evidence wiring: portfolio (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-015 | 03 Evidence usable | Surface inventory+evidence wiring: watchlists (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-016 | 03 Evidence usable | Surface inventory+evidence wiring: news (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-017 | 03 Evidence usable | Surface inventory+evidence wiring: events (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-018 | 03 Evidence usable | Surface inventory+evidence wiring: exposures (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-019 | 03 Evidence usable | Surface inventory+evidence wiring: scenarios (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-020 | 03 Evidence usable | Surface inventory+evidence wiring: education (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-021 | 03 Evidence usable | Surface inventory+evidence wiring: saved research (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-022 | 03 Evidence usable | Surface inventory+evidence wiring: alerts (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-023 | 03 Evidence usable | Surface inventory+evidence wiring: chat (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-024 | 03 Evidence usable | Surface inventory+evidence wiring: voice transcripts (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-025 | 03 Evidence usable | Surface inventory+evidence wiring: reports (present/missing dependency documented) | Phase 03 | Phase 02 | Every claim/group has accessible source action or honest not-available | TODO |  | | | |
| P03-026 | 03 Evidence usable | Source panel: plain meaning+publisher+date+period+units+exact location | Phase 03 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P03-027 | 03 Evidence usable | Source panel: formula+substituted inputs+transformations+result+rounding | Phase 03 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P03-028 | 03 Evidence usable | Source panel: assumptions+applicability+freshness+limitations | Phase 03 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P03-029 | 03 Evidence usable | Open original document at verified locator; reproduce result | Phase 03 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P03-030 | 03 Evidence usable | Keyboard access to source actions/panels | Phase 03 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P03-031 | 03 Evidence usable | Touch targets mobile | Phase 03 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P03-032 | 03 Evidence usable | Screen-reader labels/announcements | Phase 03 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P03-033 | 03 Evidence usable | Chart data tables | Phase 03 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P03-034 | 03 Evidence usable | RTL (Urdu) source panels | Phase 03 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P03-035 | 03 Evidence usable | Mobile deep links to evidence | Phase 03 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P03-036 | 03 Evidence usable | Deterministic link generation from trusted metadata only | Phase 03 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P03-037 | 03 Evidence usable | Link validation: protocol/destination/redirect/document identity/section/supporting content | Phase 03 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P03-038 | 03 Evidence usable | Browser link click tests | Phase 03 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P03-039 | 03 Evidence usable | Mobile link click tests | Phase 03 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P03-040 | 03 Evidence usable | PDF annotation link tests | Phase 03 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P03-041 | 03 Evidence usable | Workbook hyperlink tests | Phase 03 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P03-042 | 03 Evidence usable | Deep-link failure fallback: canonical doc + verified locator; access/outage labels; no paywall bypass/token leak | Phase 03 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P03-043 | 03 Evidence usable | Repeatable link audit: timeouts/bounded retries/provider limits/dated broken-link report | Phase 03 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P03-044 | 03 Evidence usable | Remove FYP/university/FR/M/RM/audit codes/raw IDs/debug copy from product+exports+assistant | Phase 03 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P03-045 | 03 Evidence usable | Keep tickers/accessions; technical IDs only in secured diagnostics/API/academic records | Phase 03 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P03-046 | 03 Evidence usable | Localized plain-language errors EN/UR | Phase 03 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P04-001 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-001 Revenue growth | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-002 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-002 Net income growth | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-003 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-003 Gross margin | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-004 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-004 Operating margin | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-005 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-005 Net margin | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-006 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-006 ROE | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-007 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-007 ROA | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-008 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-008 ROIC | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-009 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-009 Current ratio | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-010 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-010 Quick ratio | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-011 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-011 Debt-to-equity | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-012 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-012 Debt-to-assets | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-013 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-013 Interest coverage | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-014 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-014 Operating cash flow | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-015 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-015 Free cash flow | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-016 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-016 FCF margin | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-017 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-017 Asset turnover | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-018 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-018 Inventory turnover | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-019 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-019 Receivables turnover | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-020 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-020 P/E | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-021 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-021 P/B | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-022 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-022 EV/EBITDA | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-023 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-023 Dividend yield | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-024 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-024 Piotroski F-Score | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-025 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-025 Altman Z-Score | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-026 | 04 Methodology refs | Formula record+verified reference+methodology page+worked example+test: MET-026 Sloan accrual ratio | FR-21/config 1.1.0 | Phase 02 | Expression/vars/units/period/denominator/missing/precision/limits; book author/title/edition/year/chapter/page/ISBN inspected or BLOCKED missing-page | TODO |  | | | |
| P04-027 | 04 Methodology refs | Risk rule record+reference/threshold rationale+sensitivity: RULE-001 | FR-5/6/D103 | Phase 02 | Project-chosen thresholds labelled, never attributed to author | TODO |  | | | |
| P04-028 | 04 Methodology refs | Risk rule record+reference/threshold rationale+sensitivity: RULE-002 | FR-5/6/D103 | Phase 02 | Project-chosen thresholds labelled, never attributed to author | TODO |  | | | |
| P04-029 | 04 Methodology refs | Risk rule record+reference/threshold rationale+sensitivity: RULE-003 | FR-5/6/D103 | Phase 02 | Project-chosen thresholds labelled, never attributed to author | TODO |  | | | |
| P04-030 | 04 Methodology refs | Risk rule record+reference/threshold rationale+sensitivity: RULE-004 | FR-5/6/D103 | Phase 02 | Project-chosen thresholds labelled, never attributed to author | TODO |  | | | |
| P04-031 | 04 Methodology refs | Risk rule record+reference/threshold rationale+sensitivity: RULE-005 | FR-5/6/D103 | Phase 02 | Project-chosen thresholds labelled, never attributed to author | TODO |  | | | |
| P04-032 | 04 Methodology refs | Risk rule record+reference/threshold rationale+sensitivity: RULE-006 | FR-5/6/D103 | Phase 02 | Project-chosen thresholds labelled, never attributed to author | TODO |  | | | |
| P04-033 | 04 Methodology refs | Risk rule record+reference/threshold rationale+sensitivity: RULE-007 | FR-5/6/D103 | Phase 02 | Project-chosen thresholds labelled, never attributed to author | TODO |  | | | |
| P04-034 | 04 Methodology refs | Risk rule record+reference/threshold rationale+sensitivity: RULE-008 | FR-5/6/D103 | Phase 02 | Project-chosen thresholds labelled, never attributed to author | TODO |  | | | |
| P04-035 | 04 Methodology refs | Enumerate derived inputs/growth/annualization/peer stats/FX/valuation/scoring/adjustments/scenarios from code+config | Phase 04 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P04-036 | 04 Methodology refs | CI fails on missing formula-reference mapping | Phase 04 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P04-037 | 04 Methodology refs | CI fails on orphan references | Phase 04 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P04-038 | 04 Methodology refs | CI fails on version drift code/config/docs/thesis | Phase 04 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P04-039 | 04 Methodology refs | Primary sources: Piotroski original paper (DOI/pages/equation) | Phase 04 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P04-040 | 04 Methodology refs | Primary sources: Altman original (variant selection verified) | Phase 04 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P04-041 | 04 Methodology refs | Primary sources: Sloan original | Phase 04 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P04-042 | 04 Methodology refs | Standards: official version+paragraph for accounting definitions | Phase 04 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P04-043 | 04 Methodology refs | Unpaginated sources: exact section+stable link | Phase 04 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P04-044 | 04 Methodology refs | Adaptations documented difference-by-difference | Phase 04 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P04-045 | 04 Methodology refs | Inaccessible edition: missing page BLOCKED, lawful alternative not presented as that book; no redistribution | Phase 04 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P04-046 | 04 Methodology refs | Same versioned references in product/exports/docs/thesis | Phase 04 | Phase 02 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-001 | 05 Peers | Manual multi-company selection web | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-002 | 05 Peers | Manual multi-company selection mobile | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-003 | 05 Peers | Automatic peers with inclusion reasons | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-004 | 05 Peers | Automatic peers with exclusion reasons | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-005 | 05 Peers | Peer criteria: industry | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-006 | 05 Peers | Peer criteria: segment mix | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-007 | 05 Peers | Peer criteria: size/revenue | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-008 | 05 Peers | Peer criteria: geography | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-009 | 05 Peers | Peer criteria: fiscal dates | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-010 | 05 Peers | Peer criteria: accounting basis/operating characteristics | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-011 | 05 Peers | Sector rules financial companies | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-012 | 05 Peers | Sector rules nonfinancial companies | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-013 | 05 Peers | Small groups handling | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-014 | 05 Peers | Missing periods handling | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-015 | 05 Peers | Restatements handling | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-016 | 05 Peers | Outliers handling | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-017 | 05 Peers | Negative bases handling | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-018 | 05 Peers | Mismatched currencies handling | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-019 | 05 Peers | Mismatched fiscal years handling | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-020 | 05 Peers | Target excluded from own benchmark (test) | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-021 | 05 Peers | Eligible count per metric displayed | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-022 | 05 Peers | Normalization displayed; excluded data listed | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-023 | 05 Peers | No silent annual/quarterly/TTM mixing | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-024 | 05 Peers | Individual view: plain differences/drivers/risks/definitions/evidence | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-025 | 05 Peers | Professional view: side-by-side statements | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-026 | 05 Peers | Professional view: common-size analysis | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-027 | 05 Peers | Professional view: custom periods+metrics | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-028 | 05 Peers | Professional view: multi-year trends+CAGR | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-029 | 05 Peers | Professional view: margins/cash flow/efficiency/liquidity/leverage/dividends/valuation/exposure | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-030 | 05 Peers | Professional view: accounting adjustments | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-031 | 05 Peers | Downloadable comparisons with evidence | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-032 | 05 Peers | Meaningful unavailability reasons | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-033 | 05 Peers | Drivers explained without unsupported causality | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-034 | 05 Peers | Median-and-range only; no ranking/best company (test) | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-035 | 05 Peers | Percentile conflict recorded as pending decision if prohibited (no governance bypass) | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-036 | 05 Peers | Manual cohort independent-calculation test | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-037 | 05 Peers | Automatic cohort independent-calculation test | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P05-038 | 05 Peers | Cross-market normalization test (PK/US, authorized data only) | FR-7/8 | Phase 02-04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-001 | 06 Reports | Report section with evidence: company overview | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-002 | 06 Reports | Report section with evidence: executive summary | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-003 | 06 Reports | Report section with evidence: business/revenue segments | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-004 | 06 Reports | Report section with evidence: financial statements | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-005 | 06 Reports | Report section with evidence: performance | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-006 | 06 Reports | Report section with evidence: profitability | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-007 | 06 Reports | Report section with evidence: liquidity | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-008 | 06 Reports | Report section with evidence: solvency | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-009 | 06 Reports | Report section with evidence: cash flow | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-010 | 06 Reports | Report section with evidence: earnings quality | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-011 | 06 Reports | Report section with evidence: valuation | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-012 | 06 Reports | Report section with evidence: growth | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-013 | 06 Reports | Report section with evidence: dividends | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-014 | 06 Reports | Report section with evidence: peers | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-015 | 06 Reports | Report section with evidence: ownership | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-016 | 06 Reports | Report section with evidence: management | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-017 | 06 Reports | Report section with evidence: economic exposure | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-018 | 06 Reports | Report section with evidence: recent developments | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-019 | 06 Reports | Report section with evidence: risks | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-020 | 06 Reports | Report section with evidence: scenarios | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-021 | 06 Reports | Report section with evidence: limitations | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-022 | 06 Reports | Report section with evidence: methodology | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-023 | 06 Reports | Report section with evidence: references | FR-9/10 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-024 | 06 Reports | Interactive web report | Phase 06 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-025 | 06 Reports | Interactive mobile report | Phase 06 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-026 | 06 Reports | Accessible downloadable PDF | Phase 06 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-027 | 06 Reports | Excel workbook with hyperlinks+formula safety | Phase 06 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-028 | 06 Reports | CSV export (existing, AUD-034-safe) | Phase 06 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-029 | 06 Reports | Custom periods | Phase 06 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-030 | 06 Reports | Saved immutable reports | Phase 06 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-031 | 06 Reports | Historical comparison | Phase 06 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-032 | 06 Reports | Charts with data tables | Phase 06 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-033 | 06 Reports | Freshness indicators | Phase 06 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-034 | 06 Reports | Data-quality indicators | Phase 06 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-035 | 06 Reports | Observed facts separated from scenarios/explanations | Phase 06 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-036 | 06 Reports | Urdu typography/shaping in exports | Phase 06 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-037 | 06 Reports | Page breaks/tables/units/bookmarks/links/printed references | Phase 06 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-038 | 06 Reports | Empty-data report | Phase 06 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-039 | 06 Reports | Restricted-data report | Phase 06 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-040 | 06 Reports | Permissions on exports | Phase 06 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-041 | 06 Reports | Exact agreement export vs originating snapshot (test) | Phase 06 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P06-042 | 06 Reports | Render+inspect real exports (not just opens) | Phase 06 | Phase 02-05 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P07-001 | 07 Retrieval+tools | Licensed versioned knowledge collection: education | Phase 07 | Phase 04 | License/language/jurisdiction/version/page/section/validity tracked; refresh/withdraw/re-index | TODO |  | | | |
| P07-002 | 07 Retrieval+tools | Licensed versioned knowledge collection: academic methods | Phase 07 | Phase 04 | License/language/jurisdiction/version/page/section/validity tracked; refresh/withdraw/re-index | TODO |  | | | |
| P07-003 | 07 Retrieval+tools | Licensed versioned knowledge collection: accounting definitions | Phase 07 | Phase 04 | License/language/jurisdiction/version/page/section/validity tracked; refresh/withdraw/re-index | TODO |  | | | |
| P07-004 | 07 Retrieval+tools | Licensed versioned knowledge collection: product workflows | Phase 07 | Phase 04 | License/language/jurisdiction/version/page/section/validity tracked; refresh/withdraw/re-index | TODO |  | | | |
| P07-005 | 07 Retrieval+tools | Licensed versioned knowledge collection: company disclosures | Phase 07 | Phase 04 | License/language/jurisdiction/version/page/section/validity tracked; refresh/withdraw/re-index | TODO |  | | | |
| P07-006 | 07 Retrieval+tools | Licensed versioned knowledge collection: economic indicators | Phase 07 | Phase 04 | License/language/jurisdiction/version/page/section/validity tracked; refresh/withdraw/re-index | TODO |  | | | |
| P07-007 | 07 Retrieval+tools | Licensed versioned knowledge collection: published events | Phase 07 | Phase 04 | License/language/jurisdiction/version/page/section/validity tracked; refresh/withdraw/re-index | TODO |  | | | |
| P07-008 | 07 Retrieval+tools | Licensed versioned knowledge collection: peer methodology | Phase 07 | Phase 04 | License/language/jurisdiction/version/page/section/validity tracked; refresh/withdraw/re-index | TODO |  | | | |
| P07-009 | 07 Retrieval+tools | Licensed versioned knowledge collection: bilingual terminology | Phase 07 | Phase 04 | License/language/jurisdiction/version/page/section/validity tracked; refresh/withdraw/re-index | TODO |  | | | |
| P07-010 | 07 Retrieval+tools | Index approved public product guidance matching released behavior; exclude private notes/secrets/dev instructions | Phase 07 | Phase 04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P07-011 | 07 Retrieval+tools | Permission-filtered lexical retrieval | Phase 07 | Phase 04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P07-012 | 07 Retrieval+tools | Permission-filtered semantic retrieval | Phase 07 | Phase 04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P07-013 | 07 Retrieval+tools | Entity aliases + ticker disambiguation | Phase 07 | Phase 04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P07-014 | 07 Retrieval+tools | Temporal filters | Phase 07 | Phase 04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P07-015 | 07 Retrieval+tools | Relevance checks | Phase 07 | Phase 04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P07-016 | 07 Retrieval+tools | Deduplication | Phase 07 | Phase 04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P07-017 | 07 Retrieval+tools | Retrieval evaluation known relevant/irrelevant | Phase 07 | Phase 04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P07-018 | 07 Retrieval+tools | Untrusted docs/user text handling; validated bounded claims before generation | Phase 07 | Phase 04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P07-019 | 07 Retrieval+tools | No raw untrusted files/personal records to external model | Phase 07 | Phase 04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P07-020 | 07 Retrieval+tools | NewsPulse validation: relevance/permissions/timestamps/duplicates/source content (if integrated) | Phase 07 | Phase 04 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P07-021 | 07 Retrieval+tools | Typed allowlisted read-only tool with per-call permissions: company lookup | Phase 07 | Phase 02 | Bounded calls/timeouts/partial results; no model-authored SQL/arbitrary network | TODO |  | | | |
| P07-022 | 07 Retrieval+tools | Typed allowlisted read-only tool with per-call permissions: statements | Phase 07 | Phase 02 | Bounded calls/timeouts/partial results; no model-authored SQL/arbitrary network | TODO |  | | | |
| P07-023 | 07 Retrieval+tools | Typed allowlisted read-only tool with per-call permissions: metrics | Phase 07 | Phase 02 | Bounded calls/timeouts/partial results; no model-authored SQL/arbitrary network | TODO |  | | | |
| P07-024 | 07 Retrieval+tools | Typed allowlisted read-only tool with per-call permissions: peers | Phase 07 | Phase 02 | Bounded calls/timeouts/partial results; no model-authored SQL/arbitrary network | TODO |  | | | |
| P07-025 | 07 Retrieval+tools | Typed allowlisted read-only tool with per-call permissions: historical changes | Phase 07 | Phase 02 | Bounded calls/timeouts/partial results; no model-authored SQL/arbitrary network | TODO |  | | | |
| P07-026 | 07 Retrieval+tools | Typed allowlisted read-only tool with per-call permissions: risk | Phase 07 | Phase 02 | Bounded calls/timeouts/partial results; no model-authored SQL/arbitrary network | TODO |  | | | |
| P07-027 | 07 Retrieval+tools | Typed allowlisted read-only tool with per-call permissions: screens | Phase 07 | Phase 02 | Bounded calls/timeouts/partial results; no model-authored SQL/arbitrary network | TODO |  | | | |
| P07-028 | 07 Retrieval+tools | Typed allowlisted read-only tool with per-call permissions: filings | Phase 07 | Phase 02 | Bounded calls/timeouts/partial results; no model-authored SQL/arbitrary network | TODO |  | | | |
| P07-029 | 07 Retrieval+tools | Typed allowlisted read-only tool with per-call permissions: product help | Phase 07 | Phase 02 | Bounded calls/timeouts/partial results; no model-authored SQL/arbitrary network | TODO |  | | | |
| P07-030 | 07 Retrieval+tools | Typed allowlisted read-only tool with per-call permissions: education | Phase 07 | Phase 02 | Bounded calls/timeouts/partial results; no model-authored SQL/arbitrary network | TODO |  | | | |
| P07-031 | 07 Retrieval+tools | Typed allowlisted read-only tool with per-call permissions: news | Phase 07 | Phase 02 | Bounded calls/timeouts/partial results; no model-authored SQL/arbitrary network | TODO |  | | | |
| P07-032 | 07 Retrieval+tools | Typed allowlisted read-only tool with per-call permissions: macro data | Phase 07 | Phase 02 | Bounded calls/timeouts/partial results; no model-authored SQL/arbitrary network | TODO |  | | | |
| P07-033 | 07 Retrieval+tools | Typed allowlisted read-only tool with per-call permissions: authorized personal research | Phase 07 | Phase 02 | Bounded calls/timeouts/partial results; no model-authored SQL/arbitrary network | TODO |  | | | |
| P08-001 | 08 M7 explanations | Separate question understanding / retrieval / computation / composition / verification | FR-11/13/14 | Phase 07 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P08-002 | 08 M7 explanations | Answers specific to issue+period+expertise level | FR-11/13/14 | Phase 07 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P08-003 | 08 M7 explanations | Profit-decline reconciliation: revenue contribution | FR-11/13/14 | Phase 07 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P08-004 | 08 M7 explanations | Profit-decline: costs | FR-11/13/14 | Phase 07 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P08-005 | 08 M7 explanations | Profit-decline: expenses | FR-11/13/14 | Phase 07 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P08-006 | 08 M7 explanations | Profit-decline: financing | FR-11/13/14 | Phase 07 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P08-007 | 08 M7 explanations | Profit-decline: tax | FR-11/13/14 | Phase 07 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P08-008 | 08 M7 explanations | Distinguish arithmetic contribution vs management attribution vs association vs unsupported causality | FR-11/13/14 | Phase 07 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P08-009 | 08 M7 explanations | Uncertainty explained; false premises rejected politely | FR-11/13/14 | Phase 07 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P08-010 | 08 M7 explanations | Every factual sentence bound to evidence | FR-11/13/14 | Phase 07 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P08-011 | 08 M7 explanations | Verify entity | FR-11/13/14 | Phase 07 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P08-012 | 08 M7 explanations | Verify period | FR-11/13/14 | Phase 07 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P08-013 | 08 M7 explanations | Verify direction/sign | FR-11/13/14 | Phase 07 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P08-014 | 08 M7 explanations | Verify unit/currency/magnitude | FR-11/13/14 | Phase 07 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P08-015 | 08 M7 explanations | Verify denominator/formula | FR-11/13/14 | Phase 07 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P08-016 | 08 M7 explanations | Verify attribution/semantic support | FR-11/13/14 | Phase 07 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P08-017 | 08 M7 explanations | Reject invented links/mismatched claims/unsupported implications | FR-11/13/14 | Phase 07 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P08-018 | 08 M7 explanations | Bounded regeneration then verified partial/limitation; never stream unchecked factual text | FR-11/13/14 | Phase 07 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P08-019 | 08 M7 explanations | Deterministic fallback only genuine failure; frequency+reasons recorded | FR-11/13/14 | Phase 07 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-001 | 09 M8 assistant | Remove selected-company gating: routes | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-002 | 09 M8 assistant | Remove gating: UI | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-003 | 09 M8 assistant | Remove gating: API schemas | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-004 | 09 M8 assistant | Remove gating: state | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-005 | 09 M8 assistant | Remove gating: retrieval | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-006 | 09 M8 assistant | Remove gating: history | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-007 | 09 M8 assistant | Remove gating: mobile | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-008 | 09 M8 assistant | Company context optional+visible; open from nav with enabled composer | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-009 | 09 M8 assistant | Auth respected for private data/history; public help within access model | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-010 | 09 M8 assistant | Resolve names in question before selected context; clarification only material ambiguity | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-011 | 09 M8 assistant | Switch company | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-012 | 09 M8 assistant | Clear company | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-013 | 09 M8 assistant | Compare companies | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-014 | 09 M8 assistant | Follow-up dates | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-015 | 09 M8 assistant | User corrections | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-016 | 09 M8 assistant | Topic changes | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-017 | 09 M8 assistant | Separate conversations; no cross-user/thread claim carryover | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-018 | 09 M8 assistant | Replace fixed intent-template path with query planner+verified tools | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-019 | 09 M8 assistant | Inline clickable evidence + accessible source panels + relevant follow-ups | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-020 | 09 M8 assistant | English | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-021 | 09 M8 assistant | Urdu RTL | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-022 | 09 M8 assistant | Roman Urdu input | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-023 | 09 M8 assistant | Mixed-language | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-024 | 09 M8 assistant | Voice input | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-025 | 09 M8 assistant | Verified read-aloud | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-026 | 09 M8 assistant | Transcripts | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-027 | 09 M8 assistant | Retention/deletion policies | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-028 | 09 M8 assistant | Neutral branding (no AI icon) | FR-12/16/17 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-029 | 09 M8 assistant | Behavioral journey J1 no-company ROE/worked example/book+page/Urdu on web (routing/evidence/accuracy/clarification/failure assertions) | Phase 09 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-030 | 09 M8 assistant | Behavioral journey J1 no-company ROE/worked example/book+page/Urdu on mobile (routing/evidence/accuracy/clarification/failure assertions) | Phase 09 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-031 | 09 M8 assistant | Behavioral journey J2 screener help + how risk calculated (no unavailable feature as live) on web (routing/evidence/accuracy/clarification/failure assertions) | Phase 09 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-032 | 09 M8 assistant | Behavioral journey J2 screener help + how risk calculated (no unavailable feature as live) on mobile (routing/evidence/accuracy/clarification/failure assertions) | Phase 09 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-033 | 09 M8 assistant | Behavioral journey J3 Compare Apple/Microsoft -> last year -> original filing second company on web (routing/evidence/accuracy/clarification/failure assertions) | Phase 09 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-034 | 09 M8 assistant | Behavioral journey J3 Compare Apple/Microsoft -> last year -> original filing second company on mobile (routing/evidence/accuracy/clarification/failure assertions) | Phase 09 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-035 | 09 M8 assistant | Behavioral journey J4 selected company profit/debt/cashflow/valuation/dividends/sources distinct answers on web (routing/evidence/accuracy/clarification/failure assertions) | Phase 09 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-036 | 09 M8 assistant | Behavioral journey J4 selected company profit/debt/cashflow/valuation/dividends/sources distinct answers on mobile (routing/evidence/accuracy/clarification/failure assertions) | Phase 09 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-037 | 09 M8 assistant | Behavioral journey J5 different company/ambiguous ticker/missing PSX filing/revised statement/inconsistent sources/false premise on web (routing/evidence/accuracy/clarification/failure assertions) | Phase 09 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-038 | 09 M8 assistant | Behavioral journey J5 different company/ambiguous ticker/missing PSX filing/revised statement/inconsistent sources/false premise on mobile (routing/evidence/accuracy/clarification/failure assertions) | Phase 09 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-039 | 09 M8 assistant | Behavioral journey J6 Roman Urdu Pakistan inflation cement mechanisms vs company facts + recent evidence dates on web (routing/evidence/accuracy/clarification/failure assertions) | Phase 09 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-040 | 09 M8 assistant | Behavioral journey J6 Roman Urdu Pakistan inflation cement mechanisms vs company facts + recent evidence dates on mobile (routing/evidence/accuracy/clarification/failure assertions) | Phase 09 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-041 | 09 M8 assistant | Behavioral journey J7 student vs analyst same facts/citations, different complexity on web (routing/evidence/accuracy/clarification/failure assertions) | Phase 09 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-042 | 09 M8 assistant | Behavioral journey J7 student vs analyst same facts/citations, different complexity on mobile (routing/evidence/accuracy/clarification/failure assertions) | Phase 09 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-043 | 09 M8 assistant | Behavioral journey J8 permitted help/unrelated/advice/private history/offline/model unavailable/stale index/conflicting evidence/denied source on web (routing/evidence/accuracy/clarification/failure assertions) | Phase 09 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P09-044 | 09 M8 assistant | Behavioral journey J8 permitted help/unrelated/advice/private history/offline/model unavailable/stale index/conflicting evidence/denied source on mobile (routing/evidence/accuracy/clarification/failure assertions) | Phase 09 | Phase 07-08 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P10-001 | 10 Security/privacy | Threat model updated | FR-23/24 | Phase 02-09 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P10-002 | 10 Security/privacy | Server-side object ownership tests | FR-23/24 | Phase 02-09 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P10-003 | 10 Security/privacy | Cross-account isolation tests | FR-23/24 | Phase 02-09 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P10-004 | 10 Security/privacy | Retrieval permission tests | FR-23/24 | Phase 02-09 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P10-005 | 10 Security/privacy | Secure sessions+revocation | FR-23/24 | Phase 02-09 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P10-006 | 10 Security/privacy | Protected history | FR-23/24 | Phase 02-09 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P10-007 | 10 Security/privacy | Protected exports | FR-23/24 | Phase 02-09 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P10-008 | 10 Security/privacy | Safe rendering/XSS | FR-23/24 | Phase 02-09 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P10-009 | 10 Security/privacy | URL validation/SSRF guard | FR-23/24 | Phase 02-09 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P10-010 | 10 Security/privacy | File type+size limits | FR-23/24 | Phase 02-09 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P10-011 | 10 Security/privacy | Rate limits | FR-23/24 | Phase 02-09 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P10-012 | 10 Security/privacy | Data minimization | FR-23/24 | Phase 02-09 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P10-013 | 10 Security/privacy | Secret redaction in logs/errors | FR-23/24 | Phase 02-09 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P10-014 | 10 Security/privacy | Safe errors EN/UR | FR-23/24 | Phase 02-09 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P10-015 | 10 Security/privacy | Untrusted document instructions cannot change permissions/source/tool policy (sentinel tests) | FR-23/24 | Phase 02-09 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P10-016 | 10 Security/privacy | Backup restore measured | FR-23/24 | Phase 02-09 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P10-017 | 10 Security/privacy | Migration rollback measured | FR-23/24 | Phase 02-09 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P10-018 | 10 Security/privacy | Provider outage recovery | FR-23/24 | Phase 02-09 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P10-019 | 10 Security/privacy | Cache invalidation | FR-23/24 | Phase 02-09 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P10-020 | 10 Security/privacy | Model failure recovery | FR-23/24 | Phase 02-09 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P10-021 | 10 Security/privacy | No live third-party security testing (constraint) | FR-23/24 | Phase 02-09 | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-001 | 11 Independent QA | Fresh read-only QA handoff per VERIFYING row (sequential, frozen candidate) or disclose same-agent limitation | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-002 | 11 Independent QA | Independent oracles: transcribed inputs, separately calculated values, no production calc import | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-003 | 11 Independent QA | Citations verified against actual pages/documents | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-004 | 11 Independent QA | Mismatch log: severity/repro/expected/actual/fix commit/retest/regression | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-005 | 11 Independent QA | Format gate | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-006 | 11 Independent QA | Lint gate | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-007 | 11 Independent QA | Type gate | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-008 | 11 Independent QA | Import-boundary gate | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-009 | 11 Independent QA | Unit gate | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-010 | 11 Independent QA | Property gate | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-011 | 11 Independent QA | Integration gate | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-012 | 11 Independent QA | Contract gate | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-013 | 11 Independent QA | Migration gate | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-014 | 11 Independent QA | Regression gate | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-015 | 11 Independent QA | Accessibility gate | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-016 | 11 Independent QA | Security gate | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-017 | 11 Independent QA | Dependency gate | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-018 | 11 Independent QA | Secret gate | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-019 | 11 Independent QA | Production build gate | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-020 | 11 Independent QA | E2E gate | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-021 | 11 Independent QA | make check | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-022 | 11 Independent QA | Clean real backend + disposable PostgreSQL, both markets authorized data; fixture/live/unavailable/restricted separated | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-023 | 11 Independent QA | Interface inventory reconciliation routes/roles/endpoints/data/actions/tests | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-024 | 11 Independent QA | Chromium | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-025 | 11 Independent QA | Firefox | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-026 | 11 Independent QA | WebKit | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-027 | 11 Independent QA | Narrow layout | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-028 | 11 Independent QA | Wide layout | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-029 | 11 Independent QA | Keyboard | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-030 | 11 Independent QA | Screen readers | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-031 | 11 Independent QA | Light theme | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-032 | 11 Independent QA | Dark theme | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-033 | 11 Independent QA | EN | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-034 | 11 Independent QA | UR RTL | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-035 | 11 Independent QA | Web parity | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-036 | 11 Independent QA | Native Android build | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-037 | 11 Independent QA | Native iOS build | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-038 | 11 Independent QA | Emulator evidence separate from physical phone | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-039 | 11 Independent QA | States: loading/empty/stale/partial/restricted/error/retry/offline/success | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-040 | 11 Independent QA | 1000+ distinct scored questions, held-out, balanced markets/language/expertise/intent/multi-turn/retrieval/sources/numeric/ambiguity/abstention/safety | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-041 | 11 Independent QA | Rubric frozen before run; duplicates not inflating; model/config/cutoff/date/latency/recall/citation/relevance/correctness/refusal/fallback/repetition recorded | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-042 | 11 Independent QA | Gate: >=95% relevant+correct with counts/denominators/subgroups | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-043 | 11 Independent QA | Gate: 100% displayed financial values vs independent expected (precision rules) | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-044 | 11 Independent QA | Gate: 100% traceability claims/formulas/book pages/references; inaccessible separated | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-045 | 11 Independent QA | Gate: zero fabricated citations/unauthorized disclosures/internal labels/unnecessary company gates | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-046 | 11 Independent QA | Gate: full web/mobile parity + every interface; skipped/blocked/failed/untested listed | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P11-047 | 11 Independent QA | Gate: zero unresolved release-blocking regressions; blocked != passed | Phase 11 | Phases 02-10 per row | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-001 | 12 Thesis/docs | Locate latest editable thesis via registers/files/history; verify identity/title/authors/supervisor/revision | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-002 | 12 Thesis/docs | Preserve original; versioned revised copy (or chapter patch + missing-input report if ambiguous) | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-003 | 12 Thesis/docs | Abstract | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-004 | 12 Thesis/docs | Objectives/scope | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-005 | 12 Thesis/docs | Literature review | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-006 | 12 Thesis/docs | Requirements | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-007 | 12 Thesis/docs | Use cases | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-008 | 12 Thesis/docs | Architecture | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-009 | 12 Thesis/docs | Data model | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-010 | 12 Thesis/docs | Workflows | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-011 | 12 Thesis/docs | Algorithms/formulas/citations | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-012 | 12 Thesis/docs | Retrieval | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-013 | 12 Thesis/docs | Security | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-014 | 12 Thesis/docs | UI | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-015 | 12 Thesis/docs | Testing/results (measured only) | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-016 | 12 Thesis/docs | Discussion/limitations/future work | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-017 | 12 Thesis/docs | Appendices/bibliography | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-018 | 12 Thesis/docs | Template/heading styles/Roman prelim + Arabic chapter pagination/captions/cross-refs | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-019 | 12 Thesis/docs | Refresh TOC/figure/table lists | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-020 | 12 Thesis/docs | Render DOCX->PDF inspect layout/links/citations/diagrams/tables/pages | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-021 | 12 Thesis/docs | No fabricated user studies/surveys/approvals/production readiness | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-022 | 12 Thesis/docs | README | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-023 | 12 Thesis/docs | STATUS | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-024 | 12 Thesis/docs | SRS living copy + build_srs.py sync (AUD-042) | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-025 | 12 Thesis/docs | Architecture decisions/ADRs | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-026 | 12 Thesis/docs | RTM | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-027 | 12 Thesis/docs | Provider permissions (PSX pending, price TBD, free only) | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-028 | 12 Thesis/docs | Evidence schema doc | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-029 | 12 Thesis/docs | Formula catalogue | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-030 | 12 Thesis/docs | API docs | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-031 | 12 Thesis/docs | Module guides | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-032 | 12 Thesis/docs | Data dictionary | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-033 | 12 Thesis/docs | Threat model | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-034 | 12 Thesis/docs | Evaluation protocol | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-035 | 12 Thesis/docs | Test reports | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-036 | 12 Thesis/docs | Setup/operations/rollback | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-037 | 12 Thesis/docs | User help | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-038 | 12 Thesis/docs | Thesis audit registers | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P12-039 | 12 Thesis/docs | Historical records preserved via superseding links; private thesis/restricted material outside Git | FR-21 | Phases 02-11 evidence | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P13-001 | 13 Publish | Full diff review: unrelated/secrets/confidential/licensing/generated | Phase 13 | Phase 11 gates pass | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P13-002 | 13 Publish | Migrations/docs/tests match release candidate | Phase 13 | Phase 11 gates pass | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P13-003 | 13 Publish | Fetch origin; integrate newer main without history rewrite | Phase 13 | Phase 11 gates pass | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P13-004 | 13 Publish | Resolve conflicts preserving concurrent work | Phase 13 | Phase 11 gates pass | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P13-005 | 13 Publish | Repeat affected tests + full final gate on exact integrated commit | Phase 13 | Phase 11 gates pass | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P13-006 | 13 Publish | Verify from clean checkout | Phase 13 | Phase 11 gates pass | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P13-007 | 13 Publish | Publish to main via permitted workflow (no force, no bypass reviews) | Phase 13 | Phase 11 gates pass | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P13-008 | 13 Publish | Race handling: fetch/integrate/retest | Phase 13 | Phase 11 gates pass | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P13-009 | 13 Publish | Fetch after publish; confirm commit on remote main | Phase 13 | Phase 11 gates pass | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P13-010 | 13 Publish | Monitor required CI to completion; fix failures sequentially with follow-up commits | Phase 13 | Phase 11 gates pass | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P13-011 | 13 Publish | No production deployment | Phase 13 | Phase 11 gates pass | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P13-012 | 13 Publish | Final handoff report + machine-readable evidence manifest (no confidential data) | Phase 13 | Phase 11 gates pass | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P13-013 | 13 Publish | Ledger vs prompt vs repo inventory omission sweep; separate verdicts implementation/QA/academic/publication | Phase 13 | Phase 11 gates pass | Independent oracle + focused test pass; diff inspected | TODO |  | | | |
| P13-014 | 13 Publish | Commercial/broker features (Scope C) in this release | Scope C |  | Explicitly separate | N/A | Out of scope per FYP_CORE_SCOPE | | | |
| P13-015 | 13 Publish | RS-1 research in release gate denominator | Scope B |  | Explicitly separate | N/A | Out of scope per FYP_CORE_SCOPE | | | |
| P13-016 | 13 Publish | PSX scraping/collection without authorization | PSX |  | Prohibited | N/A | Parent constraint: no scraping/collection; authorized data only, permission pending | | | |
| P13-017 | 13 Publish | Paid providers / picking primary price provider | Price TBD |  | Free only, TBD | N/A | Parent constraint | | | |


## Resume run 2026-12-31 (Sohail go-ahead)
- Baseline fbf745e; CI 52082719205 red: secret-scan = gitleaks license/rate-limit (not a secret), frontend 2 peers landmark tests, playwright 1 mobile timeout.
- Landed slices: peers landmark fix; AUD-034 CSV injection; AUD-048 check_evidence; AUD-023 frozen-first prior2 (legacy live fallback remains, documented); standalone assistant POST /assistant/ask + web composer; evaluation v1 1348 questions; methodology mapping 26/26 (3 primary verified, Graham&Dodd + SEC guide pages BLOCKED); thesis chapter patch (docx not edited).
- Remaining BLOCKED: PSX data (undertaking pending, no scraping), price provider TBD, book pages, Firefox/WebKit/devices/screen-reader, mobile assistant gating, 102 blocked-contract surfaces. Full 483-row completion NOT claimed.
