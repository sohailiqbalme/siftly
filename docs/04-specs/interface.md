---
id: DOC-INTERFACE-SPEC
title: Interface (M9) — web and mobile screens
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-11
---

# Interface (M9) — web and mobile screens

Module: M9. Step 11, 2026-12-09. Objective O8. Covers FR-15, FR-17, FR-18,
FR-20, FR-21 as worded in `docs/01-requirements/srs.md`, plus the screen
rendering of FR-14 (notice), FR-16 (voice screens) and the FR-19.9 login
gate. FR-1, FR-3, FR-9, FR-10 are backend features the screens display, not
new work. No endpoint changes in this step, no new migration.

Scope note (2026-12-11): the web UI is now the v6 rebuild —
`specs/frontend-v6/spec.md`, sage/cream/serif, superseding the v3 look
(decision D84; standing rules kept: no sample data, no FYP identity in
the product UI, macro named BLS/BEA/Treasury, no-source sections
"Not available" naming the missing source). Mobile is aligned to v6
tokens/theme with mirrored screens; full parity is phase two (D90).
This document records the v6 screens at the top and keeps the Step 11
design below as history where it still describes mobile behaviour.

## Screens

Web (v6, `frontend/src/features/`, `specs/frontend-v6/spec.md`).
Hash routing (`#/company/<TICKER>` for a company); landing and auth
views have no sidebar, app views sit in the forest sidebar shell with
ticker tape, topbar, command palette and footer; bottom navigation
(Market · Peers · Companies · Assistant · More) at ≤700px:

| Screen | Folder | Login |
|---|---|---|
| Landing | `landing/` | public |
| Market | `market/` | public |
| Peers | `peers/` | public |
| Companies | `companies/` | public |
| Company (tabs: overview/financials/peers/valuation/ownership/filings/evidence) | `company/` | yes |
| Assistant | `assistant/` | yes |
| Saved analyses | `saved/` | yes (fails closed, D67) |
| Search | `search/` | yes |
| Learn (14 lessons + glossary) | `learn/` | public |
| Documentation | `docs/` | public |
| Sources | `sources/` | public |
| About | `about/` | public |
| Legal (privacy/terms/disclosures) | `legal/` | public (drafts, D86) |
| Auth split screen (login/register/verify/forgot/reset/check-email) | `auth/` | — |
| Onboarding | `onboarding/` | yes (device state only, D87) |
| Settings / delete account | `settings/` | yes |
| Admin | `admin/` | admin |
| 404 / 500 / maintenance | `system/` | public |
| Shell (sidebar/topbar/tape/palette/footer) | `shell/` | — |

Sections with no real backend source render "Not available" naming
the missing source + Retry: market index/sector/breadth/risk/earnings
and prices/ranges (B2). Macro is built (Treasury/BLS keyless, BEA free
key) and its Sources card reads Partially live until the BEA key is
configured; source-card status comes from `GET /health` configured
booleans (never key values).
fair value + area scores (D69), 13F/insiders/analysts (no source),
saved list (D67). Watchlist, onboarding picks, Learn progress, theme
and language are device-state only (D87); notifications show
not-available. Legal drafts await team/supervisor review (D86).

Mobile (`mobile/src/features/`, React Native, ADR-0003) is aligned to
the v6 tokens/theme (copied values, platform font fallbacks — D92)
with forest bottom tabs (Market · Peers · Company · Assistant · More),
a slim tape of real reported figures, and mirrored Market, Peers,
Company, Assistant, More, Saved, Learn (titles/aims), Sources, Legal
and Settings screens against the same backend (FR-15). Full parity
remainder is listed in D90. The Step 11 mobile screen table below is
kept as history:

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

- Web (v6, as v3): `frontend/src/api/client.ts` — one client module for all calls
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

- Web v6 (2026-12-11): frontend 258 tests, Playwright smoke 11
  (`frontend/e2e/smoke.spec.ts`, hermetic mocks: landing, login gate,
  peers, company + valuation/evidence tabs, assistant,
  login→onboarding, register→check-email, legal privacy, 360px bottom
  bar, API-failure retry). Mobile 66 tests. Backend 762.
  `make check` exit 0; production build passes.
- Web (Step 11, history): `apiClient.test.ts` (13), `Icon.test` (audit), `TrendChart.test`
  (2), search / analysis / report / evidence / assistant / voice / cover /
  docs screen tests, `App.test.tsx` (7, incl. gate, signed-in search →
  select → analysis, Urdu RTL, docs navigation).
- Mobile: `apiClient.test.ts` (13), `Icon.test` (audit), `TrendChart.test`
  (2), the same screen tests, `App.test.tsx` (5), `LoginScreen.test.tsx`
  (2).
- Fixtures are clearly synthetic ("TEST"); no test calls the internet or a
  real LLM or speech service.

## Decisions (handover list D45–D58, v6 D84–D92)

Frontend v6: D84 v6 supersedes v3 with standing rules kept (Sohail's
ruling), D85 new-scope surfaces + backend gaps, D86 legal drafts /
contact channel / history-delete wording, D87 device-state only, D88
delete-account password re-entry, D89 verify-email session/resend,
D90 mobile parity phase two, D91 reference image missing, D92 mobile
fonts/tokens copies. Recorded in
`docs/06-management/pending-decisions.md` §20 and both handover lists.

D45 scope, D46 screen list, D47 charts, D48 language + RTL, D49 icons,
D50 cover page, D51 documentation, D52 voice screens, D53 wireframes
(spec D0–D8); D54 backend login on read endpoints, D55 mobile voice
recording/playback library, D56 mobile register/reset/verify/profile
web-only, D57 Urdu documentation wording, D58 mobile API base URL. All
recorded in `docs/06-management/pending-decisions.md` §12 and in section D
of the handover decisions list. Roadmap items B6 (FR-20 approval + build
order) and B7 (React Native confirmation) stay open.

## Open items

- Mobile parity phase two (D90), reference image side-by-side test
  (D91), legal draft review (D86).
- `docker compose up` still never run (no Docker on this VM) — needs the
  Mac.
- D54–D58 (above) are `TODO(supervisor)` for the end of the project.
- Bug found while rendering the wireframes and fixed in this step: web and
  mobile `App` passed `onSelectCompany` to `SearchScreen`, which expects
  `onSelect` — selecting a company from search did nothing (web) / crashed
  (mobile). Fixed with a regression test (signed-in search → select →
  analysis heading).
