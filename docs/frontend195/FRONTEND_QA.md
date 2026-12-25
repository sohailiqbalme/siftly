# Frontend QA evidence
- Demo suite: `npx vitest run src/features/demo195/DemoApp.test.tsx` — 197 passed (195 surfaces render + primary action + manifest + connected-no-substitute).
- Full frontend: `npx vitest run` — 61 files, 579 passed.
- Typecheck `npx tsc -b --noEmit` exit 0. ESLint demo195+main clean. check-no-sample OK.
- Prod build `npm run build` passed; DEMO DATA absent from dist (grep exit 1).
- Screenshots: 390 PNGs (195 desktop 1440x900 + 195 phone 390x844) in screenshots/, Chromium via Playwright, role set per gated group. Spot-checked desktop-43, phone-90 visually.
- Limits: panels are kind-templated (form/table/chart/crud/chat/quiz/viewer/state/compare/settings/admin/dev/commercial/content/scenario) with per-ID title/outcome/data/action — not 195 bespoke designs. Urdu covers chrome/status, surface titles/outcomes remain English. No Firefox/WebKit, no real device, no axe run on demo shell, mobile app unchanged (responsive web only).
