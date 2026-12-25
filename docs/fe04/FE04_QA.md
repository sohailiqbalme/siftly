# FE-04 QA — verification closure run 2026-12-25

Baseline origin/main `51a66471ec73dfa8c04b188081bf8bf4a73c572a`, worktree `siftly-fe04-verify` (local, uncommitted). Node 24.22.1.

## Results
- Baseline: typecheck/lint pass, workspace 33/33, full frontend 415/415 (61 files).
- Final: typecheck/lint pass, production build pass (chunk warning only), demo-marker grep in dist: 0, full frontend 815/815 (64 files) — includes 390 per-ID cases (195 primary + 195 recovery) + 10 regressions. One earlier 814/815 run (i18nKeys stack overflow on quoted missing key in new test) fixed and rerun; recorded, not hidden.
- Evidence manifest: `evidence-manifest.json` (390 distinct keys, isolated vitest; CHECK API mocked at module boundary = intercepted, not live proof).
- Generator deterministic: `build_coverage.py` run twice identical; repo-relative `inventory.json`; fresh build without manifest = UNVERIFIED. Validator PASS; negative tests 7/7 (`test_validator.py`).
- Browser matrix Chromium production preview: executed 780/4680 expected (195 x EN-light + UR-dark x desktop1440/phone400), passed 780, failed 0, page errors 0, horizontal overflow 0. 390 screenshots desktop+phone EN light, hashes in external evidence `fe04-evidence-2026-12-25/matrix.json` (bulk outside Git). Unique hashes 109: CHECK IDs share host routes and gated WORK surfaces show sign-in/denied unauthenticated — those captures prove gating/host, not authorized task; authorized layouts proven by component tests. Spot-inspected visually (landing phone, screener sign-in gate): clean, no clipping.
- Accessibility: existing axe tests in suite pass; full per-ID axe both locales/themes NOT run.
- NOT run (blockers, denominator unchanged): Firefox/WebKit (not installed), real Android/iPhone, screen reader, native Urdu review, live backend journey (no authorized isolated backend/accounts), 3900 remaining matrix scenarios. Manual queue: FE04_MANUAL_QUEUE.md.
- Verify entry: `python3 docs/fe04/verify.py --report-only [--id ID] [--browser B] [--locale L] [--shard n/d]`
