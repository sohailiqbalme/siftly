# Tasks: Siftly web frontend v3

Phase 0 — spec, plan, decisions (this folder). [x]
- [x] T000 Write specs/frontend-v3/{spec,plan,tasks}.md (V3-01–V3-34)
- [x] T001 Record decisions D65–D70 in DECISIONS-FOR-END-OF-PROJECT.md
  and docs/06-management/pending-decisions.md (§16)
- [x] T002 Run baseline `make check` at 591fa4d; commit Phase 0 locally

Phase 1 — foundation
- [x] T010 Install deps: recharts, @tanstack/react-table, lucide-react,
  @playwright/test, @vitest/coverage-v8; update package-lock.json (V3-29–V3-32)
- [x] T011 Design tokens `src/theme/tokens.ts` + theme unit test
  (contrast ≥4.5:1) (V3-01, V3-14)
- [x] T012 Rewrite `src/index.css` from tokens (dark violet-ink, pills,
  10px radius, 2px amber focus, 360px breakpoint, reduced-motion) (V3-01, V3-14)
- [x] T013 Bricolage Grotesque font link in `index.html` (V3-01)
- [x] T014 `src/api/types.ts` — v3 response shapes (V3-02, V3-26)
- [x] T015 `src/api/client.ts` — the one client: real backend endpoints
  only, one retry, error mapping (401/429/5xx), not-available for
  missing sources (V3-02, V3-25, V3-26)
- [x] T016 `scripts/check-no-sample.mjs` — no-sample-data build check
  (greps `src/` for "sample", sample file/flag refs, brief §5 numbers)
  + wire into `npm run build` before `vite build` (V3-04)
- [x] T017 Verify the check empirically: passes on the clean tree, fails
  on a planted brief §5 number in a scratch file under `src/` (removed
  afterwards) (V3-04)
- [x] T021 `src/components/numberLineMath.ts` + unit tests (median, range,
  trail, position, empty/single inputs) (V3-05, V3-29)
- [x] T022 `src/components/NumberLine.tsx` (dots, trail, median line,
  range band, tooltip, evidence chip slot) + test (V3-05, V3-06)
- [x] T023 `src/components/EvidenceChip.tsx` (source + filing date, click
  opens evidence) + test (V3-06)
- [x] T025 `src/components/formatNumber.ts` + unit tests (V3-29)
- [x] T026 `src/components/ScreenStates.tsx` (skeleton, empty, error +
  Retry, offline banner, rate-limited) + tests (V3-07)
- [x] T027 i18n keys for foundation + screens (en + ur, additive only;
  no existing key removed/renamed) (V3-13)
- [x] T028 i18n key test: every key used exists in EN + UR (V3-13, V3-29)
- [x] T030 Phase 1 `make check`; commit locally — gate exit 0
  (2026-12-10); backend 750 passed, frontend 124 passed, mobile 48
  passed; `uv.lock` restored, never committed

Phase 2 — screens (brief order; [P] = parallelisable once Phase 1 lands)
- [x] T029 App shell rework: v3 nav pills, bottom bar at 360px, footer,
  offline banner, view routing for 10 screens (V3-08, V3-07)
- [x] T040 Screen 1 Peers: sector pills, question bar, number-line stack,
  watchlist toggle (session-only), states (V3-15) [P]
- [x] T041 Screen 2 Company report: ticker header, key figures (price
  figures Not available — no price data), scores row (Not available
  until the backend defines them), number lines, fair-value band
  (Not available), 1Y chart (Recharts, lazy — from real chart series;
  sector/index lines Not available without price data), analyst counts
  (Not available), ownership (Not available), verified summary,
  insiders (Not available), Save + Export PDF (print path; save is
  Not available until the backend exists) (V3-16) [P]
- [x] T042 Screen 3 Market conditions: all sections render "Not
  available" naming the missing source until the backend exists
  (sector moves, risk meter, FRED, watchlist vs index) (V3-17) [P]
- [x] T043 Screen 4 Sources: source cards + "What Siftly never does" (V3-18) [P]
- [x] T044 Screen 5 Search: debounced search, sector pills, verified-only
  toggle, result rows with figures + chips, empty state (V3-19) [P]
- [x] T045 Screen 6 Assistant: chat layout, history, starter chips, voice
  (transcript-correct-then-send), verifier badge, advice guardrail (V3-20) [P]
- [x] T046 Screen 7 Saved analyses: list, frozen snapshot banner, Open
  live / Export PDF / Delete, empty state — all "Not available" until
  the backend list endpoint exists (V3-21) [P]
- [x] T047 Screen 8 Documentation: left nav, five pipeline steps, 26
  formulas + 8 risk rules from i18n (must match backend), limits,
  references (V3-22) [P]
- [x] T048 Screen 9 Accounts: rewire AuthWorkspace to client.ts; login /
  register / forgot / profile / delete / admin list; storage-rule small
  print; lockout time from backend (V3-23) [P]
- [x] T049 Screen 10 Cover page: v3 headline, four steps, one real
  number line from the live backend if available, otherwise the
  "Not available" state, Create account / Sign in, docs link (V3-24) [P]
- [x] T050 Delete dead code: old apiClient.ts, authClient.ts, replaced
  Step 11 screens (only when nothing imports them) (V3-02)
- [x] T051 Phase 2 `make check`; commit locally

Phase 3 — tests, Docker, CI
- [x] T060 Vitest coverage ≥80% lines (`npm run test:coverage`) (V3-29)
- [x] T061 Playwright config + smoke tests (login, peers, company report
  + chips, assistant + badge, API failure shows "Not available", no
  invented data present anywhere in the app) (V3-30)
- [x] T062 `infra/Dockerfile.frontend-prod` + `infra/nginx-frontend.conf`
  (multi-stage, security headers) (V3-31)
- [x] T063 Extend `.github/workflows/ci.yml`: Playwright job + prod
  build check (merge-blocking behaviour unchanged) (V3-32)
- [x] T064 Update `docs/07-delivery/deployment.md` (prod frontend build +
  deploy notes) (V3-31)
- [x] T065 `npm audit --audit-level=high` clean or recorded (V3-34) — recorded: the audit endpoint is blocked on this VM (registry policy 403 policy_denied); CI runs the audit on GitHub runners
- [x] T066 Final `make check` + Playwright run; STATUS.md + CHANGELOG.md;
  commit locally (V3-29–V3-34)
