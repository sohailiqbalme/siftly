# Frontend — web app (M9)

Objective O8. React + TypeScript web interface for search, dashboard, report, comparison and assistant.

Inputs: backend API responses. Outputs: web screens in English and Urdu, no AI icons.

## Setup

Install workspace dependencies from the repo root (`npm ci`), then install
the Playwright browser once: `npx playwright install --with-deps chromium`
(needed for the Playwright smoke tests in `frontend/e2e/`; CI installs it in
its own job). Run the smoke tests with `npm run test:e2e --workspace=frontend`
from the repo root — the runner builds the app first and serves the built app
with `vite preview` (see `frontend/playwright.config.ts`).

No sample data anywhere: every figure comes from the real backend, and a
screen with no real source yet shows "Not available" naming the missing
source. The build fails if a brief §5 number appears in app code
(`frontend/scripts/check-no-sample.mjs`).
