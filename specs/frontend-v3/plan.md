# Plan: Siftly web frontend v3

## Approach

Rebuild the web frontend in place, screen by screen, on a new foundation
(tokens + one client + sample data + shared components). The old Step 11
screens are replaced as their v3 versions land; dead code (old
`apiClient.ts`, `authClient.ts`, old screens) is deleted only when nothing
imports it any more. Mobile is untouched. i18n changes are additive only.

Order: Phase 0 (this spec/plan/tasks + decisions) → Phase 1 (foundation:
deps, tokens, client, sample data, kill-switch, shared components, nav/
footer, i18n keys) → Phase 2 (screens 1–10 in brief order) → Phase 3
(tests, Playwright, Docker, CI). Verify with `make check` after every
phase; commit locally in small one-idea commits; never push.

## Files and modules touched

New:
- `frontend/src/theme/tokens.ts` — colours, spacing, radii, type scale.
- `frontend/src/api/client.ts` — the one client (brief §9 shapes).
- `frontend/src/api/types.ts` — v3 response shapes.
- `frontend/src/api/sampleLoader.ts` — demo-mode sample loader (dynamic
  import, guarded by the compile-time flag).
- `frontend/src/data/sample.json` — brief §5 data only, labelled SAMPLE.
- `frontend/scripts/check-no-sample.mjs` — production build check.
- `frontend/src/components/NumberLine.tsx` + `numberLineMath.ts` —
  the number-line visual + its math.
- `frontend/src/components/EvidenceChip.tsx` — source chip.
- `frontend/src/components/SampleBadge.tsx` — SAMPLE label.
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
- `frontend/vite.config.ts` — `define` for `__SIFTLY_DEMO_SAMPLE__`
  (compile-time boolean, so Rollup eliminates the sample branch in
  production builds).
- `frontend/src/vite-env.d.ts` — declare the flag.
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

### Sample data (brief §5 only)

Six companies (AAPL, MSFT, JNJ, JPM, AMZN, CAT) with price, market cap,
P/E, EPS growth 1Y; AAPL fair value cautious $268 / base $304 /
optimistic $341 with price pin $313.42; AAPL analyst counts Strong Buy 21,
Buy 3, Hold 13, Sell 2, Strong Sell 2; AMZN top holders (13F, 31 Mar 2025)
Bezos 8.56%, Vanguard 7.42%, BlackRock 4.14%; ownership donut
Institutional 65.16%, Insiders 25.36%, Other 9.48%. Every other number
on sample screens (sector moves, risk-meter dials, FRED values, trailing
returns, per-area scores Value 68 / Quality 78 / Growth 93, insider
filings, sector list) is derived ONLY from these or is explicitly a
placeholder shape with no invented value — where the brief gives no
number, the screen shows "Not available", never a guessed number.

### Client: sample vs real backend

| v3 call | Demo mode (`VITE_DEMO_SAMPLE=true`) | Production (flag off) |
|---|---|---|
| `listCompanies` | sample.json six companies | candidates + search (real backend) |
| `getCompany(ticker)` | sample company | search → report fetch + bootstrap (real backend); price/market-cap figures Not available (no price data) |
| `getPeers(ticker)` | sample peer values + 5y trail | peer comparison + suggestions + chart series (real backend) |
| `search(q, sector, verifiedOnly)` | sample filter | searchCompanies (real backend) |
| `ask(question, language)` | sample starter answers | askQuestion on the selected company (real backend) |
| `getHistory()` | sample history | fetchHistory (real backend) |
| `getMarket()` | sample market | Not available (no backend) |
| `getSources()` | sample sources | EDGAR Live via /health; others Not available |
| `listAnalyses()` / `getAnalysis(id)` | sample snapshots | Not available (no backend list endpoint) |
| `getFormulas()` | i18n catalogue (same both modes) | i18n catalogue (same both modes) |
| auth (login/register/logout/...) | real backend (unchanged) | real backend (unchanged) |
| `health()` | real backend | real backend |

Error mapping (client): 401 → caller routes to login; 429 → i18n
"Too many tries. Wait a minute and try again."; 5xx / network (after one
retry) → "Not available" + request id in small print. Lockout text comes
from the backend response, never invented. Every error shape is
`{code, message, message_ur, request_id}`.

### Kill-switch mechanics

- `vite.config.ts` defines `__SIFTLY_DEMO_SAMPLE__` as a boolean literal
  from the env flag at build time.
- `sampleLoader.ts` does `if (__SIFTLY_DEMO_SAMPLE__) { const m = await
  import("../data/sample.json"); ... }` — Rollup eliminates the dead
  branch (and the JSON chunk) when the flag is false.
- `scripts/check-no-sample.mjs` runs in `npm run build` after `vite
  build` when the flag is off: it fails the build if `dist/` contains
  the string "SAMPLE" or a `sample` asset. In demo mode the check is
  skipped.
- Verified empirically in Phase 1: build with the flag off, grep `dist/`
  for SAMPLE (must be empty); build with the flag on, confirm the sample
  screens render.

### Number-line math

`numberLineMath.ts`: `median(values)`, `range(values)` (min/max),
`trail(values)` (last five, oldest first), `position(value, min, max)`
(0–1 clamp for dot placement), `formatDelta`. All pure functions, unit
tested, including empty/single-value inputs (fail closed: no median
without ≥1 peer value; below MIN_PEERS the line shows
"insufficient peers" — the backend's MIN_PEERS=3 rule is respected).

## Errors and edge cases

- No price data in production: price, market cap and every price-derived
  figure render "Not available" with the reason, never a stale number.
- A metric with no peer values: the number line shows the company value
  only, with "insufficient peers" and no median line.
- A figure whose evidence is missing: the chip is not rendered and the
  figure shows "Not available" (a figure without a source chip is a bug).
- Assistant advice question ("Should I buy…?"): the fixed reply from
  brief §6 Screen 6, followed by the verified figures.
- Verifier failure: the answer is replaced, never partially shown.
- Voice: transcript is shown for correction before sending; audio is
  transcribed client-side first (existing MediaRecorder flow); no audio
  bytes are stored.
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
  client error mapping (401/429/5xx/network), sample loader (demo on/off),
  kill-switch script (dist grep).
- Vitest component: each screen in loading / empty / error / offline
  states (offline via `navigator.onLine` stub + events).
- Playwright smoke (against `vite preview` in demo mode + mocked auth):
  login flow, peers page renders number lines, company report renders
  source chips, assistant asks a question and shows the verifier badge,
  API failure shows "Not available", production build contains no sample
  data.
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
- Sample-data elimination depends on Rollup dead-branch elimination;
  verified empirically in Phase 1, not assumed.
