# FE-02 QA evidence (fresh runs, 2026-12-25)

- Typecheck: tsc -b --noEmit exit 0. ESLint: clean.
- Full frontend suite: 60 files, 382 passed (before copy patches).
- Targeted after patches: shell + api client + system pages + i18n keys,
  4 files, 76 passed (includes new demo-bookmark regression).
- Production build: passed, check-no-sample OK; dist grep demo195/DEMO DATA
  zero matches. Chunk-size warning recorded (index 597kB, recharts 698kB).
- Live backend disposable run: 18 calls, auth end-to-end, honest 503/403/
  404 states; see ../fe02-evidence-backend.md.
- Screenshots: screenshots/ 16 PNGs (8 production routes x desktop 1440 +
  phone 400), landing + not-found visually inspected; landing shows honest
  unavailable state with backend absent, no staged figures.
- Accessibility: static audit + axe tests in suite; contrast computed
  >=4.5:1 text pairs; screen-reader/zoom/real-device not verified.
- Not run: Firefox/WebKit, mobile native, Playwright e2e suite this pass.
