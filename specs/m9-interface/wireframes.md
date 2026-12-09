# Step 11 (M9 Interface) — Wireframes

Drawn FROM the built screens, never invented. Web wireframes are screenshots
of the real built web app (production bundle, rendered in headless Chromium
with `window.fetch` stubbed to deterministic TEST fixtures — see §"How the
web screenshots were taken"). Mobile wireframes are text transcriptions of
the real rendered DOM of the mobile component tests (React Native mock
renders real HTML in jsdom); no device screenshots exist for mobile, because
React Native cannot run in a browser on this VM.

Fixtures used in every shot (clearly synthetic, "TEST"): company
`test-company-1` "TEST Company", sector "TEST sector", market "TEST"; peer
`test-company-2` "TEST Peer"; evidence source "TEST filing", filing
"TEST-10K", formula "Gross profit / Revenue", inputs revenue 1000, result
`0.400000`; metric gross_margin `0.400000` period `2025-12-31`, altman_z_score
insufficient data ("TEST reason: no data for this period."); finding RULE-001
"Liquidity risk", triggered; peer gross_margin median `0.350000`, min
`0.200000`, max `0.500000`, above median, comparable; report `r-1` with
chart_series gross_margin 2024 `0.350000` / 2025 `0.400000`; explanation
"TEST explanation with no numbers.", claim "TEST claim.", mode
`deterministic_fallback`; history entry `h-1` "TEST earlier question";
assistant speak text "TEST speak text.". Signed-in user: Sohail Iqbal,
sohail@example.com.

## How the web screenshots were taken

- App built with `npx vite build` (single bundle) and inlined into one
  self-contained HTML page (`file://`), with `window.fetch` stubbed before
  the bundle runs. No loopback: the Hatch Chromium on this VM blocks
  loopback navigation, and stock Chrome segfaults here.
- Headless Hatch Chromium 158, viewport 1280x900, full-page screenshots.
- Flow: gate run signed out (click Search → gate); signed-in run:
  Cover → Documentation → Account → Search (type "TEST", submit, results) →
  "Open analysis" → "Company report" → first "View evidence" → Back →
  Back → "Assistant" (type a question, Ask) → "Voice".

## Web

All web screens share the same header: title "Investment Analysis",
subtitle "Evidence-grounded fundamental analysis for companies in any
market.", language button "Switch to Urdu", nav buttons Cover /
Documentation / Search / Account (with home, book, search, user icons).
Signed-in views add the educational notice where the screen shows analysis
results. The layout is a single centred column; no sidebar.

### 00-gate.png — login gate (signed out, Search clicked)

- Alert line: "Sign in required — Deep analysis needs a login. Sign in or
  create an account to continue."
- Notice: "Educational decision-support tool only — not regulated
  investment advice."
- Account view below the gate: tabs "Sign in / Register / Reset password /
  Verify email"; "Sign in" heading, Email + Password fields, "Sign in"
  button.
- Rule (FR-19.9, D5): deep analysis is behind login; cover and
  documentation stay public.

### 01-cover.png — cover page (public, default view)

- Heading "Investment Analysis" + subtitle (same as header).
- Sections in order: "Project" (IIUI BSCS Final Year Project F-23-020 —
  AI-Based Investment Analysis and Decision Support System. Team: Sohail
  Iqbal, Umar Hassan, Farhan Abid, Ubaid Azam. Supervisor: Dr. Jibran Mir.),
  "What it does", "How it works" (6 numbered steps: data → validation →
  metrics (26 formulas) → risk and peers (8 risk rules, median and range
  only) → evidence → explanation), "What it does not do" (no buy/sell/hold
  advice, no price prediction, no trading, no personalised advice),
  educational notice, "Deep analysis needs an account" ("The cover page and
  the documentation are open to everyone. To search companies and view
  analysis, reports and the assistant, sign in or create a free account.")
  with a "Sign in required" button.

### 02-docs.png — documentation (public)

- Heading "Documentation" + intro ("How this system works, the full
  formula catalogue, and the risk rules. Everything here matches the code
  exactly.").
- "How the system works" (same 6 steps as the cover).
- "Formula catalogue": all 26 formulas as articles, each with What it
  measures / Formula / Inputs / Source / Example (worked example with
  illustrative numbers, marked "Illustrative numbers, not a real company.").
  Order: revenue_growth, net_income_growth, gross_margin,
  operating_margin, net_margin, return_on_equity, return_on_assets,
  return_on_invested_capital, current_ratio, quick_ratio, debt_to_equity,
  debt_to_assets, interest_coverage, operating_cash_flow, free_cash_flow,
  free_cash_flow_margin, asset_turnover, inventory_turnover,
  receivables_turnover, price_to_earnings, price_to_book, ev_ebitda,
  dividend_yield, piotroski_f_score, altman_z_score, sloan_accrual_ratio.
- "Risk rules": all 8 rules (RULE-001–RULE-008) as articles, each with What
  it checks / Test / Threshold / Source. RULE-001–RULE-005 threshold
  "Config value, provisional — confirm with supervisor."; RULE-006–RULE-008
  "No threshold. The test is a direction check."
- "Limits" + educational notice + "References" ([3] SEC beginners' guide
  to financial statements, [4] Altman (1968), [25] Graham and Dodd,
  Security Analysis (1934), [5] Piotroski (2000), [4] Sloan (1996)).

### 03-account.png — account (signed in)

- "Your profile": Email: sohail@example.com (Email not verified), Role:
  User, Full name field (Sohail Iqbal), Bio field, Preferred language
  (English), "Save profile" button.
- "Change password": Current password, New password, "Minimum 8
  characters", "Update password" button.
- "Sign out" button.
- "Delete account": "I confirm deleting my account permanently" checkbox,
  "Delete account" button.

### 04-search.png — company search (login)

- Heading "Search companies" (search icon). Label "Company name or ticker",
  input with "TEST" typed, "Search" button.
- "Results" list: "TEST Company — TEST sector (TEST)" with "Open analysis"
  button; "TEST Peer — TEST sector (TEST)" with "Open analysis" button.

### 05-analysis.png — analysis dashboard (login)

- Heading "TEST Company — TEST sector (TEST)"; buttons "Company report"
  and "Assistant".
- "Metrics" table: columns Metrics / Value / Period / Direction /
  Evidence. Rows: Gross margin `0.400000` / `2025-12-31` / — / "TEST
  filing — Gross profit / Revenue" + "View evidence"; Altman Z-Score
  "Insufficient data — TEST reason: no data for this period." /
  `2025-12-31` / — / same evidence + "View evidence".
- "Trends": "Gross margin" plain-SVG line chart, points 2024 `0.350000`
  and 2025 `0.400000` (null periods would be gaps, never interpolated).
- "Risk findings": "Liquidity risk — Risk finding (Triggered)", "TEST
  reason: current ratio below threshold.", evidence + "View evidence" and
  "Explain this finding" buttons.
- "Peer comparison" table: columns Metrics / Peer comparison / Peer median
  / Peer minimum / Peer maximum. Gross margin: "Comparable — Above median"
  / `0.350000` / `0.200000` / `0.500000`. Median and range only, no
  ranking.
- "Suggested peers": "TEST Peer — TEST sector".
- "Data quality": "Provenance complete". "Explain this report" button.

### 06-report.png — company report (login)

- "Back" button. Heading "Company report — TEST Company". Educational
  notice.
- Sections in fixed order: "Metrics and trends" (same metrics table +
  Gross margin trend chart as the dashboard), "Findings" (Liquidity risk,
  same as the dashboard), "Peer comparison" (same median/min/max table),
  "Data quality" ("Provenance complete").
- Every figure carries a "View evidence" button (figure ids
  `metric:{id}:{period}`, `finding:{rule}`, `peer:{id}`).

### 07-evidence.png — figure evidence (login)

- "Back" button. Heading "Figure evidence". Subtitle "TEST Company —
  metric:gross_margin:2025-12-31".
- Fields in order: Source "TEST filing"; Filing or field "TEST-10K";
  Formula "Gross profit / Revenue"; Inputs "revenue: 1000"; Result
  `0.400000`; Version "1.0.0"; Output label "System-calculated value".

### 08-assistant.png — assistant (login)

- "Back" + "Voice" buttons. Heading "Assistant — TEST Company".
  Educational notice.
- "Your question" input ("What is the gross margin?" typed), "Ask" button.
- "Explanation": "TEST explanation with no numbers."; claims list "TEST
  claim."; "Cited evidence": "TEST filing — TEST-10K — 0.400000";
  educational notice repeated under the answer.
- "Your history": "TEST earlier question — Typed" + "TEST explanation with
  no numbers."

### 09-voice.png — voice panel (login, web)

- "Back" button. Heading "Voice — TEST Company". Educational notice.
- "Record question" button (microphone icon). Recording uses the browser
  MediaRecorder; the spoken answer is shown as the API's verified text,
  read aloud via speechSynthesis when available. Transcript comes from the
  history entry. Not-available states are shown when the browser has no
  recording or speech support.

## Mobile (text wireframes, transcribed from the rendered test DOM)

The mobile app mirrors the web app: same header (title, subtitle, language
switch with RTL restart notice, nav Cover / Documentation / Search /
Account), same gate (signed-out Search → "Sign in required" alert + sign-in
screen), same screens in the same order, same TEST fixtures. Differences:
sign-in only (register / reset / verify / profile stay web-only for now,
D56); voice recording is not available in this build (D55 — no native
recording library chosen; the record control states that, with the reason);
voice playback is not available on the device (Play shows
"Reading aloud is not available on this device."); trend charts are bars
rendered with plain views, null periods are empty gap slots.

- Cover: title "Investment Analysis", subtitle, "IIUI BSCS Final Year
  Project F-23-020", team "Sohail Iqbal, Umar Hassan, Farhan Abid, Ubaid
  Azam", "How it works", "26 formulas are calculated", "8 risk rules run",
  "gives no buy, sell or hold advice", educational notice, "sign in or
  create a free account", "Sign in required" button.
- Documentation: "Documentation" heading, 26 formulas + 8 risk rules as
  articles (same content as web), how-it-works, limits, references.
- Account (signed in): profile line "Your profile — Sohail Iqbal
  (sohail@example.com)"; otherwise the sign-in screen (Email + Password,
  "Sign in" button, API error shown on failure).
- Search: heading, query input, "Search" button; results "TEST Company —
  TEST sector (TEST)" with "Open analysis TEST Company" button; empty
  states "No companies found." / "No company matches."
- Analysis: heading "TEST Company — TEST sector (TEST)"; metrics table
  (Gross margin `0.400000`, Altman Z-Score "Insufficient data — TEST
  reason: no data for this period."); trend bars; "Liquidity risk"
  finding; peer median/min/max; "Provenance complete"; "Explain this
  report" button → "TEST explanation with no numbers." + educational
  notice; empty state "No metrics stored yet."
- Report: heading "Company report — TEST Company"; educational notice;
  metrics + trends, findings ("Liquidity risk"), peers, data quality;
  empty state "No report stored yet."
- Evidence: heading "Figure evidence"; fields "TEST filing", "TEST-10K",
  "Gross profit / Revenue", "revenue: 1000", "gross_profit: 400",
  `0.400000`, "System-calculated value"; empty state "Figure not in
  report."
- Assistant: question input, "Ask" button; answer "TEST answer with no
  numbers.", claim "TEST claim.", cited "TEST filing"; history "TEST
  earlier question"; empty state "No questions yet."; error "Company not
  found."
- Voice: "Voice recording is not available in this build yet."; typed
  question + "Ask" → spoken answer "TEST spoken answer with no numbers.",
  speak text "TEST speak text.", transcript "TEST transcript of the typed
  question"; "Read answer aloud" → "Reading aloud is not available on this
  device."
