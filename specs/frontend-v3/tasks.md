# Tasks: Siftly web frontend v3

Phase 0 — spec, plan, decisions (this folder). [x]
- [x] T000 Write specs/frontend-v3/{spec,plan,tasks}.md (V3-01–V3-34)
- [x] T001 Record decisions D65–D70 in DECISIONS-FOR-END-OF-PROJECT.md
  and docs/06-management/pending-decisions.md (§16)
- [x] T002 Run baseline `make check` at 591fa4d; commit Phase 0 locally

Phase 1 — foundation
- [ ] T010 Install deps: recharts, @tanstack/react-table, lucide-react,
  @playwright/test, @vitest/coverage-v8; update package-lock.json (V3-29–V3-32)
- [ ] T011 Design tokens `src/theme/tokens.ts` + theme unit test
  (contrast ≥4.5:1) (V3-01, V3-14)
- [ ] T012 Rewrite `src/index.css` from tokens (dark violet-ink, pills,
  10px radius, 2px amber focus, 360px breakpoint, reduced-motion) (V3-01, V3-14)
- [ ] T013 Bricolage Grotesque font link in `index.html` (V3-01)
- [ ] T014 `src/api/types.ts` — v3 response shapes (V3-02, V3-26)
- [ ] T015 `src/api/client.ts` — the one client: brief endpoints, one
  retry, error mapping (401/429/5xx), sample-vs-real switch (V3-02, V3-25, V3-26)
- [ ] T016 `src/data/sample.json` — brief §5 data only (V3-03)
- [ ] T017 `src/api/sampleLoader.ts` — dynamic import behind
  `__SIFTLY_DEMO_SAMPLE__` (V3-03)
- [ ] T018 `vite.config.ts` define + `vite-env.d.ts` declare for the flag (V3-04)
- [ ] T019 `scripts/check-no-sample.mjs` + wire into `npm run build` (V3-04)
- [ ] T020 Verify kill-switch empirically: prod build has no SAMPLE in
  dist; demo build renders sample screens (V3-04)
- [ ] T021 `src/components/numberLineMath.ts` + unit tests (median, range,
  trail, position, empty/single inputs) (V3-05, V3-29)
- [ ] T022 `src/components/NumberLine.tsx` (dots, trail, median line,
  range band, tooltip, evidence chip slot) + test (V3-05, V3-06)
- [ ] T023 `src/components/EvidenceChip.tsx` (source + filing date, click
  opens evidence) + test (V3-06)
- [ ] T024 `src/components/SampleBadge.tsx` + test (V3-03)
- [ ] T025 `src/components/formatNumber.ts` + unit tests (V3-29)
- [ ] T026 `src/components/ScreenStates.tsx` (skeleton, empty, error +
  Retry, offline banner, rate-limited) + tests (V3-07)
- [ ] T027 i18n keys for foundation + screens (en + ur, additive only;
  no existing key removed/renamed) (V3-13)
- [ ] T028 i18n key test: every key used exists in EN + UR (V3-13, V3-29)
- [ ] T029 App shell rework: v3 nav pills, bottom bar at 360px, footer,
  offline banner, view routing for 10 screens (V3-08, V3-07)
- [ ] T030 Phase 1 `make check`; commit locally

Phase 2 — screens (brief order; [P] = parallelisable once Phase 1 lands)
- [ ] T040 Screen 1 Peers: sector pills, question bar, number-line stack,
  watchlist toggle (session-only), states (V3-15) [P]
- [ ] T041 Screen 2 Company report: ticker header, key figures, scores
  row, number lines, fair-value band, 1Y chart (Recharts, lazy), analyst
  counts, ownership (donut + bars + holders table via TanStack Table),
  verified summary, insiders, Save + Export PDF (print path) (V3-16) [P]
- [ ] T042 Screen 3 Market conditions: sector bars, risk meter dials,
  FRED strip, watchlist vs S&P 500 + trailing returns (V3-17) [P]
- [ ] T043 Screen 4 Sources: source cards + "What Siftly never does" (V3-18) [P]
- [ ] T044 Screen 5 Search: debounced search, sector pills, verified-only
  toggle, result rows with figures + chips, empty state (V3-19) [P]
- [ ] T045 Screen 6 Assistant: chat layout, history, starter chips, voice
  (transcript-correct-then-send), verifier badge, advice guardrail (V3-20) [P]
- [ ] T046 Screen 7 Saved analyses: list, frozen snapshot banner, Open
  live / Export PDF / Delete, empty state (V3-21) [P]
- [ ] T047 Screen 8 Documentation: left nav, five pipeline steps, 26
  formulas + 8 risk rules from i18n (must match backend), limits,
  references (V3-22) [P]
- [ ] T048 Screen 9 Accounts: rewire AuthWorkspace to client.ts; login /
  register / forgot / profile / delete / admin list; storage-rule small
  print; lockout time from backend (V3-23) [P]
- [ ] T049 Screen 10 Cover page: v3 headline, four steps, sample number
  line, Create account / Sign in, docs link (V3-24) [P]
- [ ] T050 Delete dead code: old apiClient.ts, authClient.ts, replaced
  Step 11 screens (only when nothing imports them) (V3-02)
- [ ] T051 Phase 2 `make check`; commit locally

Phase 3 — tests, Docker, CI
- [ ] T060 Vitest coverage ≥80% lines (`npm run test:coverage`) (V3-29)
- [ ] T061 Playwright config + smoke tests (login, peers, company report
  + chips, assistant + badge, API failure, no sample in prod build) (V3-30)
- [ ] T062 `infra/Dockerfile.frontend-prod` + `infra/nginx-frontend.conf`
  (multi-stage, security headers) (V3-31)
- [ ] T063 Extend `.github/workflows/ci.yml`: Playwright job + prod
  build check (merge-blocking behaviour unchanged) (V3-32)
- [ ] T064 Update `docs/07-delivery/deployment.md` (prod frontend build +
  deploy notes) (V3-31)
- [ ] T065 `npm audit --audit-level=high` clean or recorded (V3-34)
- [ ] T066 Final `make check` + Playwright run; STATUS.md + CHANGELOG.md;
  commit locally (V3-29–V3-34)
