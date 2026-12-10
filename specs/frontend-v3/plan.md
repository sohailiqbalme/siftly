# Plan: Siftly web frontend v3

## Approach

Rebuild the web frontend in place, screen by screen, on a new foundation
(tokens + one client + shared components). The old Step 11
screens are replaced as their v3 versions land; dead code (old
`apiClient.ts`, `authClient.ts`, old screens) is deleted only when nothing
imports it any more. Mobile is untouched. i18n changes are additive only.

Order: Phase 0 (this spec/plan/tasks + decisions) → Phase 1 (foundation:
deps, tokens, client, no-sample check, shared components, nav/
footer, i18n keys) → Phase 2 (screens 1–10 in brief order) → Phase 3
(tests, Playwright, Docker, CI). Verify with `make check` after every
phase; commit locally in small one-idea commits; never push.

## Data strategy (Sohail's correction, 2026-12-10)

No stand-in data anywhere. Every figure shown comes from the real
backend. The brief's §5 numbers are forbidden in app code. A screen or
section whose data has no real backend source yet renders the fail-closed
state: "Not available" with one plain sentence naming the missing source,
plus a Retry button. Unit-test fixtures may use small synthetic numbers,
but only inside test files, clearly test data, never imported by app
code — and never a brief §5 number.

## Files and modules touched

New:
- `frontend/src/theme/tokens.ts` — colours, spacing, radii, type scale.
- `frontend/src/api/client.ts` — the one client (brief §9 shapes).
- `frontend/src/api/types.ts` — v3 response shapes.
- `frontend/scripts/check-no-sample.mjs` — no-sample-data build check
  (greps `src/` for the word "sample", sample file/flag references, and
  the brief's §5 numbers; fails the build on any hit).
- `frontend/src/components/NumberLine.tsx` + `numberLineMath.ts` —
  the number-line visual + its math.
- `frontend/src/components/EvidenceChip.tsx` — source chip.
- `frontend/src/components/ScreenStates.tsx` — loading skeleton, empty,
  error/not-available (+Retry), offline banner, rate-limited.
- `frontend/src/components/formatNumber.ts` — number/currency/percent
  formatters (tabular numerals).
- `frontend/src/features/peers/`, `company/`, `market/`, `sources/`,
  `search/`, `assistant/`, `saved/`, `docs/`, `accounts/`, `cover/` —
  one folder per v3 screen (+ its test file next to it).
- `frontend/tests/e2e/*.spec.ts` — Playwright smoke tests.
- `frontend/playwright.config.ts`.
- `infra/Dockerfile.frontend-prod` + `infra/nginx-frontend.conf`.
- `specs/frontend-v3/{spec,plan,tasks}.md` (this folder).

Changed:
- `frontend/src/App.tsx` — v3 views + nav pills + bottom bar + footer +
  offline banner.
- `frontend/src/index.css` — dark violet-ink theme from tokens.
- `frontend/index.html` — Bricolage Grotesque font link.
- `frontend/package.json` — add recharts, @tanstack/react-table,
  lucide-react, @playwright/test, @vitest/coverage-v8; scripts for the
  build check + coverage + Playwright.
- `frontend/vitest.config.ts` — coverage threshold 80 (lines).
- `packages/i18n/src/en.json`, `ur.json` — ADD new keys only.
- `.github/workflows/ci.yml` — add Playwright job + production build
  check (merge-blocking behaviour unchanged).
- `docs/07-delivery/deployment.md` — production frontend build + deploy
  notes.
- `STATUS.md`, `CHANGELOG.md`.

Deleted (only when nothing imports them any more):
- `frontend/src/api/apiClient.ts` (+ its test, migrated into client tests).
- `frontend/src/features/auth/authClient.ts` (auth moves into client.ts).
- Old Step 11 screens replaced by v3 versions (`analysis/`, `evidence/`
  except the figure-evidence view, old `search/`, `assistant/` files as
  replaced, old `cover/`, `docs/` as replaced).

## Data and contracts

### Real data only

Every figure comes from the real backend (SEC EDGAR filings via M1,
validation via M2, metrics via M3, risk via M4, peers via M5, evidence
via M6, explanation via M7, assistant via M8, accounts via M11). The
following have NO real backend source yet, so their screens render
"Not available" naming the missing source (D67 scope): market prices
(price, market cap, P/E, EPS growth — no price provider, B2), fair-value
scenarios, analyst-ratings counts, 13F ownership, Form 4 insiders, FRED
macro, sector moves, risk meter, watchlist-vs-index, saved-analyses
listing, per-area scores (Value/Quality/Growth — not in the 26 formulas,
D69). The cover page shows one real number line from the live backend
if one is available, otherwise the "Not available" state.

### Client: brief contract adapted to the real backend

| v3 call | Real backend source |
|---|---|
| `listCompanies` | `GET /api/v1/acquisition/companies/candidates` |
| `getCompany(ticker)` | search → report fetch + bootstrap pipeline (ingest → validate → analyze → risk → peers → report) → verified summary via explain; price/market-cap figures Not available (no price data) |
| `getPeers(ticker)` | peer comparison + report metrics + chart series (5y trail) |
| `search(q, sector, verifiedOnly)` | `GET /api/v1/acquisition/companies/search` |
| `ask(question, language)` | advice check first (fixed reply) → `POST /api/v1/assistant/companies/{id}/ask` |
| `getHistory()` | `GET /api/v1/assistant/history` |
| `getMarket()` | Not available (no backend) |
| `getSources()` | i18n card copy; EDGAR Live, others Delayed (no backend) |
| `listAnalyses()` / `getAnalysis(id)` / save / delete | Not available (no backend list endpoint) |
| `getOwnership()` / `getInsiders()` / `getAnalystCounts()` | Not available (no backend) |
| `getFormulas()` | i18n catalogue (26 formulas + 8 risk rules, must match the backend exactly) |
| auth (login/register/logout/...) | real backend (unchanged, cookie-based) |
| `health()` | `GET /health` |

Error mapping (client): 401 → caller routes to login; 429 → i18n
"Too many tries. Wait a minute and try again."; 5xx / network (after one
retry) → "Not available" + request id in small print. Lockout text comes
from the backend response, never invented. Every error shape is
`{code, message, message_ur, request_id}`. A `not_available` error from
the client means "no real source is connected for this yet"; the screen
shows its own section-specific sentence naming the missing source.

### No-sample-data build check

- `scripts/check-no-sample.mjs` runs in `npm run build` before `vite
  build`: it greps `frontend/src/` for the word "sample" (any case), for
  `sample.json` / `VITE_DEMO_SAMPLE`, and for the brief's §5 numbers
  (313.42, 4574034, 65.16, 25.36, 9.48, 8.56, 7.42, 4.14). Any hit fails
  the build.
- Verified in Phase 1: the check passes on the clean tree, and fails when
  a brief §5 number is planted in a scratch file under `src/` (removed
  afterwards).

### Number-line math

`numberLineMath.ts`: `median(values)`, `range(values)` (min/max),
`trail(values)` (last five, oldest first), `position(value, min, max)`
(0–1 clamp for dot placement), `formatDelta`. All pure functions, unit
tested, including empty/single-value inputs (fail closed: no median
without ≥1 peer value; below MIN_PEERS the line shows
"insufficient peers" — the backend's MIN_PEERS=3 rule is respected).

## Errors and edge cases

- No price data: price, market cap and every price-derived
  figure render "Not available" with the reason, never a stale number.
- A metric with no peer values: the number line shows the company value
  only, with "insufficient peers" and no median line.
- A figure whose evidence is missing: the chip is not rendered and the
  figure shows "Not available" (a figure without a source chip is a bug).
- Assistant advice question ("Should I buy…?"): the fixed reply from
  brief §6 Screen 6. The assistant screen shows the current company's
  verified figures under the reply.
- Verifier failure: the answer is replaced, never partially shown.
- Voice: transcript is shown for correction before sending; input uses
  the browser SpeechRecognition API when available (transcript appears in
  the box for the user to correct, then they send as text); when the
  browser has no speech recognition, the existing MediaRecorder →
  backend voice endpoint flow is used instead. The answer is read aloud
  only when the user turns voice output on. No audio bytes are stored.
- 360px: number lines stack; the trail becomes a small "5Y" sparkline
  under the value; the donut becomes a list; the assistant is full-screen
  chat with history behind a menu; forms are single-column, tap targets
  ≥44px.
- RTL: `dir` flips on language change (existing App behaviour); number
  lines, pills and tables must not break in RTL (logical CSS properties
  only — no physical left/right positioning in components).

## Test strategy

- Vitest unit: number-line math, formatters, contrast ratios of the
  theme tokens (≥4.5:1 for text colours), every i18n key used (a test
  renders each screen in EN + UR and asserts no missing-key warnings),
  client error mapping (401/429/5xx/network), the no-sample check (passes
  on the clean tree, fails on a planted brief number).
- Vitest component: each screen in loading / empty / error / offline
  states (offline via `navigator.onLine` stub + events).
- Playwright smoke (against `vite preview` + mocked auth):
  login flow, peers page renders number lines, company report renders
  source chips, assistant asks a question and shows the verifier badge,
  API failure shows "Not available", no invented data present anywhere
  in the app.
- Coverage: ≥80% lines on the frontend (`npm run test:coverage`).
- `make check` after every phase; `npm audit --audit-level=high` clean
  (or recorded).

## Risks

- Recharts bundle size / React 19 compat: pin known-good versions,
  lazy-load charts (`React.lazy`) so the first paint stays light.
- Playwright browser download on this VM / in CI: `npx playwright
  install chromium` needs network; if it fails here, the smoke tests run
  in CI and the failure is recorded honestly.
- Urdu translations for ~150 new keys: written by the builder in simple
  Urdu from the existing `ur.json` patterns; marked for supervisor review
  (D57 covers docs wording; new keys follow the same rule).
- The production Docker image cannot be built on this VM (no Docker);
  verified in CI / on the Mac (D64).
- The no-sample check is grep-based: it catches the word "sample" and
  the brief's §5 numbers, but it cannot catch a real-looking invented
  number that is not a brief §5 number — code review still owns that.
