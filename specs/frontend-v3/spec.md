# Spec: Siftly web frontend v3 (production-ready rebuild)

Objective: O8 · Module: M9 · Status: complete (built 2026-12-10, HEAD 64600f1; Sohail's brief 2026-12-10,
FRONTEND-DESIGN-PROMPT-v3)

## Purpose

Rebuild the web frontend per the v3 design brief: 10 screens, the
"number-line atlas" concept, dark violet-ink theme, Recharts + TanStack
Table, Vitest + Playwright, EN+UR i18n with RTL, one API client,
full loading/empty/error/offline/rate-limited states, Docker + CI.
Real data only: Sohail's correction of 2026-12-10 overrides the brief's
sample-data parts — no stand-in data anywhere; every figure comes from
the real backend, and a screen whose data has no real source yet renders
the fail-closed "Not available" state naming the missing source.

The brief is Sohail's direct instruction and supersedes the Step 11
interface where it conflicts. The Step 11 frontend (8 screens, plain SVG
charts, no charting library) is REPLACED by this design on web. Mobile
keeps its Step 11 screens (decision D70); the web rebuild must not break
mobile — no existing i18n key is removed or renamed.

## Requirements

### Foundation

- V3-01: Design tokens live in one file, `frontend/src/theme/tokens.ts`
  (colours, spacing, radii, type scale from brief §4). No colour or size
  is hard-coded in a component. (Brief §4)
- V3-02: All API calls go through one module, `frontend/src/api/client.ts`.
  Components never call `fetch` directly. The client attaches nothing by
  hand (httpOnly cookie is sent by the browser) and retries once on a
  network error, then surfaces the error state. (Brief §9)
- V3-03: No stand-in data anywhere. Every figure shown comes from the
  real backend. The brief's §5 numbers are forbidden in app code — no
  figure from that section may appear in any source file. A screen or
  section whose data has no real backend source yet renders the
  fail-closed state: "Not available" with one plain sentence naming the
  missing source, plus a Retry button. (Sohail's correction 2026-12-10;
  brief §2 rule 12, §7)
- V3-04: No-sample-data build check: `npm run build` FAILS if any file
  under `frontend/src/` contains the word "sample", a reference to a
  sample file or flag, or any brief §5 number. The check is
  `frontend/scripts/check-no-sample.mjs`, run before `vite build`.
  Unit-test fixtures may use small synthetic numbers, but only inside
  test files, clearly test data, never imported by app code — and never
  a brief §5 number. (Sohail's correction 2026-12-10; brief §10)
- V3-05: The number-line component shows, for one metric: the company's
  value in large type, a trail of the last five years (oldest faintest),
  peer dots, the amber peer-median line with its label, and the faint peer
  range band. Hovering/tapping a dot shows a tooltip: company name, value,
  source chip, filing date. (Brief §3)
- V3-06: Every figure carries its source chip (`10-K · filed 2025-11-03`
  shape). A figure without a source chip is a bug. Clicking a chip opens
  the figure's evidence. (Brief §2 rule 6)
- V3-07: Every screen defines all five states: loading (skeleton panels,
  no blank-page spinner), empty (plain sentence + one action), error /
  not-available (fail closed, "Not available" + one plain sentence +
  Retry), offline (top banner), rate-limited / locked (429 message,
  lockout time from the backend, never invented). (Brief §7)
- V3-08: Top navigation as pills (Market · Peers · Company · Assistant ·
  Sources · Docs) + search icon + language switcher (EN | اردو) + Sign in
  or the user's name with a menu (Profile, Saved analyses, Sign out).
  Footer on every page: "Educational research tool, not investment
  advice." At 360px the navigation becomes a bottom bar (Market, Peers,
  Company, Assistant, More). (Brief §6 nav, §8)
- V3-09: No buy/sell/hold advice, no price predictions, no composite
  "AI score", no rankings/leaderboard/"best company", no news sentiment
  in any score. Fair value is three scenarios only, always labelled
  "not a forecast" with assumptions listed. Scores exist only per area
  (Value, Quality, Growth), labelled "descriptive, not a grade".
  Analyst ratings appear as counts only. (Brief §2 rules 1–5, 7)
- V3-10: The AI writes plain-language summaries of already-verified
  figures only. Every summary carries "Verifier: all figures matched".
  If a figure does not match, the sentence is dropped, never guessed.
  (Brief §2 rule 8)
- V3-11: No AI icons, no robot/sparkle/brain/magic-wand imagery. Neutral
  finance icons only (Lucide). No emoji anywhere. No green/red tables, no
  gradient washes, no candlestick wallpaper, no ticker-tape marquee.
  (Brief §2 rules 9–10)
- V3-12: Tokens live in httpOnly cookies only. Never localStorage or
  sessionStorage for any token. The frontend never reads the token value.
  Logout calls the backend, which invalidates it. (Brief §2 rule 11)
- V3-13: All visible strings go through i18n (EN + UR, Urdu RTL). No
  hard-coded visible text. Every i18n key used is covered by a test.
  (Brief §1, §10)
- V3-14: Text contrast at least 4.5:1; keyboard focus always visible
  (2px amber outline); every control has a visible label or accessible
  name; layout works down to 360px; `prefers-reduced-motion` respected.
  (Brief §4)

### Screens (brief §6)

- V3-15: Screen 1 Peers — headline "Where each company sits, not who's
  ahead.", sector pills, the question bar ("Ask one question across all
  companies"), stacked number lines for Altman Z-Score, Return on Capital,
  P/E, Revenue Growth (5Y), Debt / Equity, "Show my watchlist only"
  toggle, no sort-by-best. (Brief §6 Screen 1)
- V3-16: Screen 2 Company report — huge ticker, header strip of key
  figures with source chips, scores row (Value/Quality/Growth, descriptive
  not grades), number lines, fair-value band (three zones + price pin +
  "not a forecast" + assumptions), one-year chart (company vs sector vs
  S&P 500, dividend-adjusted), analyst counts stacked bar only,
  ownership (13F donut + Active vs Passive + Investor Type bars + Top 10
  holders table, "largest holders, not a ranking of quality"), business
  summary with the verifier badge, insider activity (last three Form 4
  filings, no commentary), "Save this analysis" (login) + "Export PDF
  report". (Brief §6 Screen 2)
- V3-17: Screen 3 Market conditions — headline "Is risk building up?",
  sector moves (diverging bars, 1 month), risk meter (four dials, each a
  number line with its median + one plain sentence + source), FRED macro
  strip (four numbers, labelled FRED), watchlist vs S&P 500 (1Y + trailing
  returns 1M/3M/YTD/1Y). No holdings, no profit/loss, no tax figures.
  (Brief §6 Screen 3)
- V3-18: Screen 4 Sources — one card per source (SEC EDGAR, licensed
  price provider, FRED, 13F, Form 4) with status dot (Live / Delayed), what it provides, freshness, "What it does" / "What it never
  does"; plus a final card "What Siftly never does". (Brief §6 Screen 4)
- V3-19: Screen 5 Search — one large search box (debounced 300ms),
  sector pills, "Verified figures only" toggle, result rows (ticker,
  name, sector, one line of figures with source chips), click opens the
  company report, empty state "No company matches that search." + clear
  button. No invented "did you mean". (Brief §6 Screen 5)
- V3-20: Screen 6 Assistant — chat page, history on the left (login),
  conversation on the right, text + microphone input, voice transcript
  shown for correction before sending, answer read aloud if voice output
  is on, language passed explicitly (never auto-detected), every answer
  with evidence chips + "Verifier: all figures matched", verifier failure
  replaces the answer with "I can't verify that — here's what is verified
  instead" + the verified figures, guardrails shown under the input, the
  fixed advice reply, starter-question chips. (Brief §6 Screen 6)
- V3-21: Screen 7 Saved analyses and reports — login required, list with
  company/date/"Immutable snapshot" badge, opening one shows the frozen
  snapshot with the banner "Snapshot from 10 Dec 2026. Figures are
  frozen; open the live report for today's numbers.", per item "Open live
  report" / "Export PDF" / "Delete", PDF export matches the on-screen
  report with the footer "Educational research tool, not investment
  advice." + snapshot date, empty state "You have no saved analyses yet."
  + "Browse companies". (Brief §6 Screen 7)
- V3-22: Screen 8 Documentation — no login, left nav (How it works,
  Formula catalogue, Risk rules, Limits, References), pipeline in five
  steps, all 26 formulas in 8 groups (each: meaning, formula, inputs and
  filing source, worked example) matching the backend exactly, 8 risk
  rules with thresholds shown as current config values labelled
  "provisional until confirmed", limits, EN + UR, no AI icons.
  (Brief §6 Screen 8)
- V3-23: Screen 9 Accounts — login (wrong credentials: "Email or password
  is wrong.", lockout after 5 failed tries for 15 minutes with the time),
  register (name/email/password + strength hint + language choice,
  "Check your email to verify your account."), forgot password (always
  the same reply), profile (name/email/language/voice on-off, change
  password with old password, delete account with one confirm + saved
  work explanation), admin user list (disable/enable only; admin cannot
  see another user's saved analyses or change their own role), every auth
  screen states the httpOnly-cookie storage rule in small print.
  (Brief §6 Screen 9)
- V3-24: Screen 10 Cover page — public, headline "See what the numbers
  actually say.", four steps in plain words, one real number line from
  the live backend if one is available, otherwise the "Not available"
  state — nothing made up on the cover, "Create account" + "Sign in"
  documentation" link, footer "Educational research tool, not investment
  advice." (Brief §6 Screen 10)

### Data: real backend only

- V3-25: The client calls the real backend for every call (mapped in
  plan.md). For every surface with no backend — fair-value scenarios,
  analyst ratings, 13F ownership, Form 4 insiders, FRED macro, sector
  moves, risk meter, watchlist-vs-index, saved-analyses listing,
  per-area scores, market prices — the client throws the not-available
  error and the screen renders "Not available" with one plain sentence
  naming the missing source, plus a Retry button. Never a guessed number,
  never a stale number, never a silent blank. (Sohail's correction
  2026-12-10; brief §9, §2 rule 12)
- V3-26: The brief's API contract (§9) differs from the built backend
  (module paths, company UUIDs not tickers). The frontend builds against
  the brief's contract shapes through `src/api/client.ts`; the client
  adapts those shapes to the real backend endpoints and invents no
  endpoints. Backend alignment is recorded as a decision (D68), not
  silently worked around in components.
- V3-27: The per-area scores (Value/Quality/Growth) and the fair-value
  model are NOT in the SRS's 26 formulas, and no backend computes them.
  Until the backend defines them, those sections render "Not available"
  naming the missing source. Recorded as a new-metrics decision (D69).
- V3-28: No backend exists for fair-value scenarios, analyst ratings,
  13F ownership, Form 4 insiders, FRED macro, sector moves, risk meter
  or watchlist-vs-index. Those screens render "Not available" naming the
  missing source, and are recorded as new backend scope (D67).

### Tests, build, deploy

- V3-29: Vitest unit tests for number-line math (median, range, trail),
  formatters, and every i18n key used. Target ≥80% line coverage on the
  frontend. (Brief §10)
- V3-30: Playwright smoke tests: login flow, peers page with number
  lines, company report with source chips, assistant question + verifier
  badge, API failure shows "Not available", no invented data present
  anywhere in the app. (Brief §10, §11; Sohail's correction 2026-12-10)
- V3-31: Docker multi-stage build (build, then serve static files).
  `infra/Dockerfile.frontend-prod` + static server with security headers.
  (Brief §10)
- V3-32: CI runs the checks as parallel jobs (`.github/workflows/ci.yml`):
  the frontend-and-mobile job runs lint, typecheck, unit tests and the
  production build; the Playwright job runs the production build first and
  then the Playwright smoke tests against the built app (see
  `frontend/playwright.config.ts`). The jobs have no `needs:` ordering, so
  they run in parallel. CI runs on every push and must pass; there is no
  branch-protection rule, so no CI step blocks a merge by itself
  (CONTRIBUTING.md).
- V3-33: Performance (NFR-2): saved report ≤ 5s, new analysis ≤ 30s,
  assistant answer ≤ 15s for 90% of requests. Lazy-load charts and the
  PDF export. No layout shift while number lines load (skeleton reserves
  their height). (Brief §10)
- V3-34: Security: HTTPS only in production, security headers on every
  response, `npm audit` clean of high/critical (or recorded), no secrets
  in code/logs/URLs, rate-limit and lockout messages come from the
  backend, never invented. (Brief §10)

## Acceptance criteria

- GIVEN the brief WHEN the build is done THEN all ten screens exist at
  1280px and 360px with the same content, and every §11 checklist item
  that can be checked on this machine is true (V3-15–V3-24).
- GIVEN the build runs WHEN it checks the source THEN it fails if any
  file under `frontend/src/` contains the word "sample", a sample file or
  flag reference, or any brief §5 number (V3-04).
- GIVEN a screen whose data has no real source WHEN it loads THEN it
  shows "Not available" naming the missing source, with a Retry button,
  never a guessed number (V3-07, V3-25).
- GIVEN the API fails WHEN a screen loads THEN it shows "Not available"
  with a Retry button, never a guessed number (V3-07).
- GIVEN a signed-out visitor WHEN they open deep analysis THEN they are
  sent to login with a clear message; Market, Peers, Sources and Docs
  stay public (V3-08, V3-23).
- GIVEN `make check` WHEN it runs THEN it exits 0 with zero warnings
  (V3-29–V3-32).

## Inputs and outputs

- Inputs: the brief (`~/workspace/user/files/FRONTEND-DESIGN-PROMPT-v3-2026-12-10_0_iq1f.md`),
  backend OpenAPI (`backend/openapi.json`, 34 paths), existing i18n
  (`packages/i18n/src/en.json`, `ur.json` — additive only, no key removed
  or renamed; mobile uses the same package), existing auth behaviour
  (`frontend/src/features/auth/authClient.ts`, cookie-based), the 26
  formulas + 8 risk rules (i18n `docs.formulas` / `docs.riskRules`,
  must match the backend exactly).
- Outputs: `frontend/src/theme/`, `frontend/src/api/client.ts`,
  `frontend/scripts/check-no-sample.mjs`, `frontend/src/features/{peers,
  company, market, sources, search, assistant, saved, docs, accounts,
  cover}/`, `frontend/src/components/` (shared number-line, states,
  evidence chip), `frontend/e2e/` (Playwright),
  `infra/Dockerfile.frontend-prod`, CI extension, this spec + plan +
  tasks in `specs/frontend-v3/`.

## Out of scope

- Backend endpoints (no new backend code in this task; alignment is D68).
- Mobile v3 (mobile keeps Step 11 screens; D70).
- Real price provider, real LLM provider/model, real 13F/FRED ingestion
  (all TBD/supervisor; those screens show "Not available" until then).
- Real PDF generation library (export uses the browser print path; see plan).
- Staging/production deployment itself (Docker image build cannot be
  verified on this VM — no Docker; D64).

## Open questions

- D65 Altman Z market variant (from Sohail's 2026-12-09 question).
- D66 B8 decided-by-brief: Recharts + TanStack Table + Playwright.
- D67 No-backend screens render "Not available" naming the missing
  source; new backend scope.
- D68 Brief API contract vs built backend; the client adapts to the real
  endpoints, alignment work remains.
- D69 Per-area scores + fair-value model are not in the SRS's 26 formulas
  and have no backend; "Not available" until defined.
- D70 Mobile keeps Step 11 screens; v3 mobile alignment is future work.
