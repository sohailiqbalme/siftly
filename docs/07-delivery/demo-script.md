---
id: DOC-DEMO-SCRIPT
title: Demo Script
version: 0.2
status: draft
owner: TODO
last_updated: 2026-12-09
---

# Demo Script

## Status
Draft, written for the built interface (Step 11, M9). Demo company: **AAPL
(Apple Inc.)** — one of the 10 golden-test companies, hand-calculated from its
official 10-K filings, so every figure the demo shows has a verified expected
value. The demo runs on seeded data (the same golden fixtures the tests use);
it shows no advice at any point, and the not-advice notice (FR-14) is visible
on the report and assistant screens.

## Demo flow
1. **Cover page** (`specs/m9-interface/wireframes/01-cover.png`). Say: "This is
   an evidence-grounded fundamental analysis system for listed companies — IIUI
   BSCS final-year project F-23-020." Point at What it does, How it works (the
   6 steps), and What it does not do: no buy/sell/hold advice, no price
   prediction, no trading.
2. **Log in.** Press "Sign in required", enter the demo account's email and
   password, press "Sign in". Say: "Deep analysis needs a login; the cover
   and documentation are public."
3. **Search for AAPL.** Type `AAPL` in "Company name or ticker", press
   "Search", then "Open analysis" on the Apple result.
4. **Analysis dashboard.** Show the Metrics table (value, period, direction,
   evidence per row), the trend chart, the Risk findings (triggered or
   neutral, with reasons), and the Peer comparison table — median, minimum
   and maximum only, no ranking. Say: "Every number carries its evidence;
   a metric that could not be calculated says 'Insufficient data' instead
   of guessing."
5. **Evidence view.** Press "View evidence" on one figure (for example the
   gross margin row). Read the fields aloud: Source, Filing, Formula,
   Inputs, Result, Version. Say: "This is the proof behind the number."
6. **Explain.** Press "Explain this finding" on one risk finding, then
   "Explain this report". Show the verified explanation and the educational
   notice.
7. **Assistant.** Press "Assistant", ask "What is the gross margin of Apple?"
   Show the answer with its claims and cited evidence (source, filing,
   value). Then ask an out-of-scope question, for example "Should I buy
   Apple shares?" Show the decline: the system explains what it can answer
   and gives no advice.
8. **Report.** Press "Company report". Walk the four sections in order:
   Metrics and trends, Findings, Peer comparison, Data quality. End on the
   educational notice.

## Rules
- Demo uses a real company, from search to report to assistant answer.
- No advice is shown. The not-advice notice (FR-14) is visible.
- If any step shows "not available" or "Insufficient data", say so plainly —
  the system fails closed and never guesses a number. Do not work around it
  live.
- Keep to AAPL for the whole demo; do not switch companies mid-flow.
