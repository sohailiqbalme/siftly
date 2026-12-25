# Siftly FE-06 Conflicts, Exclusions & Verification Report

## 1. Environment & Reference Exclusions (Unverified Explicitly Flagged)
1. **Missing PNG/HTML Reference Attachments**: Neither `Siftly-FE06-Landing.png` nor `Siftly-Hero-Concepts.html` is present on disk (`~/Downloads`, `~/Desktop`, workspace, or conversation uploads). Pixel/visual fidelity checks relied on `/Users/canopus/Downloads/Siftly-FE06-Preview.html`, the markdown specifications (`Siftly-FE06-Design-Prompt.md`, `Siftly-FE06-Concept-A.md`), local assets, and Chromium screenshot inspection. Pixel-for-pixel matching against `Siftly-FE06-Landing.png` and `Siftly-Hero-Concepts.html` is **UNVERIFIED**.
2. **Playwright Browser Engines**: `chromium` (`159.0.8154.6`) is installed and verified end-to-end. `firefox` and `webkit` Playwright browser binaries are absent from `~/Library/Caches/ms-playwright/` and are **UNVERIFIED** on this machine.
3. **Out-of-Scope Directories Preserved Untouched**: Backend (`backend/**`), API contracts/generated types (`packages/api-types/**`), mobile (`mobile/**`), CI/infra (`infra/**`, `.github/**`), tests (`*.test.ts`, `*.test.tsx`, `frontend/e2e/**`), and RM-08 were not modified. Mobile retains its independent theme tokens in `mobile/src/theme/tokens.ts`.

## 2. Protected-Test Conflicts (FE-05 Locked Assertions vs FE-06 Spec)
Because existing test files were strictly read-only during FE-06 execution (and no `NODE_ENV === "test"` branches were introduced), unit tests locking old FE-05 monochrome rules, permanent `<Sidebar />` text, light-default DOM expectations, or old FE-05 copy conflict directly with the FE-06 specification:

1. `frontend/src/theme/tokens.test.ts` (4 failing tests): Asserts strict monochrome greyscale RGB equality (`r === g && g === b`) and `"Playfair Display"` serif tokens replaced by FE-06 obsidian/lime (`#ccff00`, `#62daba`, `#aca7ff`) and `"Space Grotesk"` + `"Inter"`.
2. `frontend/src/App.test.tsx` (16 failing tests): Asserts permanent `<Sidebar />` landmarks (`"Main navigation"`), `"Price not available"` sidebar header text, `"Saved on this device only."` helper text, `"light"` default theme, and old FE-05 shell chrome.
3. `frontend/src/features/landing/LandingPage.test.tsx` (5 failing tests): Asserts old FE-05 hero copy (`"Every figure, with its evidence trace."`) and old proof-card structure replaced by FE-06 `"Follow the evidence."` hero, ribbon + `EvidenceDrawer`, and bento cards.
4. `frontend/src/features/landing/LandingPage.axe.test.tsx` (1 failing test): Fails finding old FE-05 landing button/heading selectors rather than an axe violation in FE-06.
5. `frontend/src/fe04-check.test.tsx` (4 failing tests): Asserts old FE-05 Landing copy and expects closed FAQ accordion items vs `details[open]` (`fe04.06`).
6. `frontend/src/features/shell/AppFooter.test.tsx` (1 failing test): Asserts old FE-05 footer tagline (`"Read the filing · Trust the evidence"`).
7. `frontend/src/features/shell/TickerTape.test.tsx` (1 failing test): Asserts old FE-05 tape copy (`"Prices not shown here"`, `"PKT"`).
8. `frontend/e2e/smoke.spec.ts` (unrun against backend in FE-06): References removed FE-05 `nav.mainNavigation` sidebar locator and old FE-05 cover copy; requires alignment in a separate test-update cycle.

## 3. Reproducible Verification Commands
Run from `/Users/canopus/FYP/siftly`:

```bash
npm run fmt:check --workspace=frontend --workspace=@siftly/i18n
npm run typecheck --workspace=frontend
npm run lint --workspace=frontend
npm run build --workspace=frontend
npm test --workspace=frontend
npm test --workspace=mobile
```

And for headless Chromium visual/layout/motion/accessibility verification (against `vite preview` + mocked `/api/v1/*` JSON matching backend contracts):

```bash
node /Users/canopus/.gemini/antigravity/brain/b61edb16-3101-42d4-b11d-1cd149e5a308/scratch/verify_fe06.mjs
```
