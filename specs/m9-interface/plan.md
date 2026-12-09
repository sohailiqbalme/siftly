# Plan: Web and mobile interface
Module: M9   Step: 11   Status: specified (2026-12-09)

## Approach
Follow the spec in `specs/m9-interface/spec.md`: implement one task at a time
with tests first or together, `make check` green after each task, one commit
per task (`feat(m9): …` / `docs(m9): …`). No new backend work, no new
migration, no new dependency. Web first (search → analysis → report →
evidence → assistant → voice → cover → docs), then the same screens on
mobile, then App wiring, then wireframes and docs. Render every new screen
with the real app before reporting it done (see the
`verify_visible_ui_controls` skill).

## Files and modules touched

- `specs/m9-interface/` — spec.md, plan.md, tasks.md, wireframes.md.
- `packages/i18n/src/en.json`, `ur.json` — all new strings (nav, search,
  analysis, report, evidence, assistant, voice, cover, docs incl. the 26
  formulas + 8 risk rules as structured arrays).
- `frontend/src/api/apiClient.ts` (+ test) — one shared typed client for all
  M9 screens: `ApiError`, `requestJson`, and one fetcher per endpoint used
  (search, metrics, risk, peers, suggestions, report, figure evidence,
  explain report/finding, assistant ask/voice/history/history-entry). Reuses
  the `AuthApiError` shape pattern from `features/auth/authClient.ts`.
- `mobile/src/api/apiClient.ts` (+ test) — same client, absolute base URL
  (`API_BASE_URL`, dev default `http://127.0.0.1:8000`, `TODO(supervisor)`
  for the production value).
- `frontend/src/features/{search,analysis,evidence,assistant,cover,docs}/`
  and `frontend/src/components/Icon.tsx` — web screens + shared icon set.
- `mobile/src/features/{search,analysis,evidence,assistant,cover,docs,auth}/`
  and `mobile/src/components/Icon.tsx` — mobile screens + shared icon set.
- `frontend/src/App.tsx`, `mobile/App.tsx` — header nav, view state, login
  gate, language switch. `frontend/src/features/auth/AuthWorkspace.tsx` —
  optional `onUserChange` callback so App learns the session.
- `docs/04-specs/interface.md` — interface companion doc; `docs/01-requirements/rtm.md`,
  `STATUS.md`, `CHANGELOG.md`, `docs/06-management/pending-decisions.md` (§12),
  handover `DECISIONS-FOR-END-OF-PROJECT.md` (section D, D45–D58).

## Data and contracts
No new contracts. Screens use the generated types from
`packages/api-types/src/generated.ts` (`Company`, `MetricResult`,
`ChartSeries`, `RiskFinding`, `PeerComparison`, `PeerMetricComparison`,
`CompanyReport`, `Evidence`, `VerifiedExplanation`, `AssistantAnswer`,
`AssistantHistoryEntry`). `make openapi types` is not needed: no endpoint
changes. Numbers are displayed as the API returns them, as strings; chart
geometry parses them for position only and labels show the original strings.

## Errors and edge cases
- Backend unavailable / fetch throws → "not available" panel with the
  reason (fail closed, FR-24 shape: bilingual message + request id where the
  API gave one). No stack trace, no blank screen.
- No run yet for a company (404 on latest metrics / risk / peers / report) →
  "not available" with the reason from the API; the other sections still
  render from what loaded.
- Metric status `not_applicable` / `insufficient_data` → show the status and
  its reason, never a number.
- `chart_series` value null → gap in the line (web: break the polyline into
  segments; mobile: empty slot in the bar chart). All values null → "no
  chart data" note, never a flat line.
- Search with no results → empty state with a clear message.
- Voice: no `MediaRecorder` (web) → record control says recording is not
  available, with the reason. Fake adapter returns `audio_base64: null` →
  no audio element; "read aloud" uses `speechSynthesis` when present, else
  shows the spoken text. Mobile record control states recording is not
  available in this build (D55).
- 401 from an assistant endpoint → the login gate message (session ended).
- Language switch mid-screen → every string re-renders in the new language;
  `document.dir` / `I18nManager` direction updates with it.

## Test strategy (unit, golden, invariant)
- Vitest + Testing Library (the stack's tools; no new E2E framework,
  ADR-0012 stays open). `fetch` is mocked per test (`vi.spyOn(globalThis,
  "fetch")`), following `authClient.test.ts`. Fixtures are clearly synthetic
  ("TEST" company names, synthetic ids); no test calls the internet, a real
  LLM or a real speech service.
- One test file per component/client: client tests (success, 401, 404, bad
  JSON, network error); chart tests (points from `chart_series`, null = gap,
  all-null = no chart); screen tests (renders API data, empty states, error
  states, notice shown, login gate, language switch + RTL); icon audit tests
  (allowed set only, banned names/emoji absent from the new sources);
  docs tests (26 formulas + 8 rules render, in EN and UR).
- Existing suites stay green: backend pytest 504, frontend 21, mobile 1
  (App tests are updated only where the default view intentionally changes:
  the cover page is now the landing view; the sign-in view is reached from
  the Account navigation).

## Risks
- Urdu wording of the 26 formula + 8 rule descriptions is drafted by the
  engineer — recorded as `TODO(supervisor)` (D57), not presented as final.
- The UI login gate is client-side; the backend read endpoints do not require
  login (found during this step, D54) — recorded, not silently fixed here
  (backend change is out of scope for this step).
- Mobile voice recording has no library — the control fails closed with a
  reason (D55), not a fake recorder.
- Rendering check needs a running app: the Vite dev server + a local backend
  with synthetic TEST data, screenshotted with a headless browser if one is
  available on the VM; otherwise the component tests plus a served-app DOM
  check. Never report a screen done that was never rendered.
