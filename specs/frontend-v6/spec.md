# Spec: Siftly frontend v6 (sage/cream/serif rebuild)

Objective: O8 · Module: M9 · Status: in progress (started 2026-12-11;
Sohail's brief `FRONTEND-DESIGN-PROMPT-v6-2026-12-11.md`, paste truncated
at §12)

## Purpose

Rebuild the web frontend to the v6 design system (sage/cream/serif,
forest sidebar, ticker tape, leaf mark) with a landing page, complete
auth process, every app page, legal pages, and mobile token/theme
alignment. The v6 look supersedes the v3 dark violet-ink look.

## Sohail's ruling (2026-12-11) — overrides the brief where they clash

Build the v6 look, keep the standing rules:

1. **No sample data anywhere.** No demo flag, no SAMPLE labels, no brief
   figures in app code. Every figure comes from the real backend; a
   section with no real source renders the fail-closed "Not available"
   state naming the missing source + Retry. The no-sample build check
   (`frontend/scripts/check-no-sample.mjs`) keeps passing. Unit-test
   fixtures only inside test files.
2. **No FYP identity in the product.** No IIUI / F-23-020 / team /
   supervisor sections on landing, auth, sidebar, footer, or about.
   Public pages show only what the system does, how it works, limits,
   the educational notice, and login. About = product, method,
   evaluation only.
3. **No-source sections stay Not available** (table below). No invented
   endpoints, formulas, or figures.
4. **Macro naming:** the brief says FRED; FRED's API terms ban database
   storage and LLM use (research 2026-12-11). Planned macro sources are
   named BLS / BEA / Treasury. Still Not available until built. The
   Sources page states licence basis and limits truthfully.
5. **Reference image missing:** `sage-3/company.png` was not supplied.
   Build exactly from the brief's tokens, type, and signature elements.
   The side-by-side test waits on Sohail sending the image.

## Hard rules (brief §2 + repo AGENTS.md, unchanged)

No advice/prediction/ranking/composite score/verdict words. Every
figure: value, unit, source + filing date, evidence trace on tap.
Verifier badge on summaries; failed claims dropped. Neutral Lucide
icons only; no AI icons; no emoji icons. httpOnly cookies (web),
secure storage (mobile); never localStorage for tokens. Fail closed.
Delayed data labelled with delay + timestamp. EN + Urdu RTL, shared
i18n keys, no hard-coded strings, never remove/rename an existing i18n
key mobile depends on. AA contrast in both themes; reduced motion.

## Backend-gap table (section → real source or Not available)

| Surface | Real backend today | Missing source (named in UI) |
|---|---|---|
| Company search / candidates / ingest | acquisition endpoints | — |
| Company metrics, trends, risk, peers, evidence, report | analysis/risk/peers/evidence endpoints | — |
| Assistant ask/history/voice, explain | assistant + explain endpoints (fake LLM/voice adapters, D42/D83) | real LLM + voice models pending supervisor |
| Auth (register/login/logout/reset/verify/profile/delete/admin) | 12 M11 endpoints | email delivery provider (D-M04) — verification/reset mail not actually sent |
| Market index cards, sector heatmap, breadth, risk dials, earnings calendar | none | licensed index/sector price feed (B2) |
| Macro table | none | BLS/BEA/Treasury adapter not built |
| Candlestick OHLC, day/52-week range, ticker-tape prices, watchlist prices | none (price_bars empty) | licensed price provider (B2) |
| Fair value four ways, Value/Quality/Growth scores | none — not in the 26 formulas | D69 supervisor decision + new backend |
| 13F ownership, insider filings, analyst counts | none | 13F/Form 4/analyst data source |
| News headline tone | none | D81 supervisor decision + licensed news source |
| Saved-analyses list/save/delete | none | saved-list endpoint (D67) |
| Watchlist, onboarding picks, notifications | none | watchlist/preference endpoints — client/session state only, never fake persistence |
| Learn lessons | formula catalogue + docs content in i18n | lesson backend/progress — client state only |
| Legal pages | none (static text) | team/supervisor review of drafts |

Ticker tape: real figures only. With no price feed, the tape shows real
stored-company figures from the backend (ticker + latest reported
figure with source/date) or a truthful Not available strip. Never
invented prices, never ▲▼ moves without a real price series.

## Scope

Web complete: shared design tokens (structured so mobile consumes the
same values), shell (tape, sidebar, topbar, command palette), landing,
auth (register/verify/onboarding/login/forgot/reset/settings/delete/
admin), Market, Peers, Companies + Company, Assistant, Saved, Learn +
Docs, Sources, Search, Legal (privacy/terms/disclosures), About,
404/500/maintenance. Mobile: tokens/theme + i18n alignment first,
screens mirrored as far as feasible; full parity is phase two and is
reported exactly. Existing mobile tests must not break.

## Decisions to record (next D-numbers)

v6 design system superseding v3 look; v6 new-scope surfaces + backend
gaps; legal-page drafts pending review; onboarding/watchlist/
notifications client-state only; mobile parity phasing; reference
image missing.
