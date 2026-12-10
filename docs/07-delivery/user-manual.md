---
id: DOC-USER-MANUAL
title: User Manual
version: 0.2
status: draft
owner: TODO
last_updated: 2026-12-10
---

# User Manual

## Status
Draft, written from the built v3 web interface (`specs/frontend-v3/spec.md`).
The web app has 10 screens (`frontend/src/features/`), in English and Urdu.
Mobile keeps its Step 11 screens (see `docs/04-specs/interface.md`); this
manual covers web. There are no screenshots yet: the Step 11 screenshots in
`specs/m9-interface/wireframes/` show the old web screens and do not match
the v3 screens. No figure in this manual is made up: every number the app
shows comes from the real backend, and a screen with no real source yet
shows "Not available" naming the missing source, plus a Retry button.

## Rules
- Plain, simple words. English and Urdu.
- Every step is numbered. Every field is listed. Error cases are included.
- The system gives no buy/sell/hold advice, no price prediction and no trading.
  Every number shown is calculated by the system and carries its evidence.

## Who can open what
- Public (no login): Cover, Market conditions, Peers, Sources, Documentation.
- Login needed: Search, Company report, Assistant, Saved analyses, Accounts.
- A signed-out visitor who opens a login-needed screen is sent to the
  account screen with a clear "Sign in required" message.

## 1. Cover page (public, no login)
1. Open the app. The cover page is the first screen: heading "See what the
   numbers actually say.", subtitle "Evidence-grounded analysis of listed
   companies, from official filings — no advice, no predictions."
2. Read the sections in order: What it does, How it works (four steps in
   plain words), Limits, and the login call to action. The cover shows only
   what the system does, how it works, its limits and the login call to
   action — it does not say who built the project.
3. The cover also shows one real number line from the live backend when one
   is available; when none is available it shows "Not available" instead —
   nothing is made up on the cover.
4. Use the language button ("Switch to Urdu") to change language; Urdu screens
   read right-to-left.
5. To go further, press "Create account" or "Sign in". Deep analysis needs
   an account.

## 2. Market conditions (public, no login)
1. Open Market from the nav. The headline asks "Is risk building up?"
2. The screen shows sector moves, a risk meter (four dials, each a number
   line with its median, one plain sentence and its source), a FRED macro
   strip (four numbers, labelled FRED), and watchlist vs S&P 500 returns.
3. There is no backend for these sections yet, so each one shows
   "Not available" naming the missing source, plus a Retry button — never
   a guessed number.
4. No holdings, no profit/loss, no tax figures appear here.

## 3. Peers (public, no login)
1. Open Peers from the nav. The headline is "Where each company sits, not
   who's ahead."
2. Pick a sector pill to filter the companies shown.
3. Each metric is a number line: the company's value in large type, a trail
   of the last five years, peer dots, the amber peer-median line with its
   label, and the faint peer range band. Hovering or tapping a dot shows
   the company name, value, source chip and filing date.
4. The metrics are Altman Z-Score, Return on Capital, P/E, Revenue Growth
   (5Y) and Debt / Equity.
5. The question bar ("Ask one question across all companies") opens the
   Assistant chat with your question. The answer is given there, not on
   this screen.
6. Tick "Show my watchlist only" to show only companies on your watchlist.
   There is no sort-by-best and no ranking.

## 4. Company search (login)
1. Sign in, then open Search.
2. Field: "Company name or ticker". Type a name or ticker (for example
   `AAPL` or `Apple`). Results appear as you type (debounced).
3. Use the sector pills to filter, and the "Verified figures only" toggle
   to show only companies with a verified report.
4. Result rows show ticker, name and sector. A figure line appears only
   where the backend provides figures for that result.
5. Press a result to open its company report.
Error cases: no match shows "No company matches that search." with a clear
button; a search that fails shows an error state with Retry.

## 5. Company report (login)
1. From search, press a company. The heading shows the huge ticker, and a
   header strip of key figures, each with its source chip (for example
   "10-K · filed 2025-11-03"). Press a source chip to open that figure's
   evidence.
2. Scores row — Value, Quality, Growth, labelled "descriptive, not a
   grade". There is no backend for these scores yet, so the row shows
   "Not available" naming the missing source.
3. Number lines — one per metric, as on the Peers screen: company value,
   five-year trail, peer dots, median line, range band.
4. Fair-value band — three zones with the price pin, labelled "not a
   forecast" with its assumptions. There is no backend for fair value yet,
   so this section shows "Not available".
5. Chart — the metric's trail over time. A period with no value is a gap,
   never filled in.
6. Analyst counts, ownership (13F) and insider activity (last three Form 4
   filings) — there is no backend for these yet, so each shows
   "Not available" naming the missing source.
7. Business summary — a plain-language summary of already-verified figures
   only, with the badge "Verifier: all figures matched". A sentence whose
   figure does not match is dropped, never guessed.
8. Buttons: "Save this analysis" (login) and "Export PDF report" (prints
   the report through the browser).
Error case: a company with no stored analysis shows "Not available" instead
of guessed numbers.

## 6. Assistant (login)
1. Open Assistant from the nav, or press "Assistant" on a company report.
   The heading shows the company when one is picked.
2. Field: "Your question". Type a question (for example "What is the gross
   margin?") and press "Ask". Starter-question chips offer questions to try.
3. The answer shows the explanation, its claims, and the cited evidence
   (source, filing, value) for every number, plus "Verifier: all figures
   matched". If a figure cannot be verified, the answer is replaced with
   "I can't verify that — here's what is verified instead" plus the
   verified figures.
4. Voice: press the microphone and speak. The transcript is shown for
   correction before sending. When voice output is on, the answer is read
   aloud.
5. "Your history" lists earlier questions; press one to see its saved answer.
Error cases: a question the system cannot answer from the evidence returns
"not available", never a guess; an advice or prediction question (for
example "Should I buy this?") gets the fixed advice reply and no advice.

## 7. Saved analyses and reports (login)
1. Open Saved from the user menu. The list shows company, snapshot date and
   an "Immutable snapshot" badge per item.
2. Open an item to see the frozen snapshot, with the banner "Snapshot from
   [date]. Figures are frozen; open the live report for today's numbers."
3. Per item: "Open live report", "Export PDF" and "Delete".
Error case: with no saved analyses yet, the screen says "You have no saved
analyses yet." with a "Browse companies" button.

## 8. Sources (public, no login)
1. Open Sources from the nav.
2. One card per source (SEC EDGAR, licensed price provider, FRED, 13F,
   Form 4) shows a status dot (Live / Delayed), what it provides, its
   freshness, and "What it does" / "What it never does".
3. A final card, "What Siftly never does", lists what the system never does.
4. A source with no live data yet shows its status honestly; nothing is
   presented as live when it is not.

## 9. Documentation (public, no login)
1. Open Documentation from the nav.
2. The left nav lists: How it works, Formula catalogue, Risk rules, Limits,
   References.
3. Read "How the system works" (the pipeline in five steps).
4. Read the Formula catalogue: all 26 formulas in 8 groups, each with What
   it measures, Formula, Inputs and filing source, and a worked Example.
   The formulas match the backend exactly.
5. Read the Risk rules: RULE-001–RULE-008, each with What it checks, Test,
   Threshold and Source. The thresholds shown are the current config values,
   labelled "provisional — not final yet"; RULE-006–RULE-008 have no
   threshold.
6. Read Limits, the educational notice and References at the bottom.

## 10. Accounts (login)
Fields (sign-in): Email, Password, "Sign in" button. Register adds Full
name and the same Email/Password fields, plus a language choice; Reset
password and Verify email are separate tabs.
1. Choose the "Sign in" tab, enter Email and Password, press "Sign in".
2. Signed in, the Account screen shows "Your profile": Email (and whether
   it is verified), Role, Full name, Preferred language, and a "Save
   profile" button.
3. To change the password: enter Current password and New password
   (minimum 8 characters), press "Update password".
4. To sign out: press "Sign out" from the user menu.
5. To delete the account: tick "I confirm deleting my account permanently",
   press "Delete account". This cannot be undone.
6. Admins see a user list with disable/enable only. An admin cannot see
   another user's saved analyses or change their own role.
Error cases: wrong email/password shows "Email or password is wrong." on
the form; a locked-out account (5 failed sign-ins, 15 minutes) must wait
out the lockout, and the screen shows the remaining time. Forgot password
always gives the same reply. Every auth screen states in small print that
tokens live in httpOnly cookies only, never in browser storage.
