---
id: DOC-DEMO-SCRIPT
title: Demo Script
version: 0.2
status: draft
owner: TODO
last_updated: 2026-12-10
---

# Demo Script

## Status
Draft, written for the built v3 web interface (`specs/frontend-v3/spec.md`).
Demo company: **AAPL (Apple Inc.)** — one of the 10 golden-test companies,
hand-calculated from its official 10-K filings, so every figure the demo
shows has a verified expected value. The demo runs on the live backend with
real SEC EDGAR data — there is no seeded demo data in the repo (the golden
fixtures are test data only, not a runnable demo seed). Before the demo,
ingest AAPL through the live backend so its figures are stored; do not
present test fixtures as demo data. The demo shows no advice at any point,
and the not-advice notice (FR-14) is visible on the report and assistant
screens.

## Demo flow
1. **Cover page.** Say: "This is an evidence-grounded fundamental analysis
   system for listed companies." Point at What it does, How it works (the
   four steps), and What it does not do: no buy/sell/hold advice, no price
   prediction, no trading. The cover no longer says who built the project —
   do not introduce it as a university project.
2. **Log in.** Press "Sign in", enter the demo account's email and
   password, press "Sign in". Say: "Deep analysis needs a login; the cover,
   documentation, Market, Peers and Sources are public."
3. **Search for AAPL.** Type `AAPL` in "Company name or ticker", press
   the Apple result to open its company report.
4. **Company report.** Show the header figures with their source chips, and
   the number lines — company value, five-year trail, peer dots, median
   line, range band. Show the business summary with its "Verifier: all
   figures matched" badge. Say: "Every number carries its evidence; a
   section with no backend yet says 'Not available' instead of guessing."
   The scores row and the fair-value band show "Not available" (no backend
   yet) — say so plainly; do not work around them live.
5. **Evidence.** Press a source chip on one figure (for example the gross
   margin row) to open its evidence. Read the fields aloud: Source, Filing,
   Formula, Inputs, Result, Version. Say: "This is the proof behind the
   number."
6. **Assistant.** Press "Assistant", ask "What is the gross margin of Apple?"
   Show the answer with its claims and cited evidence (source, filing,
   value). Then ask an out-of-scope question, for example "Should I buy
   Apple shares?" Show the decline: the system explains what it can answer
   and gives no advice.
7. **Saved (optional).** Press "Save this analysis", then open Saved from
   the user menu and show the frozen snapshot with its "Immutable snapshot"
   badge.

## Rules
- Demo uses a real company, from search to report to assistant answer.
- No advice is shown. The not-advice notice (FR-14) is visible.
- If any step shows "not available" or "Insufficient data", say so plainly —
  the system fails closed and never guesses a number. Do not work around it
  live.
- Keep to AAPL for the whole demo; do not switch companies mid-flow.
