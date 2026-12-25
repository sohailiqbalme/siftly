# FE-05 handoff (local, uncommitted)

Base: `097e7f2fb9248975339c96bc476d6318daa764ec` (origin/main at start).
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
- Reporting integrity (DEV-17/18/20 evidence path): `verify.py`
  rejects unknown IDs, invalid locale/browser/shard and empty
  selections with nonzero INCOMPLETE; report-only confers no fresh
  pass; a full run executes the real frontend suite and unsupported
  browsers return incomplete instead of printing a command.
  `validate_inventory.py` fails on malformed evidence in every mode
  (report-only no longer converts failure to pass) and orphan-case
  messages no longer crash. `build_coverage.py` rejects malformed,
  orphan and duplicate evidence cases. `capture_screenshots.mjs`
  uses `PREVIEW_URL`, waits for the app shell instead of fixed
  sleeps, propagates navigation failures, checks the landed hash,
  and exits nonzero on any failure; a screenshot is not a pass.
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
- `verify.py --id NOPE/--locale xx/--shard 9/4 --report-only`:
  exit 2 each (previously exit 0 with 0 IDs). `--id 37
--report-only`: exit 0, no fresh pass conferred.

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
