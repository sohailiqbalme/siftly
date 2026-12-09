# Spec: Web and mobile interface
Objective: O8   Module: M9   Status: specified (Step 11, 2026-12-09)

## Purpose
Show search, dashboard, analysis, report, comparison, evidence and assistant
screens on web and mobile, against the same backend and the same validated
results, in English and Urdu (Urdu right-to-left), with neutral icons only, a
public cover page and a public documentation section.

## Requirements

Scope for this step (D0): FR-15, FR-17, FR-18, FR-20, FR-21 as worded in
`docs/01-requirements/srs.md`. FR-1, FR-3, FR-9, FR-10, FR-14 are the backend
features the screens display, not new work. FR-16 (voice) is built in Step 10
(M8, adapter + endpoints); this step builds the voice *screens* (D7).

- **R-01 (FR-15) — Same features, web and mobile.** Web and mobile offer the
  same features: company search, metrics, trends, risk findings, peer
  comparison, reports, evidence views and the assistant, against the same
  backend and the same validated results.
- **R-02 (FR-15) — Real backend only.** Every screen calls the real backend
  through the generated TypeScript types (`@siftly/api-types`); no invented
  data, no mock API in the app code. A screen with no data shows "not
  available" with a reason, never a guessed number.
- **R-03 (FR-15) — Numbers as returned.** Every number shown is the API's
  number, displayed as returned, with its citation (metric, period, formula,
  source) where the backend provides one. The UI never recomputes or
  re-rounds a value (Step 8, D29: compare as values at the stored
  NUMERIC(20,6) precision, never as strings).
- **R-04 (FR-10/D2) — Charts from `chart_series`.** Trends are drawn from
  M6's `chart_series` (periods + values + labels). No charting library is
  chosen (ADR-0012 OPEN, B8 stays open): plain SVG on web, plain views on
  mobile, no new dependency. A period with a null value is a gap, never an
  interpolated point.
- **R-05 (FR-17) — Language switch + Urdu RTL.** The existing switch extends
  to every screen; English is the default; Urdu lays out right-to-left with
  correct direction (the existing RTL helpers). Numbers, tickers, formulas
  and source names stay unchanged in both languages. All user-facing strings
  go through i18n (en + ur) — no hard-coded strings on any new screen.
- **R-06 (FR-18) — No AI icons.** No robot, sparkle, magic-wand, brain or
  AI-badge icon anywhere, on web or mobile. Only neutral finance and
  navigation icons (chart, table, document, search, plus navigation and
  voice-input icons). The icon set is recorded below and proven by a check.
- **R-07 (FR-20) — Cover page.** Public, no login: complete information about
  the project (what it does, how it works, its limits, the educational
  notice), in English and Urdu with the language switch. Deep analysis stays
  behind login — a visitor who opens it is sent to the login page with a
  clear message (FR-20.2, FR-19.9).
- **R-08 (FR-21) — Documentation section.** Web + mobile, open to everyone
  with no login, in English and Urdu: the full formula catalogue (26
  formulas, from `docs/04-specs/formulas.md`), the risk rules (8 rules, from
  `docs/04-specs/risk-rules.md`), how the system works and its limits.
  Content comes from the repo docs, never invented.
- **R-09 (FR-16) — Voice screens.** Assistant voice input/output controls on
  web and mobile, wired to the M8 voice endpoints (`POST
  /assistant/companies/{id}/voice`); the spoken answer shown is the same
  verified text the API returns. Controls: record/stop, play answer,
  transcript shown.
- **R-10 (FR-14) — Educational notice.** Report and assistant screens show
  the notice from `app.educationalNotice`.
- **R-11 — Wireframes from the built screens.** Wireframes are drawn FROM the
  built screens (screenshots/structure of the real screens), never invented,
  and stored with the step's docs (`specs/m9-interface/wireframes.md`).
- **R-12 — Login gate (FR-19.9).** Deep analysis (search, analysis, report,
  evidence, assistant, history) requires login. A visitor who opens a gated
  view is sent to the login page with a clear message. The cover page and the
  documentation section need no login.

## Screen list (D1)

Web (`frontend/src/features/`), same set on mobile (`mobile/src/features/`,
React Native, ADR-0003):

| # | Screen | Feature folder | Main API calls |
|---|---|---|---|
| 1 | Cover page (public) | `cover/` | none |
| 2 | Documentation (public) | `docs/` | none (content from i18n, sourced from repo docs) |
| 3 | Company search (login) | `search/` | `GET /api/v1/acquisition/companies/search?q=` |
| 4 | Analysis dashboard (login) | `analysis/` | `GET /api/v1/analysis/companies/{id}`, `GET /api/v1/risk/companies/{id}`, `GET /api/v1/peers/companies/{id}`, `GET /api/v1/peers/companies/{id}/suggestions`, `GET /api/v1/evidence/companies/{id}` (report, for `chart_series` + data quality) |
| 5 | Report view (login) | `evidence/` | `GET /api/v1/evidence/companies/{id}` (four sections in fixed order: metrics, findings, peers, data quality) |
| 6 | Evidence view (login) | `evidence/` | `GET /api/v1/evidence/companies/{id}/reports/{report_id}/figures/{figure_id}` |
| 7 | Assistant (login) | `assistant/` | `POST /api/v1/assistant/companies/{id}/ask`, `POST /api/v1/assistant/companies/{id}/voice`, `GET /api/v1/assistant/history`, `GET /api/v1/assistant/history/{entry_id}` |
| 8 | Account (existing) | `auth/` | existing `AuthWorkspace` (web); mobile login screen only (register/reset/profile stay web-only, D56) |

Navigation is view state in `App` (no router dependency). The default view is
the cover page (public). The analysis dashboard also carries the "explain
report" / "explain finding" actions (`POST /api/v1/explain/...`) showing the
verified text with its notice.

## Icon set (D4)

Neutral finance/navigation icons only, drawn as inline SVG on web and as
plain views on mobile. Allowed names: `chart` (bar chart), `table` (grid),
`document`, `search`, `home` (cover), `book` (documentation), `user`
(account), `back` (arrow), `microphone` (voice input), `play` (read answer
aloud), `stop` (stop recording). Banned and never used: robot, sparkle,
magic-wand, brain, AI-badge, any emoji used as an icon. Proven by
`Icon.test` / audit tests that scan the icon source and the new screen
sources for banned names and emoji.

## Language and RTL (D3)

- The switch lives in the app header on every screen (web: `document.dir` +
  `document.lang`; mobile: `I18nManager.forceRTL` + restart notice, as built).
- All new strings are added to `packages/i18n/src/en.json` and `ur.json`
  under new keys (`search`, `analysis`, `report`, `evidence`, `assistant`,
  `cover`, `docs`, `voice`, `nav`); the existing `App.test.tsx`
  en/ur key-equality test must keep passing.
- The documentation catalogue (26 formulas, 8 risk rules) lives in the i18n
  bundles as structured arrays (`docs.formulas`, `docs.riskRules`) so web and
  mobile share one source. Names, formulas, source references and worked
  examples stay in English in both languages (FR-17: formulas and source
  names unchanged); the plain-words description and input text are translated
  into Urdu. The Urdu wording is drafted in this step and marked
  `TODO(supervisor)` (D57).
- Metric names shown in tables come from the API (`MetricResult.name`) and
  are shown as returned, in English, in both languages.

## Cover page content (D5)

What the system does; how it works (pipeline: data, validation, metrics,
risk and peers, evidence, verified explanation); what it does not do (no
buy/sell/hold advice, no price prediction, no trading, no personalised
advice); the educational notice; that deep analysis needs a free account
(sign in / register); the project facts (IIUI BSCS Final Year Project
F-23-020, team of 4, supervisor Dr. Jibran Mir). No invented facts: only what
the SRS and the repo docs state.

## Documentation content (D6)

- Formula catalogue: for each of the 26 formulas — name; what it measures in
  plain words; the formula; what each input means and where it comes from;
  the source reference ([3], [4], [5], [24], [25] as in
  `docs/04-specs/formulas.md`); one worked example, labelled illustrative.
- Risk rules: for each of the 8 rules — what it checks, its test, its
  threshold (config value, provisional where the SRS gives no number), its
  source.
- How it works: the pipeline step by step; what peer comparison shows
  (median and range, no ranking, no best company); the limits (educational
  tool, no advice, no prediction, no trading).
- References: link to the full reference list; every formula entry cites its
  reference number.

## Voice controls (D7)

- Web: record with `MediaRecorder` (browser API, no new dependency) → base64
  audio → `POST /assistant/companies/{id}/voice` → show the transcript
  (from `GET /assistant/history/{history_id}`) and the verified answer text
  (`answer.answer_text`, `speak_text` when present). "Read answer aloud"
  uses `speechSynthesis` when available, else shows the spoken text.
  `audio_base64` from the fake adapter is null, so no audio bytes are played
  until a real provider is chosen. If `MediaRecorder` is unavailable, the
  screen says so with a reason (fail closed).
- Mobile: the same voice screen and the same endpoints; typed question with
  "speak answer" (`speak_answer: true`) and the spoken text shown. Recording
  on mobile needs a native recording library, which is not chosen (D55) — the
  record control states that recording is not available in this build, with
  the reason, and the typed + spoken-answer path still works.

## Acceptance criteria

- **FR-15 / Same features:** GIVEN the web app WHEN compared with the mobile
  app THEN both offer search, metrics, trends, findings, peer comparison,
  reports, evidence views and the assistant against the same backend and the
  same validated results.
- **FR-17 / Language + RTL:** GIVEN any screen WHEN the language is switched
  THEN every string changes to the chosen language, numbers/tickers/formulas/
  sources stay unchanged, and Urdu lays out right-to-left.
- **FR-18 / No AI icons:** GIVEN every screen on web and mobile WHEN
  inspected THEN no robot, sparkle, magic-wand, brain or AI-badge icon
  appears; only the recorded neutral icon set is used.
- **FR-20 / Cover page:** GIVEN a visitor with no login WHEN opening the
  cover page THEN it loads with complete project information in EN + UR;
  GIVEN the same visitor WHEN opening deep analysis THEN they are sent to
  the login page with a clear message.
- **FR-21 / Documentation:** GIVEN a visitor with no login WHEN opening the
  documentation section THEN it shows the full formula catalogue, the risk
  rules, how the system works and its limits, in EN + UR, on web and mobile.
- **FR-14 / Notice:** GIVEN the report screen or the assistant screen WHEN
  rendered THEN the educational notice is shown (from
  `app.educationalNotice`).
- **Charts:** GIVEN a metric with a trend WHEN its chart renders THEN the
  points come from `chart_series`; GIVEN a null period WHEN rendered THEN it
  is a gap, never an invented point.
- **Fail closed:** GIVEN the backend is unavailable or a company has no data
  WHEN a screen loads THEN it shows "not available" with a reason, never a
  guessed number or a blank screen.
- **No invented data:** GIVEN the test suite WHEN inspected THEN every
  fixture is clearly synthetic ("TEST"); no test calls the internet or a real
  LLM or speech service.
- **Quality bar:** `make check` exits 0 with zero warnings; backend pytest
  shows the old 504 still green; frontend + mobile tests green with the new
  screens covered; `gitleaks detect` clean; no banned wording ("US only"
  etc.) anywhere new; every new screen rendered and checked.

## Inputs and outputs (link to contracts)
Inputs: verified results from the backend API, typed by
`packages/api-types/src/generated.ts` (never hand-edited). Outputs: screens
in English and Urdu, right-to-left in Urdu, neutral icons only. No new
backend migration; no endpoint changes (`make openapi types` not needed
unless an endpoint changes — none is expected).

## Decisions (D0–D8; handover list numbers D45–D53)

- D0 (D45) Scope: FR-15 + FR-17 + FR-18 + FR-20 + FR-21 as worded in the SRS;
  FR-1/FR-3/FR-9/FR-10/FR-14 are displayed backend features, not new work.
  The roadmap's "FR-20 approval + build order" (B6) and "React Native
  confirmation" (B7) stay open decisions for the end of the project; this
  step builds the cover page and the mobile app as specified.
- D1 (D46) Screen list: the 8 screens in the table above; mobile gives the
  same features as web.
- D2 (D47) Charts: plain SVG (web) / plain views (mobile) from M6's
  `chart_series`, no new dependency; null values are gaps, never
  interpolated; charting library choice (B8 / ADR-0012) stays open.
- D3 (D48) Language + RTL: the existing i18n switch + RTL helpers extended
  to every screen; all new strings in en + ur; numbers, tickers, formulas
  and source names unchanged.
- D4 (D49) Icons: the neutral set recorded above; no robot, sparkle,
  magic-wand, brain or AI-badge icon anywhere, proven by a check.
- D5 (D50) Cover page: public page with project information, how it works,
  limits and the educational notice; deep analysis behind login with a clear
  redirect message.
- D6 (D51) Documentation: the docs section renders the repo's formula
  catalogue (26 formulas) and risk rules (8 rules) plus how-it-works and
  limits, from the repo docs, in EN + UR, public.
- D7 (D52) Voice screens: voice controls wired to the M8 voice endpoints;
  the spoken answer shown is the API's verified text. Control set:
  record/stop, play answer, transcript shown.
- D8 (D53) Wireframes: drawn from the built screens after they exist, stored
  with the step's docs, never invented.

## Out of scope
Evaluation (Step 12 / M10), a charting library, an E2E test framework, a
real LLM provider or speech provider, changing any backend rule, formula,
risk rule, peer logic, report logic or verification, inventing screens,
figures or wireframes, or real-company seed data beyond the test fixtures.
Mobile register / reset / verify / profile screens (web-only for now, D56).

## Open questions
- `TODO(supervisor)`: is the Urdu wording of the documentation catalogue
  (formulas + risk rules, drafted in this step) correct? (D57)
- `TODO(supervisor)`: which React Native audio recording library, if any,
  should the mobile voice screen use? (D55)
- Found during this step, `TODO(supervisor)`: the analysis / risk / peers /
  evidence / explain read endpoints do not require login on the backend —
  only the M8 assistant endpoints and history do. FR-19.9 says login is
  required for deep analysis. This step enforces the gate in the UI; is the
  UI gate enough, or must the backend require login on those read endpoints
  too? (D54)
- Mobile API base URL for a real device: the dev default
  `http://127.0.0.1:8000` is a placeholder for the emulator; the production
  value is `TODO(supervisor)` (D58).
