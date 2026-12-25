# FE-02 evidence — user-facing copy + accessibility audit (production frontend)

- Date: 2026-12-25. Scope: `frontend/src` excluding `features/demo195` (being removed),
  plus `packages/i18n/src/{en,ur}.json` and `packages/shared/src/i18n/initI18n.ts`.
  Read-only audit; no source edits. Worktree had parallel uncommitted changes during
  the audit, so line numbers are as observed at audit time.
- Method: pattern scans (internal codes, HTTP codes, demo/sample, advice wording,
  AI-icon names, nullish strings, developer jargon, hardcoded JSX/aria text),
  rendered-vs-comment/test classification by reading each hit, i18n structural diff,
  static `t("…")` key cross-check, heading/landmark/aria inventory, WCAG contrast
  computation from `frontend/src/theme/tokens.ts`, touch-target scan of `index.css`.
  Not a substitute for screen-reader or zoom/reflow testing on a running build.

## Headline result

No `FE-02`, `RM-0*`, `AUD-*`, `DEV-*`, `SYS-*`, `FUT-*`, or M3/M7/M8 module names in
rendered strings (all hits are code comments or SVG path data). No demo/sample/mock
wording rendered. No AI-character icon (icon set is closed, `Icon.tsx:8-43`, all icons
`aria-hidden`, `Icon.tsx:248,261`). No buy/sell/hold recommendation wording — every
rendered occurrence is a refusal/limit statement (e.g. `en.json:224,487,1236,1264,1615`)
or the landing refusal example (`en.json:1248` "Should I buy it?" shown as the question
the assistant refuses). The real leaks are requirement/decision codes inside i18n copy,
developer jargon ("backend", "endpoint", "config value", "key needed"), untranslated
Urdu formula catalogue text, and two raw-error rendering paths.

## 1. Copy findings (rendered leaks only)

Severity: H = internal code/raw error reaches users; M = jargon or untranslated text
users must read; L = polish/consistency.

| # | Sev | Location | What users see | Recommended replacement |
|---|---|---|---|---|
| C1 | H | `packages/i18n/src/en.json:495,503,511,519,527,535,543` + same lines in `ur.json`; rendered `DocsScreen.tsx:160`, `LearnScreen.tsx:188` | Risk-rule source "FR-5; [25]." (×5), "FR-5; [4] Sloan (1996)." (×2) | "Source: [25]." / "[4] Sloan (1996)." — drop the requirement code, keep the citation. |
| C2 | H | `en.json:551-552`, `ur.json:551-552`; rendered Docs/Learn as above | "FR-5; FR-3." and "…a check in FR-3 fails for that input." | "Source: data-quality checks." / "A needed figure is missing, a filing is out of date, or a data-quality check fails for that figure." |
| C3 | H | `en.json:751` (`ur.json` equivalent); rendered via Sources cards (`SourcesScreen.tsx:89-104`) | "Headline tone labels — not approved (decision D81)." | "News headline tone — not available yet." |
| C4 | H | `en.json:1089,1093,1094`; `ur.json:1095,1099,1100`; rendered in company/saved not-available states | "…no fair-value model is approved (decision D69)", "…not defined in the backend (decision D69)", "…not stored by the backend (decision D67)" | "Not available yet — Siftly does not publish a fair-value estimate." / "Not available yet — Value, Quality and Growth scores are not published." / "Not available yet — saved analyses cannot be stored yet." |
| C5 | H | `frontend/src/api/client.ts:122-132` (`displayMessage`) | Backend `message`/`message_ur` is shown verbatim whenever present; an unknown error code with empty message renders the raw i18n key `apiErrors.<code>` (only 6 codes exist, `en.json:46-53`; i18next returns the key itself, no `defaultValue`). Any backend wording change or new code leaks straight to screen. | Map known codes to i18n copy first; use backend text only for an allow-list (rate-limit/lockout); fall back to a generic translated sentence, never the key. |
| C6 | H | `frontend/src/features/settings/SettingsScreen.tsx:75` | `err.message` rendered raw (bypasses `displayMessage`, so also untranslated in Urdu). | Use `err instanceof ApiError ? err.displayMessage(...) : t("auth.genericError")`, as `SavedScreen.tsx:84` already does. |
| C7 | M | `en.json:687,903,1179,1180,1299` + `ur.json:687,909,1185,1305` (اینڈ پوائنٹ/بیک اینڈ) | "no filings search endpoint is connected", "admin user list endpoint in the interface", "there is no preference endpoint yet, so nothing here pretends to sync" | "Not available yet — filing search is not available; open a company to see its filing references." / "Saved on this device only — choices do not sync to your account yet." Admin line can stay technical (admin-only) but drop "endpoint": "The admin user list is not connected yet." |
| C8 | M | `en.json:1085,1114,1190,1192,1193,1214,1317,1319`; `ur.json` بیک اینڈ ×10 | "once the backend stores them", "loaded from the backend", "Candidate companies from the backend", "A real company figure from the backend… Nothing here is staged", "The backend asks for explicit confirmation only…", "Audit records are kept by the backend" | "Saved analyses will appear here once saving is available." / "Companies could not be loaded. Please try again." / "Companies grouped by sector. Open one to see its verified figures." / "A real company figure, shown against its peers." / "Deleting asks for confirmation only; it does not re-check your password, so the confirmation below is the safeguard." / "A record of the deletion is kept." |
| C9 | M | `en.json:496,504,512,520,528,557,562,1501-1508,1627,1660`; `ur.json:496-562` (کنفیگ قدر) | "below its config value" (×5), "Config value, provisional — not final yet", "provisional config values" | "below the set limit" / "Set limit, not final yet — it may change." / "Some risk-rule limits are not final yet and may change." Keep the honesty, drop "config/provisional". |
| C10 | M | `en.json:661-662` (admin), `655-658,1190-1197,1215,1288-1290` | "Ingest a company by ticker", "Candidate companies" throughout companies/onboarding/landing stats | Admin: "Add a company by ticker" / button "Add". User-facing: "Companies" / "Available companies"; stat label "companies covered". "Candidate" reads as unfinished product. |
| C11 | M | `en.json:702-703,718-721,726-729,767-768,815,934,944,948,1095,1257,1266,1456,1551,1593,1623` | Ops state exposed: "Built — key needed", "Partially live — key needed for the rest", "free tier first… as backup", "only when a free key is configured", "must be configured with its key and a price record stored first" | Status chips: "Not available yet" / "Partly available". Body copy: name the provider only where disclosure matters (Sources/Legal — that part is good transparency), but remove key/free-tier/configuration state: "Price figures are not available for this company yet." / "Explanations are written by Google Gemini, with Groq as backup…" (keep the data-use disclosure sentences unchanged). |
| C12 | M | `en.json:765,1251,1650,857,898` | "One data adapter per market feeds the same engines", "The pipeline is deterministic", "Deterministic Risk Audit Rules", "from the stored report" | "Each market's data is read the same way: the same checks, formulas, risk rules and evidence apply." / "The same filing data always produces the same figures." / "Risk rules" (heading) / "Calculated figures by period. Each row opens its evidence." |
| C13 | M | `frontend/src/features/company/CompanyEvidenceModal.tsx:44-45,66-77` | Evidence modal renders backend `source`/`filingOrField` without `plainDisplayText` (every sibling screen applies it), and input keys raw with underscores swapped for spaces (`share price provider`), values raw, English-only in Urdu UI. Exactness is intended in the evidence trace, but field names are schema names, not labels. | Apply `plainDisplayText` to source/field; map known input keys to translated labels, unknown keys to "Not available" label style or sentence-case; keep exact values (that part is correct). |
| C14 | M | `frontend/src/components/plainText.ts:19-23` | Backend-prose guard strips only `MET-/RULE-/VAL-nnn`, `price_bars`, `TODO`. `FR-n`, `Dnn`, `FE/RM/AUD` codes or snake_case field names in summary/explanation/assistant prose would pass through. | Extend the strip list to `\b(?:FR|FE|RM|AUD|DEV|SYS|FUT)-\d+\b`, `\(decision D\d+\)`, and generic snake_case tokens outside the evidence trace. |
| C15 | L | `en.json:1201,1663`; rendered `SystemPages.tsx:42,60` | Giant "404" / "500" above plain titles. Conventional and paired with plain headings, but it is an HTTP code in UI text. | Optional: keep (recognisable) or replace with the LeafMark only. If kept, mark `aria-hidden` so screen readers don't announce "404" before the heading. |
| C16 | L | `frontend/src/components/ScreenStates.tsx:123-126` | Bare request ID in small print with no label (auth/system pages label it: `AuthWorkspace.tsx:153`, `SystemPages.tsx:66`). | Use the same labelled string: "Reference: {{id}}" — useful for support, meaningless bare. |
| C17 | L | Hardcoded rendered text: `LandingPage.tsx:257` "SEC EDGAR · 10-K / 10-Q", `LandingPage.tsx:300` "EN + اردو", `TickerTape.tsx:125` "SEC EDGAR", `App.tsx:515` "Ctrl/⌘ + K" | Proper nouns/shortcut — acceptable, but bypass i18n (Urdu users get Latin "SEC EDGAR" chip; consistent with sources copy). | Move to i18n keys for consistency; no wording change needed. |
| C18 | L | `en.json:686,1167` | "lesson content is being built from the formula catalogue", "Lessons are being built…" (placeholder-screen wording; verify these states are still reachable now lessons exist) | "Lessons are not available yet. The Documentation page explains every formula in plain words." Or remove if unreachable. |

Checked and clean: raw enum rendering (status/severity/tone/kind all go through i18n
maps, e.g. `SourcesScreen.tsx:96-104`, `CompanyFilingEventsSection.tsx:76,85`,
`MarketScreen.tsx:86-120` with unknown-value fallbacks); null/NaN/undefined never
rendered (`formatNumber.ts` returns "—" for non-finite, `client.ts:697,913-917` maps
to null → "Not available"); metric IDs `MET-001…026` never rendered outside evidence
(`metricGuide.ts:53-55` slug map + `plainDisplayText` fallback); advice-refusal
detection list `client.ts:808-818` is matching logic, not copy; analyst buy/hold/sell
counts type `types.ts:42-44` is not rendered as a recommendation. Internal codes in
comments/tests only: 44 comment hits (`client.ts`, company sections, `Icon.tsx:3`,
`ErrorBoundary.tsx:14`, etc.) — not user-facing, no action.

## 2. i18n EN/UR parity

- Structure is in perfect parity: 1,046 keys per bundle at object level, 1,514 string
  leaves each including arrays (26 formulas, 8 risk rules, 14 lessons, 8 source cards,
  legal sections 10/7/7 — all same lengths), zero missing keys either way, zero empty
  values, zero interpolation-placeholder mismatches.
- Static usage: 618 literal `t("…")` keys in production tsx; the only 4 not present
  verbatim are plural bases (`common.rateLimitedWait`, `common.retryIn`,
  `companies.resultsCount`, `search.resultsCount`) whose `_one/_other` forms exist in
  both bundles — correct. Dynamic keys are guarded (`metricSlug` null-checks,
  `i18n.exists` at `client.ts:550`, market unknown fallbacks) except C5's error-code key.
- Untranslated residue (M): in `ur.json`, all 26 `docs.formulas[]` entries keep English
  `name`, `formula`, `example`, and `source`, plus `docs.example` "Example",
  `docs.formula` "Formula", and `docs.referencesText` in full English. Rendered at
  `DocsScreen.tsx:119-137`, `LearnScreen.tsx:148-…`, `LandingPage.tsx:310-311` — an
  Urdu user reads English formula names and worked examples. `measures`/`inputs` are
  translated, so this looks like an unfinished pass, not a policy. Recommend translating
  name/example/labels; formula expressions can stay symbolic but their English words
  ("Revenue this period − …") should be Urdu or replaced with symbols.
- Identical EN=UR values that are fine: brand name, EN/اردو toggle labels, EV/EBITDA,
  404/500, the Urdu refusal line on the landing page (intentionally Urdu in both),
  ids/threshold enums (not rendered raw — `DocsScreen.tsx:152-156` maps them).
- Urdu jargon mirrors English: بیک اینڈ ×10, اینڈ پوائنٹ, کنفیگ قدر — fix together
  with C7–C9 so both bundles change in one pass.

## 3. Accessibility spot audit

### Passing / strong

- Landmarks + skip link: one `<main id="main-content" tabIndex={-1}>` per layout
  (`App.tsx:446,459,483`), skip link focuses main (`App.tsx:419-430`).
- Heading order: landing h1 → h2 sections → h3 cards (`LandingPage.tsx:134-398`, the
  two `finalHeading` h2s are conditional variants); company h1 in
  `CompanyHeader.tsx:47` then h2 sections / h3 items with no skips; assistant single
  h1 (`AssistantChatScreen.tsx:198/219` are exclusive branches) → h2 starters/history.
- Aria: 120 `aria-label` lines, zero hardcoded (all via `t()`); icon-only controls are
  labelled; decorative icons/`LeafMark` are `aria-hidden`; no `<img>` anywhere, so no
  alt-text gaps; charts have text alternatives naming every point
  (`CompanyChartSection.tsx:105-137`, `NumberLine.tsx:166-236` incl. labelled dot
  buttons and a data table); tabs use roving tabindex + `aria-selected`
  (`CompanyTabs.tsx:65`, `AuthWorkspace.tsx:193`); dialogs trap focus, Escape closes,
  focus returns to opener (`useDialogFocus.ts`, shortcuts sheet `App.tsx:149-190`);
  form inputs are label-wrapped or `htmlFor`-linked with `aria-invalid`/
  `aria-describedby` error wiring; `role="alert"` ×21 / `role="status"` ×56.
- Focus visible: global 2px outline + offset (`index.css:192-196`); on black surfaces
  the ring switches to gold (`index.css:203-208`) — computed 4.89:1 on black, 3.53:1
  on the lightest sidebar panel, both ≥3:1 non-text minimum. Reduced-motion block
  present (`index.css:2130-2145`) including stopping the ticker tape.
- Contrast (computed from tokens, both themes): text/background 17.6:1 light /
  18.2:1 dark; muted text 7.9–10.0:1 on bg/panel/soft-fill/beige; sidebar muted
  8.1:1; tape red/green on black 8.6:1/21:1; accent button 21:1. All text pairs
  ≥4.5:1, and `tokens.test.ts` pins most of them. `sage` (#8a8a8a/#737373, 3.2–4.2:1)
  is used only for the 64px not-found code (`index.css:1803`) — large text, passes 3:1.
- Touch targets: global 44px floor for buttons/inputs (`index.css:118,138`),
  checkbox/radio labels 44px (`index.css:162`), docs TOC/nav/watch rows 44px.

### Findings

| # | Sev | Location | Issue | Fix |
|---|---|---|---|---|
| A1 | M | `AssistantChatScreen.tsx:240-266` | Answer arrival is not announced: loading is `role="status"` but the finished answer replaces it with plain markup, no live region around entries. Screen-reader users get silence after asking. | Wrap entries (or a visually-hidden summary) in `aria-live="polite"`, or move focus to the new entry article (it already has `tabIndex={-1}`). |
| A2 | M | `index.css:473-486` (`.evidence-chip` 36px), `index.css:1840-1862` (number-line dots 35px/43px), `index.css:2123-2127` (mobile search pill 36px) | Deliberate sub-44px targets; evidence chips are the most-tapped control on company screens. WCAG 2.5.8 AA minimum is 24px (passed), but below the app's own 44px token (`tokens.ts` `layout.minTarget`) and Apple/Material guidance. | Raise evidence chip to 44px min-height (accept taller rows) or document as accepted exception; dots can grow hit area via padding without visual change. |
| A3 | L | `index.css:138-142` input border `border` token: #d9d9d9 on white = 1.41:1 light, #2e2e2e on #161616 = 1.33:1 dark | Input boundary is the only visual identifier on panel-coloured fields; WCAG 1.4.11 wants 3:1 for UI component boundaries. Labels mitigate, but low-vision users may not see field edges. | Darken input border specifically (e.g. muted-text token) while keeping decorative panel borders light. |
| A4 | L | `CompanyChartSection.tsx:128-137` | `role="img"` wrapper contains the interactive Recharts SVG (tooltip/legend); children of `role="img"` should be presentational, and keyboard users can tab into chart internals with no labels. Text alternative below is good. | Add `aria-hidden` + `focusable={false}` handling on the chart subtree, keep the described-by text as the accessible version. |
| A5 | L | `AssistantComposer.tsx:148-151` | Speech-notice live region is an always-rendered empty `.panel` — visible empty box when no notice. | Render panel styling only when a notice exists; keep the live region node itself mounted. |
| A6 | L | `SystemPages.tsx:42,60` (see C15) | "404"/"500" announced before the h1. | `aria-hidden="true"` on the code paragraph. |
| A7 | L | `index.css:754` ticker tape 38px; tape items | Tape is a moving, small-text (12px) region; pause on focus-within exists (`index.css:800`) and reduced-motion stops it — acceptable; verify tape links (if any) are not keyboard traps during motion. | Confirm in browser QA; no code change identified statically. |

Not verified statically (needs running build): actual screen-reader announcements,
200%/400% zoom reflow, RTL mirroring of charts/number line, Urdu line-height clipping
in pills/chips, focus order through BottomNav "more" menu, colour-independent status
(status dot + text label are paired in `SourcesScreen.tsx:93-104` — good sign).

## 4. Priority order for fixes

1. C1–C4: strip FR/D codes from i18n (both bundles) — small, mechanical.
2. C5–C6: close raw-error paths (allow-list backend messages, generic fallback,
   Settings through `displayMessage`).
3. C7–C12: one plain-language pass over not-available/sources/companies copy in both
   bundles (backend/endpoint/config/ingest/candidate/key-needed → plain words above).
4. Urdu formula catalogue translation (name/example/labels/references).
5. A1 live region for assistant answers; A2 evidence-chip target; C13/C14 evidence
   modal + prose-guard hardening; remaining L items opportunistically.
