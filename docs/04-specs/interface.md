---
id: DOC-INTERFACE-SPEC
title: Interface (M9) — web and mobile screens
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-10
---

# Interface (M9) — web and mobile screens

Module: M9. Step 11, 2026-12-09. Objective O8. Covers FR-15, FR-17, FR-18,
FR-20, FR-21 as worded in `docs/01-requirements/srs.md`, plus the screen
rendering of FR-14 (notice), FR-16 (voice screens) and the FR-19.9 login
gate. FR-1, FR-3, FR-9, FR-10 are backend features the screens display, not
new work. No endpoint changes in this step, no new migration.

Scope note (2026-12-10): the web UI is now the v3 rebuild — 10 screens,
`specs/frontend-v3/spec.md` — and the Step 11 web screens are gone (the old
`frontend/src/features/analysis/` and `frontend/src/features/evidence/`
folders are empty). This document now records the Step 11 screens as built
for mobile, which keeps them (D70), plus the Step 11 history. For the web
screens, `specs/frontend-v3/spec.md` is the spec; the sections below describe
the Step 11 design they replaced on web.

## Screens

Web (v3, `frontend/src/features/`, `specs/frontend-v3/spec.md`):

| # | Screen | Folder | Login |
|---|---|---|---|
| 1 | Peers | `peers/` | public |
| 2 | Company report | `company/` | yes |
| 3 | Market conditions | `market/` | public |
| 4 | Sources | `sources/` | public |
| 5 | Search | `search/` | yes |
| 6 | Assistant | `assistant/` | yes |
| 7 | Saved analyses | `saved/` | yes |
| 8 | Documentation | `docs/` | public |
| 9 | Accounts | `auth/` | — |
| 10 | Cover page | `cover/` | public |

Mobile (`mobile/src/features/`, React Native, ADR-0003) keeps the same
eight Step 11 screens against the same backend and the same validated
results (FR-15):

| # | Screen | Folder | Login | Main API calls |
|---|---|---|---|---|
| 1 | Cover page | `cover/` | public | none |
| 2 | Documentation | `docs/` | public | none (content from i18n, sourced from repo docs) |
| 3 | Company search | `search/` | yes | `GET /api/v1/acquisition/companies/search?q=` |
| 4 | Analysis dashboard | `analysis/` | yes | `GET /api/v1/analysis/companies/{id}`, `GET /api/v1/risk/companies/{id}`, `GET /api/v1/peers/companies/{id}`, `GET /api/v1/peers/companies/{id}/suggestions`, `GET /api/v1/evidence/companies/{id}` (report, for `chart_series` + data quality) |
| 5 | Report view | `evidence/` | yes | `GET /api/v1/evidence/companies/{id}` |
| 6 | Evidence view | `evidence/` | yes | `GET /api/v1/evidence/companies/{id}/reports/{report_id}/figures/{figure_id}` |
| 7 | Assistant | `assistant/` | yes | `POST /api/v1/assistant/companies/{id}/ask`, `POST /api/v1/assistant/companies/{id}/voice`, `GET /api/v1/assistant/history`, `GET /api/v1/assistant/history/{entry_id}` |
| 8 | Account | `auth/` | — | web: existing `AuthWorkspace`; mobile: sign-in screen only |

Navigation is view state in `App` (no router dependency). The default view
is the cover page (public). The analysis dashboard also carries the "explain
report" / "explain finding" actions (`POST /api/v1/explain/...`) showing the
verified text with its notice.

### Cover page (FR-20, D5)

Public, no login. What the system does; how it works (pipeline: data,
validation, metrics, risk and peers, evidence, verified explanation); what
it does not do (no buy/sell/hold advice, no price prediction, no trading,
no personalised advice); the educational notice; that deep analysis needs a
free account (sign in / register). In English and
Urdu with the language switch. (Step 11 wording; the v3 cover no longer
shows project information — the 'Project' section was removed 2026-12-09,
so the v3 cover shows only what the system does, how it works, its limits
and the login call to action.)

### Documentation section (FR-21, D6)

Web + mobile, open to everyone with no login, in English and Urdu. Content
comes from the repo docs, never invented:

- Formula catalogue: all 26 formulas from `docs/04-specs/formulas.md` —
  name, what it measures in plain words, the formula, what each input means
  and where it comes from, the source reference, one worked example
  labelled illustrative.
- Risk rules: all 8 rules from `docs/04-specs/risk-rules.md` — what it
  checks, its test, its threshold (config value, provisional where the SRS
  gives no number), its source. RULE-001–RULE-005 thresholds are
  provisional; RULE-006–RULE-008 have no threshold (direction check).
- How the system works (pipeline step by step), what peer comparison shows
  (median and range, no ranking, no best company), the limits (educational
  tool, no advice, no prediction, no trading), and references.

### Analysis dashboard

Loads metrics, findings, peers, suggestions and the report in parallel
(`Promise.all`) with per-section error state (fault isolation — one dead
section never kills the screen). Sections: metrics table (value, period,
direction, evidence link per row), trends from the report's `chart_series`,
risk findings (with "Explain this finding"), peer comparison table (median
and range only, never ranking), suggested peers, data quality ("Provenance
complete"), "Explain this report".

### Report view

The M6 `CompanyReport` in fixed order: metrics + trends, findings, peer
comparison, data-quality information. Every figure carries a "View evidence"
button (figure ids `metric:{id}:{period}`, `finding:{rule}`,
`peer:{id}`).

### Evidence view

The full `Evidence` record for one figure: source, filing or field,
formula, inputs, result, version, output label (system-calculated /
provider / rule / LLM, mapped from `output_label`).

### Assistant

Ask + verified answer with claims + cited evidence + the educational
notice, and history filtered to the company. Reuses the M7 explain panel
for "explain report" / "explain finding". Voice lives on its own screen,
opened from the assistant.

### Voice screens (FR-16, D7)

Wired to the M8 voice endpoints; the spoken answer shown is the API's
verified text. Controls: record/stop, play answer, transcript shown.

- Web: record with `MediaRecorder` (browser API, no new dependency) →
  base64 audio → `POST /assistant/companies/{id}/voice` → transcript (from
  `GET /assistant/history/{history_id}`) and the verified answer text
  (`answer.answer_text`, `speak_text` when present). "Read answer aloud"
  uses `speechSynthesis` when available, else shows the spoken text.
  `audio_base64` from the fake adapter is null, so no audio bytes are
  played until a real provider is chosen. If `MediaRecorder` is unavailable,
  the screen says so with a reason (fail closed).
- Mobile: typed question with `speak_answer: true` and the spoken text
  shown. Recording needs a native recording library, which is not chosen
  (D55) — the record control states that recording is not available in this
  build, with the reason, and the typed + spoken-answer path still works.
  There is also no native audio playback on mobile; its Play button shows
  the not-available-speech message (D55).

### Account

Web reuses the existing `AuthWorkspace` (sign in, register, reset password,
verify email, profile, change password, sign out, delete account). Mobile
is sign-in only for now (D56): register / reset / verify / profile stay
web-only.

## API clients

- Web (v3): `frontend/src/api/client.ts` — one client module for all calls
  (`ApiError`, `requestJson`, one fetcher per endpoint; relative `/api/...`
  paths, Vite proxy in dev). The Step 11 web client
  (`frontend/src/api/apiClient.ts`) is replaced by it.
- Mobile: `mobile/src/api/apiClient.ts` — the same fetchers, absolute URLs
  via exported `API_BASE_URL` (`http://127.0.0.1:8000` dev default, a
  placeholder for the emulator; production value `TODO(supervisor)`, D58).
  Mobile auth client `mobile/src/features/auth/authClient.ts`:
  `fetchCurrentUser()` (`GET /api/v1/auth/me`, 401 → null) and
  `loginAccount({email, password})` (`POST /api/v1/auth/login`), both with
  `credentials: "include"` like the web client.

No endpoint changes in this step, so `make openapi types` was not needed.
All calls are typed through `packages/api-types/src/generated.ts` (never
hand-edited).

## Numbers as returned (R-03)

Every number shown is the API's number, displayed as returned, with its
citation (metric, period, formula, source) where the backend provides one.
The UI never recomputes or re-rounds a value. A screen with no data shows
"not available" with a reason, never a guessed number (fail closed).

## Charts (D2)

Trends are drawn from M6's `chart_series` (periods + values + labels). No
charting library is chosen (ADR-0012 OPEN, B8 stays open): plain SVG on
web, plain views (bars) on mobile, no new dependency. A period with a null
value is a gap, never an interpolated point.

## Language and RTL (FR-17, D3)

- The switch lives in the app header on every screen (web:
  `document.dir` + `document.lang`; mobile: `I18nManager.forceRTL` +
  restart notice).
- All new strings are in `packages/i18n/src/en.json` and `ur.json` under
  keys `analysis`, `app`, `assistant`, `auth`, `common`, `cover`, `docs`,
  `evidence`, `gate`, `nav`, `report`, `search`, `voice`. The en/ur
  key-equality test keeps passing. No hard-coded user-facing strings.
- Numbers, tickers, formulas and source names stay unchanged in both
  languages. Metric names shown in tables come from the API
  (`MetricResult.name`) and are shown as returned, in English, in both
  languages.
- The documentation catalogue (26 formulas, 8 risk rules) lives in the
  i18n bundles as structured arrays (`docs.formulas`, `docs.riskRules`) so
  web and mobile share one source. Names, formulas, source references and
  worked examples stay in English in both languages; the plain-words
  description and input text are translated into Urdu. The Urdu wording is
  drafted in this step and marked `TODO(supervisor)` (D57).

## Icons (FR-18, D4)

Neutral finance/navigation icons only, drawn as inline SVG on web and as
plain views on mobile. Allowed names: `chart`, `table`, `document`,
`search`, `home` (cover), `book` (documentation), `user` (account),
`back` (arrow), `microphone` (voice input), `play` (read answer aloud),
`stop` (stop recording). Banned and never used: robot, sparkle,
magic-wand, brain, AI-badge, any emoji used as an icon. Proven by
`Icon.test` / audit tests that scan the icon source and the new screen
sources for banned names and emoji. (Icon component comments must not
contain the banned words literally, or the audit scan flags the file
itself.)

## Login gate (FR-19.9, FR-20.2, R-12)

Deep analysis (search, analysis, report, evidence, assistant, voice,
history) requires login. A signed-out visitor who opens a gated view is
shown the gate ("Sign in required — Deep analysis needs a login. Sign in or
create an account to continue.") and sent to the account view. The cover
page and the documentation section need no login.

Found during this step, `TODO(supervisor)` (D54): the analysis / risk /
peers / evidence / explain read endpoints do NOT require login on the
backend — only the M8 assistant endpoints and history do. FR-19.9 says
login is required for deep analysis. This step enforces the gate in the UI;
whether the backend must also require login on those read endpoints is an
open decision.

## Educational notice (FR-14, R-10)

Report and assistant screens show the notice from the shared translatable
string `app.educationalNotice` (en + ur, owned by M7).

## Wireframes (R-11, D8)

`specs/m9-interface/wireframes.md` + screenshots under
`specs/m9-interface/wireframes/` (`00-gate.png` … `09-voice.png`), drawn
from the built screens, never invented. Web shots are the real built app
(production bundle, headless Chromium, fetch stubbed to TEST fixtures).
Mobile wireframes are text transcriptions of the rendered DOM of the mobile
component tests — no device screenshots exist for mobile.

## Tests

- Web: `apiClient.test.ts` (13), `Icon.test` (audit), `TrendChart.test`
  (2), search / analysis / report / evidence / assistant / voice / cover /
  docs screen tests, `App.test.tsx` (7, incl. gate, signed-in search →
  select → analysis, Urdu RTL, docs navigation).
- Mobile: `apiClient.test.ts` (13), `Icon.test` (audit), `TrendChart.test`
  (2), the same screen tests, `App.test.tsx` (5), `LoginScreen.test.tsx`
  (2).
- Fixtures are clearly synthetic ("TEST"); no test calls the internet or a
  real LLM or speech service.

## Decisions (handover list D45–D58)

D45 scope, D46 screen list, D47 charts, D48 language + RTL, D49 icons,
D50 cover page, D51 documentation, D52 voice screens, D53 wireframes
(spec D0–D8); D54 backend login on read endpoints, D55 mobile voice
recording/playback library, D56 mobile register/reset/verify/profile
web-only, D57 Urdu documentation wording, D58 mobile API base URL. All
recorded in `docs/06-management/pending-decisions.md` §12 and in section D
of the handover decisions list. Roadmap items B6 (FR-20 approval + build
order) and B7 (React Native confirmation) stay open.

## Open items

- `docker compose up` still never run (no Docker on this VM) — needs the
  Mac.
- D54–D58 (above) are `TODO(supervisor)` for the end of the project.
- Bug found while rendering the wireframes and fixed in this step: web and
  mobile `App` passed `onSelectCompany` to `SearchScreen`, which expects
  `onSelect` — selecting a company from search did nothing (web) / crashed
  (mobile). Fixed with a regression test (signed-in search → select →
  analysis heading).
