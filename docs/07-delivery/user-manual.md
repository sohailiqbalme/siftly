---
id: DOC-USER-MANUAL
title: User Manual
version: 0.2
status: draft
owner: TODO
last_updated: 2026-12-09
---

# User Manual

## Status
Draft, written from the built interface (Step 11, M9). The same 8 screens exist
on web (`frontend/src/features/`) and mobile (`mobile/src/features/`), in English
and Urdu. Screenshots: `specs/m9-interface/wireframes/00-gate.png` to
`09-voice.png` (web, rendered from the built app with synthetic "TEST" fixtures —
the layout, buttons and fields are real; the company, numbers and filing names
in the shots are test data, not a real company). Mobile has no device
screenshots; its screens are transcribed in `specs/m9-interface/wireframes.md`.

## Rules
- Plain, simple words. English and Urdu.
- Every step is numbered. Every field is listed. Error cases are included.
- The system gives no buy/sell/hold advice, no price prediction and no trading.
  Every number shown is calculated by the system and carries its evidence.

## 1. Cover page (public, no login) — `01-cover.png`
1. Open the app. The cover page is the first screen: heading "Investment
   Analysis", subtitle "Evidence-grounded fundamental analysis for companies
   in any market."
2. Read the sections in order: Project (IIUI BSCS FYP F-23-020, team,
   supervisor Dr. Jibran Mir), What it does, How it works (6 steps: data →
   validation → metrics → risk and peers → evidence → explanation), What it
   does not do (no advice, no price prediction, no trading, no personalised
   advice), and the educational notice.
3. Use the language button ("Switch to Urdu") to change language; Urdu screens
   read right-to-left.
4. To go further, press "Sign in required" — deep analysis needs an account.
   Error case: pressing Search while signed out shows the sign-in gate
   (`00-gate.png`): "Sign in required — Deep analysis needs a login."

## 2. Documentation (public, no login) — `02-docs.png`
1. Open Documentation from the nav.
2. Read "How the system works" (the same 6 steps as the cover).
3. Read the Formula catalogue: all 26 formulas, each with What it measures,
   Formula, Inputs, Source and a worked Example (illustrative numbers, marked
   as not a real company).
4. Read the Risk rules: RULE-001–RULE-008, each with What it checks, Test,
   Threshold and Source. RULE-001–RULE-005 thresholds are provisional
   ("confirm with supervisor"); RULE-006–RULE-008 have no threshold.
5. Read Limits, the educational notice and References at the bottom.

## 3. Account — sign in, register, profile (web; mobile is sign-in only) — `03-account.png`
Fields (web sign-in): Email, Password, "Sign in" button. Register adds Full
name and the same Email/Password fields; Reset password and Verify email are
separate tabs.
1. Choose the "Sign in" tab, enter Email and Password, press "Sign in".
2. Signed in, the Account screen shows "Your profile": Email (and whether it
   is verified), Role, Full name field, Bio field, Preferred language, and a
   "Save profile" button.
3. To change the password: enter Current password and New password
   (minimum 8 characters), press "Update password".
4. To sign out: press "Sign out".
5. To delete the account: tick "I confirm deleting my account permanently",
   press "Delete account". This cannot be undone.
Error cases: wrong email/password shows an error message on the form; an
empty password is refused; a locked-out account (too many failed sign-ins)
must wait out the lockout. Mobile has sign-in only (D56) — register, reset,
verify and profile stay web-only for now.

## 4. Company search (login) — `04-search.png`
1. Sign in, then open Search.
2. Field: "Company name or ticker". Type a name or ticker (for example
   `AAPL` or `Apple`) and press "Search".
3. Results list each company as "Name — sector (ticker)" with an
   "Open analysis" button. Press it to open the analysis dashboard.
Error cases: no match shows "No companies found." / "No company matches.";
an unknown company id shows "Company not found."

## 5. Analysis dashboard (login) — `05-analysis.png`
1. The heading shows the company name, sector and ticker. Buttons: "Company
   report" and "Assistant".
2. Metrics table — columns Metrics / Value / Period / Direction / Evidence.
   A row shows the value and period, or "Insufficient data" with the reason
   when a metric could not be calculated. Press "View evidence" on any row
   to see that figure's evidence.
3. Trends — a line chart (web) or bars (mobile) per metric. Missing periods
   are gaps, never filled in.
4. Risk findings — each finding shows its name, "Triggered" or neutral,
   its reason, and "View evidence" and "Explain this finding" buttons.
5. Peer comparison — table with Peer median / Peer minimum / Peer maximum
   and whether the company is above or below the median. Median and range
   only; no ranking, no "best company".
6. Suggested peers — companies from the same sector.
7. Data quality — "Provenance complete" or the gaps listed. Press "Explain
   this report" for a verified explanation of the whole report.
Error case: a company with no stored analysis shows "No metrics stored yet."
and "not available" instead of guessed numbers.

## 6. Report view (login) — `06-report.png`
1. From the dashboard press "Company report", or open it from the nav.
2. The report has four sections in fixed order: Metrics and trends,
   Findings, Peer comparison, Data quality. The educational notice is shown
   at the top.
3. Every figure carries a "View evidence" button. Press "Back" to return.
Error case: no stored report shows "No report stored yet."

## 7. Evidence view (login) — `07-evidence.png`
1. Press "View evidence" on any metric, finding or peer figure.
2. The evidence shows, in order: Source, Filing or field, Formula, Inputs,
   Result, Version, Output label ("System-calculated value").
3. Press "Back" to return to the dashboard or report.
Error case: a figure that is not in the report shows "Figure not in report."

## 8. Assistant (login) — `08-assistant.png`
1. From the dashboard press "Assistant". The heading shows the company.
2. Field: "Your question". Type a question (for example "What is the gross
   margin?") and press "Ask".
3. The answer shows the Explanation, its claims, and the Cited evidence
   (source, filing, value) for every number, plus the educational notice.
4. "Your history" lists earlier questions; press one to see its saved answer.
Error cases: a question the system cannot answer from the evidence returns
"not available", never a guess; an advice or prediction question is declined
with an explanation of what the system can answer; a question with no data
returns an insufficient-data message.

## 9. Voice (login) — `09-voice.png`
Web:
1. Open Voice from the assistant screen. Press "Record question" and speak;
   the recording goes to the voice endpoint and the spoken answer is the
   API's verified text, shown on screen and read aloud via speech synthesis
   when available.
2. The transcript comes from the saved history entry.
Mobile:
1. Voice recording is not available in this build ("Voice recording is not
   available in this build yet." — D55, no native recording library chosen).
2. Type the question and press "Ask" instead; the spoken answer is shown as
   text. "Read answer aloud" shows "Reading aloud is not available on this
   device."
Error cases: a browser with no recording or speech support shows the
not-available message instead of failing silently.
