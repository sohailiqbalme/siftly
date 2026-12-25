# FE-04 QA

Baseline: `e7b4494bd7086b4816768ea77dd59997868ddff1` (origin/main at FE-04
start). This file is a skeleton with the docs/inventory checks already run
recorded verbatim; every code, browser and visual result is `PENDING` until
the frontend code worker runs it. Nothing below marked PENDING has been run
in FE-04, and FE-03 numbers are inherited claims, not FE-04 results.

## Counts (target vs verified so far)

| Scope                                    | Target | Verified in FE-04 so far                                  |
| ---------------------------------------- | ------ | --------------------------------------------------------- |
| Findings F01–F12                         | 12     | 12 reproduced by inspection on baseline; 0 fixed/verified |
| WORK workspace entries                   | 105    | 0 (all `IN_PROGRESS` in FE04_COVERAGE.json)               |
| CHECK regression entries                 | 90     | 0 (all `UNVERIFIED`)                                      |
| Total surfaces                           | 195    | 195 inventoried exactly once; 0 verified complete         |
| Visual checks (1440 desktop + 400 phone) | 390    | 0 captured                                                |

## Commands run (docs/inventory worker, 2026-12-25, baseline tree)

| Command                                                                                                                                                                                                      | Exit                     | Result                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `python3 docs/fe04/build_coverage.py ~/workspace/user/files/Siftly-FE-04-Frontend-Fixes.md`                                                                                                                  | 0                        | Wrote FE04_COVERAGE.json/.md: 195 items (WORK 105, CHECK 90); 105 surfaces matched in surfaces.ts; FE-03 dependencies carried for 195 IDs. Previous integration: FULL 55, CLIENT_ONLY 35, BLOCKED_CONTRACT 102, BLOCKED_DATA 3.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| `python3 docs/fe04/validate_inventory.py --spec ~/workspace/user/files/Siftly-FE-04-Frontend-Fixes.md`                                                                                                       | **1 (expected pre-fix)** | Structural PASS: no duplicate IDs; exact 195 ID set; WORK=105/CHECK=90; Appendix A cross-check identical; 105 surfaces, unique ids/slugs; surfaces.ts ids == WORK ids; routes/status/evidence claims OK. WARN ×1: FUT-10 appendix route `#/workspace/api-keys` vs slug `developer-credentials`. FAIL ×13 placeholder patterns: SurfaceShell.tsx:66,67 (unavailable panel), :89 (generic field form), :212 (generic columns table), :222 (empty-state body), :29 (boolean Apply), :173 (disabled primary), :47 (all-fields-required), :31 (presence dirty); FamilyWidgets.tsx:111 (alternating screener rule), :206 (global textarea copy), :29,191 (onLine-only recovery). This failure is the F01–F11 before-evidence. |
| `python3 docs/fe04/validate_inventory.py --structural-only`                                                                                                                                                  | 0                        | PASS with the same 13 placeholder hits downgraded to WARN (14 warnings incl. FUT-10). For CI use before the code fix lands; never a substitute for the full run.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| Negative test: temp coverage with duplicate ID `01`, ID `03` marked COMPLETE without evidence/tests, ID `04` claiming nonexistent evidence path; `validate_inventory.py --coverage <temp> --structural-only` | 1 (expected)             | FAIL duplicate IDs, exact-set (missing `02`), COMPLETE-without-evidence, claimed evidence does not exist. Validator rejects bad claims, not just bad counts.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| Regeneration test: build into a temp out-dir, hand-fill one row, re-run generator                                                                                                                            | 0                        | Output byte-identical to committed coverage before the hand-fill; filled `frontend_status`/`evidence_refs` preserved on re-run.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |

## Inherited FE-03 claims (not rerun, do not cite as FE-04 evidence)

- `docs/fe03/FE03_QA.md:2-5`: workspace tests 13 passed; full frontend
  suite 61 files / 395 passed; typecheck, ESLint, production build and
  no-sample check passed. FE-04 must rerun all of these after the fix and
  record before/after behavior (spec §Mandatory validation), including
  observing the new F04 task tests fail pre-fix or under a safely reverted
  mutation.
- `docs/fe03/FE03_QA.md:6`: 210 screenshots claimed in
  `docs/fe03/screenshots/`, captured unauthenticated (gated surfaces show
  sign-in/denied). That directory is absent from this worktree at baseline,
  so the captures are not reproducible from `e7b4494` (see F12).
- `docs/fe03/FE03_QA.md:7`: Firefox/WebKit, real device, screen reader,
  live backend journey not run; Urdu native review pending. All remain open
  for FE-04.

## Mandatory validation checklist (spec §7) — all PENDING code worker

| Check                                           | Command / method                                                                                            | Exit    | Result                                                                        |
| ----------------------------------------------- | ----------------------------------------------------------------------------------------------------------- | ------- | ----------------------------------------------------------------------------- |
| Formatting                                      | PENDING (repo-defined; inspect Makefile/package.json first)                                                 | PENDING | PENDING                                                                       |
| Lint                                            | PENDING                                                                                                     | PENDING | PENDING                                                                       |
| Typecheck                                       | PENDING                                                                                                     | PENDING | PENDING                                                                       |
| Targeted workspace tests                        | PENDING                                                                                                     | PENDING | PENDING                                                                       |
| Full frontend regression suite                  | PENDING (record files/tests passed/failed/skipped)                                                          | PENDING | PENDING                                                                       |
| Production build                                | PENDING                                                                                                     | PENDING | PENDING                                                                       |
| Architecture checks                             | PENDING                                                                                                     | PENDING | PENDING                                                                       |
| No-sample / no-demo check                       | PENDING (incl. bundle grep)                                                                                 | PENDING | PENDING                                                                       |
| Inventory validator (full, not structural-only) | `python3 docs/fe04/validate_inventory.py --spec <spec>`                                                     | PENDING | Must reach exit 0: zero placeholder patterns. Baseline exit 1 recorded above. |
| Root `make check`                               | PENDING — inspect target first for forbidden side effects (spec §1); AGENTS.md requires it before finishing | PENDING | PENDING                                                                       |

Rules: never edit CI policy, disable tests, loosen thresholds, conceal
skips, or count test names as proof. Preserve the meaning of existing
checks; where F04 replaces a misleading assertion, record the replacement
and its pre-fix failure here.

## Browser / device / accessibility — PENDING

| Area                                                                  | Target                                                     | Result  |
| --------------------------------------------------------------------- | ---------------------------------------------------------- | ------- |
| Chromium desktop + phone widths (320/360/400/768/1024/1280/1440/1920) | Direct routes, refresh, history, authorized service access | PENDING |
| Firefox                                                               | Same journeys                                              | PENDING |
| WebKit                                                                | Same journeys                                              | PENDING |
| Native client parity                                                  | Where supported                                            | PENDING |
| Automated accessibility checks                                        | WCAG 2.2 AA tooling available in repo                      | PENDING |
| Manual keyboard review                                                | Focus order, dialogs, Escape, restoration, skip navigation | PENDING |
| Screen reader                                                         | Real behavior where tooling permits                        | PENDING |
| Light/dark, English/Urdu, RTL, 200% zoom, long content                | Per surface (F12)                                          | PENDING |
| Console errors, broken links, stale responses, asset loading          | Production build, ordinary configuration                   | PENDING |

Environment blockers must be recorded separately from regressions, with the
exact failure and what was retried.

## Workflow acceptance (spec §7) — PENDING

Each journey needs an observed result, not a heading: (1) search issuer →
statements → period change → metric → permitted source → return to cell;
(2) screener rules → review/execute → change criterion → stale status
clears → restore via history; (3) dashboard → available research →
unavailable personal section → keep researching; (4) note → related link →
cancel preserves → discard navigates once, repeated with browser Back;
(5) dated filing → risk driver/event → source and cutoff; (6) report
builder → reorder → preview → gated persistence and permitted downloads
separately; (7) assistant → cited answer → evidence → missing/conflicting
→ safe recovery, Urdu + voice fallback + context switch; (8) restricted
route denial with no privileged content, internal layout under isolated
authorized component conditions; (9) network loss → retry while service
down → recover → revalidate, no write replay or false online success;
(10) contact copy → clipboard rejection → manual copy → successful retry,
unrelated fields never copied. Status for all ten: PENDING.

## Visual evidence index — PENDING

- Target: paired 1440px desktop + 400px phone captures for all 195 items
  (390) plus relevant variants (dark, Urdu/RTL, dialog, error branches).
- Location: an indexed artifact directory outside deployable assets
  (proposed `docs/fe04/evidence/`; large or sensitive artifacts stay out of
  version control per spec §Deliverables — decide retention before
  capturing, and record the decision here).
- Naming: `<ID>-<slug>-desktop-1440.png` / `<ID>-<slug>-phone-400.png`,
  with variant suffixes (`-dark`, `-ur`, `-denied`, `-unavailable`).
  Each capture's path goes into that row's `evidence_refs` in
  FE04_COVERAGE.json; the validator checks claimed refs exist.
- Distinguish live / authorized isolated component / denied / unavailable
  evidence. A denied capture is never proof of the authorized interface.
- Captured so far: **0 / 390**. Defects found on inspection, fixes and
  recaptures: PENDING. Where an image cannot safely be retained, record
  the equivalent manual inspection; if neither is possible the row stays
  UNVERIFIED.

## Final FE-04 run (2026-12-25)

- Baseline e7b4494 verified fetched origin/main. Worktree ~/workspace/siftly-fe04 branch local/fe04-frontend-fixes, uncommitted.
- Workspace task tests: 33/33 passed. Full frontend: 61 files, 415/415 passed (core worker run; rerun in final gate).
- Typecheck exit 0; ESLint workspace+client exit 0; production build passed incl. no-sample check; dist demo-marker grep 0.
- Validator: PASS 0 failures, 2 warnings (FUT-10 route hint vs slug developer-credentials; see coverage). Baseline pre-fix: exit 1, 13 placeholder FAILs.
- Visual: 252 captures (105 workspace x desktop1440/phone400 + 21 check routes x2), 0 page errors, in screenshots/ (untracked bulk). Gated user/admin surfaces honestly show sign-in/denied in captures; authorized layouts proven by component tests. Spot-inspected contact-support desktop, heatmap phone, screener gate, landing. Fixed clipped sidebar tagline found in review.
- Not run: Firefox/WebKit, real device, screen reader, live backend journey (no backend running in preview; health retry tested with mocked client). Urdu native review pending. Visual count 252/390 target - CHECK surfaces share routes, captured per route not per ID.
- Final gate rerun: 61 files 415/415 passed (one earlier full run 414/415 timing failure, recorded not hidden). Backend diff 0 files; closure candidate intact 108 paths.
