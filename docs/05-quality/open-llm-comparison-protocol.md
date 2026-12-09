---
id: DOC-OPEN-LLM-COMPARISON-PROTOCOL
title: Open-LLM Comparison Protocol (NFR-3 leg 3)
version: 0.1
status: draft
owner: TODO(supervisor)
last_updated: 2026-12-09
---

# Open-LLM Comparison Protocol (NFR-3 leg 3)

## Status: protocol only — no baseline has run
This document is the protocol for the third leg of NFR-3: the rate of
unsupported claims of an open LLM on the same questions, compared with
this system's rate. **No baseline has run: there is no real LLM in this
project and no baseline model has been chosen. The comparison is
BLOCKED** until the supervisor decides the provider, model and budget
(`TODO(supervisor)`). Never run a fake baseline and call it an open
LLM — the fake adapter is a deterministic stand-in for tests, not a
model.

## What is compared
- **The same questions:** the fixed 50-question set in
  `backend/tests/evaluation/question_set.py` (Q01–Q50), asked exactly
  as written, once each.
- **The same scoring:** every number in an answer is checked against
  the saved evidence for that company at stored NUMERIC(20,6)
  precision — the same checker as leg 1
  (`m7_explain_verify/domain/number_match.py`). A number that does not
  match any cited evidence result, formula or input value is an
  **unsupported claim**. A claim with no number in it is scored by hand
  against the evidence (supported / unsupported / not a claim).
- **The bar (NFR-3):** the system's unsupported-claim rate is at least
  50% lower than the open LLM's rate on the same questions.

## The baseline model (TODO(supervisor))
Before the comparison runs, the supervisor decides and records:
- Provider and model name + version (an open LLM — the model must be
  named, not "an LLM").
- Decoding settings (temperature 0, so the run is repeatable; the
  settings are recorded with the results).
- The budget for the run (cost per question is recorded, like NFR-9).
- Who runs it and where the answers are stored (verbatim, with the
  model version and the date).

## How the baseline is asked
- The baseline gets the question text only — no evidence, no filings,
  no retrieval, no tools. (Giving it the evidence would measure a
  different thing: the comparison is open-LLM-as-is vs this system's
  verified answers.)
- Each question is asked once, in a fresh session, in the order Q01–Q50.
- Every baseline answer is stored verbatim, with the question id, the
  model name + version, and the date.

## How it is scored
1. For each baseline answer, list every decimal number in the text.
2. Check each number against the saved evidence for that question's
   company (the same stored results leg 1 uses). A match at stored
   precision is supported; anything else is unsupported.
3. Unsupported-claim rate (baseline) = unsupported numbers ÷ all
   numbers in the baseline answers. The same rate is computed for this
   system's answers from the leg-1 run (measured in Step 12: 0
   unsupported of 243 numbers, rate 0%).
4. The comparison passes when the system's rate is at least 50% lower
   than the baseline's rate. If the baseline shows zero unsupported
   numbers, the comparison is reported as "no difference measured",
   not as a pass — the bar needs a real difference to clear.

## What is not done here
- No baseline model is named, no baseline answer exists, no baseline
  rate exists. This protocol decides nothing about the provider, model
  or budget — those are the supervisor's decisions, recorded in the
  end-of-project decisions list.
