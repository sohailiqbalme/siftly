# FE-05 handoff (local, uncommitted)

Base: `64dc4057c66021cae3080b2068ad03c709a2d333` (origin/main, verified;
continuation repair cycle F28–F34 below; earlier sections are the
prior FE-05 run at 097e7f2, already on main).
No backend, test, CI, thesis or roadmap files changed. No commit/push/deploy.
Independent acceptance and release readiness are NOT claimed.

## Repairs by area (IDs affected)

- Routing (all 195; esp. 35, 36, 43, SYS-12): `parseHash` decodes each
  segment once and never throws — malformed percent sequences and
  invalid UTF-8 recover to the not-found view on initial load and on
  later navigation; trailing slashes normalize. Browser-verified:
  `#/company/%E0%A4%A` renders the 404 recovery, zero page errors.
- Draft loss (07 and every workspace form family; SYS-09/10/15): one
  navigation decision point (`navigationGuard.ts`). App consults the
  registered dirty-draft guard before unmounting for sidebar, footer,
  top bar, palette, bottom menu and programmatic navigation; the
  screen's keep-editing/discard dialog decides, discard proceeds once,
  keep-editing restores focus with draft and URL intact. Browser
  Back/Forward keeps its restore-and-ask behavior without re-blocking
  an approved discard. Mandatory sign-out and session expiry bypass
  the guard immediately. Browser-verified on Contact and support:
  dirty email/message + footer click → dialog, hash unchanged, draft
  retained.
- Layout (01–130 directory/auth; ADM/DEV/FUT workspace cards): global
  button `nowrap` no longer clips `.ws-card`, related or action
  buttons (wrap + overflow-wrap); directory grid tracks cap at
  available width (`minmax(min(100%,240px),1fr)`), cards shrink with
  `min-width:0`; auth split columns shrink (`minmax(0,…)`) with
  compact padding at ≤820px for sign-in/register/verify/forgot/reset.
  Browser-verified: workspace directory horizontal overflow 0 at
  400px and 320px.
- Performance: Recharts already loads on demand as its own chunk
  (698 kB, not in entry). Entry chunk is 669 kB (193 kB gzip) and
  still warns >500 kB — recorded below, limit not raised. A lazy
  ErrorBoundary was tried and reverted: an existing unmodified test
  expects the error page synchronously, and FE-05 forbids test edits.
- Reporting integrity (F33; DEV-17/18/20 evidence path): `verify.py`
  is the public interface (`--id/--browser/--locale/--theme/--viewport/
  --shard N/D`, `--report-only`, `--resume`) with distinct verdicts per
  mode and exit codes 0 success / 1 failed / 2 invalid / 3 unsupported-
  incomplete. Scenario mode (default) never runs `npm test`: without a
  separately supplied authorized runner (`--runner PATH` or
  `$SIFTLY_VERIFICATION_RUNNER`) it returns INCOMPLETE before execution;
  with one, all filters are forwarded and the JSON Lines results are
  validated against the exact expected case keys/cell matrix (forged,
  duplicate, orphan, failed, skipped or missing cells never pass).
  `--mode browser-smoke` dispatches the real supported command
  `npx playwright test --project=chromium` (Firefox/WebKit and
  id/locale/theme/viewport/shard scopes are INCOMPLETE before
  execution; smoke is not full acceptance). `--mode unit` forwards
  `--id`/`--shard` to Vitest and rejects browser/locale/theme/viewport.
  `--mode screenshot` forwards all filters to `capture_screenshots.mjs`.
  Report-only validates existing evidence, executes nothing and confers
  no fresh pass. `build_coverage.py` never infers completion or live
  connectivity from two case names: frontend/integration are UNVERIFIED,
  previous integration is a labelled historical field, and the
  2026-12-25 vitest evidence is HISTORICAL, not current proof.
  `validate_inventory.py` recomputes every status/aggregate and rejects
  copied labels, wrong/non-distinct keys, arbitrary routes/actions,
  missing recovery, duplicate/orphan/failed/skipped cases and forged
  counts. The committed `FE04_COVERAGE.json/.md` predate this schema
  (they claim COMPLETE/VERIFIED with copied integration labels) and now
  fail validation as stale historical records; regenerate them with
  `python3 docs/fe04/build_coverage.py` before trusting any status.
  `capture_screenshots.mjs` honours browser/locale/theme/viewport/id/
  shard/resume, waits for the app shell, checks the landed hash,
  records task/role/route/digest metadata, reports prose/placeholder
  routes and missing engines as unsupported, and exits nonzero on any
  failure; a screenshot is not a pass.
- FE-04 functional areas (screener groups/operators, dates, health
  recovery, clipboard fallback, export, admin self-disable,
  onboarding resume, pressed states, Urdu calendar) were re-verified
  by the existing unmodified suite; no regressions found there.

## Checks (unmodified settings)

- Typecheck: exit 0. ESLint on changed files: exit 0.
- Full frontend suite first run: 814/815 — the one failure was the
  lazy-ErrorBoundary change above, reverted; targeted rerun of
  SystemPages + App + workspace: 62/62 passed.
- Production build: exit 0, no-sample scan inside build passed,
  demo-marker grep in dist: clean, source maps: 0.
- F33 utility checks: invalid id/browser/locale/theme/viewport/shard/
  flag exit 2; scenario without a runner, Firefox smoke and unit with a
  browser filter exit 3 INCOMPLETE before execution; `--id 37
  --report-only` on the stale committed coverage exits 1 (invalid/
  stale, no fresh pass), and on regenerated coverage exits 3
  (HISTORICAL evidence, incomplete, no fresh pass). `--mode unit
  --id 37`: exit 0 (2 tests). Screenshot capture for IDs 01/37:
  exit 0; Firefox engine and prose-route ID 64: exit 3.
  `--mode browser-smoke --browser chromium`: exit 1 — 10/11 smoke
  tests passed, login-flow heading assertion failed at this base;
  recorded, not hidden, and not an F33 utility defect.

## Build and preview for blind acceptance

- Build directory: `frontend/dist` (31 files; byte-level manifest
  with SHA-256 in `docs/fe05/build-manifest.json`, including lockfile
  digest and source fingerprint).
- Serve the build only, without source exposure:
  `cd frontend && npx vite preview --port 4173 --host 127.0.0.1`
  then hand the acceptance agent `http://127.0.0.1:4173/` as the
  opaque preview URL. Do not give it this worktree or these docs.
- Backend-dependent operations need the existing backend running
  separately; without it they show honest unavailable states.

## Unresolved dependencies

- 102 BLOCKED_CONTRACT + 3 BLOCKED_DATA surfaces unchanged (backend
  contracts; PSX/valuation/price data decisions) — out of FE-05 scope.
- Entry chunk 669 kB: splitting i18n/shell needs its own measured
  change; warning limit deliberately not raised.
- Firefox/WebKit, real devices, screen reader, native Urdu review:
  not run here; blind acceptance matrix owns those verdicts.

## Repair cycle F28–F34 (base 64dc405, local uncommitted)

- F28 auth material: GOTO console hash log removed; no other console/
  analytics sinks in non-test src; verify/reset token stripped from
  URL via replaceState after extraction (reload then needs the email
  link again — documented trade-off). Bundle has no GOTO/demo marker
  (only the `goTo` identifier).
- F29 voluntary redirects: gated navigation stages destination,
  ticker/slug, pending sign-in intent and gate banner until the
  draft guard approves; cancel leaves no pending redirect; discard
  navigates once; sign-out/session-expiry still force immediately.
  Verified headless: dirty Contact → footer Assistant / palette /
  mobile Saved all prompt on the Contact URL.
- F30 alignment: one approved transition updates URL+view+ticker+
  slug; `#/workspace` clears selected tool and shows directory
  (60 cards, search); history index-stamped, dirty Back/Forward
  restores its own entry, no duplicate/trap; malformed links 404.
- F31 auth reflow: compact split `minmax(0,1fr)`, shrinkable
  children/inputs, wrapping buttons/labels, ≤420px padding.
  Before scrollWidth 371 at 320/360px (5 flows, en); after
  0 overflow across 5 flows × {320,360,375,430,768} × {en,ur};
  desktop 1440 two-column preserved.
- F32 reliability: full suite run 1 = 813/815 (2 failures, preserved
  as flaky evidence), runs 2 and 3 = 815/815 consecutive clean
  (64 files, normal parallel). Affected App/Landing/Search/Docs
  suites 47/47 in 10/10 consecutive runs. No test edits.
- F33 reporting: verify.py public interface with distinct
  scenario/browser-smoke/unit/screenshot verdicts, exit 0/1/2/3,
  scenario without authorized runner = INCOMPLETE (3), runner via
  `--runner`/`$SIFTLY_VERIFICATION_RUNNER` with filters forwarded
  and results recomputed (forged/duplicate/orphan/skipped rejected).
  Coverage regenerated: 195 total, evidence HISTORICAL, frontend/
  integration UNVERIFIED — completion no longer inferred from case
  names. Validator negatives 7/7 + 23 mutations rejected.
  Browser-smoke chromium dispatch real: 10/11 (login heading) at
  base — recorded, not counted as acceptance.
- F34 build: two isolated builds byte-identical (31 files), dist
  matches them; manifest regenerated with source fingerprint,
  lockfile digest, per-artifact SHA-256. Typecheck/lint/Prettier
  clean. Earlier 3/31 match was revision drift (097e7f2 build vs
  64dc405 base), not nondeterminism.
- Changed: 14 files (6 frontend src, 6 docs/fe04 reporting/coverage,
  2 docs/fe05). Backend, tests, RM-08, history untouched.
  No commit/push/deploy.
