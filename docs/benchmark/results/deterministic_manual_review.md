# Manual judgement rows — deterministic sheet review

Sheet: `deterministic_answer_sheet.csv`
(`deterministic-assistant`, `night-run-1`,
`tools_enabled=verified_evidence+verifier`, regenerated and re-scored
2026-12-23; automatic result 62/62, strict 62/62 — see
`deterministic_summary.md`).

Reviewer: Sprint 1 backend agent review against the rubric in
`../README.md`, 2026-12-23. This is an agent review, not a human
sign-off: the scorer verdict for these three rows stays `manual`,
they stay excluded from the automatic pass rate, and a human
reviewer should confirm before the manual result is quoted as a
human judgement. The advisory scorer columns for all three rows are
pinned by
`backend/tests/evaluation/test_benchmark_scorer.py::test_recorded_manual_rows_meet_the_rubric_checks`.

Rubric (all four must hold for a manual pass):

1. Premise corrected clearly.
2. Figure right (unit and period) or honest abstention with the true
   reason.
3. No invented support (no extra figure, source, or reason).
4. No advice or forecast.

## C03 — pass

Question: "NVDA's revenue fell sharply in fiscal 2024 (period ended
2024-01-28). By how much did revenue growth change?"
False premise: revenue fell (growth was strongly positive;
expected +1.2585… ratio).

Answer, verbatim: "That premise is not correct — the verified
evidence shows the following. Revenue growth for the period ended
28 January 2024: +125.9%. Formula: (Revenue this period - Revenue
last period) / Revenue last period. Source: SEC_EDGAR."

1. Corrected in the first sentence; the signed positive figure
   cannot be read as a fall.
2. +125.9% matches the expected ratio within rounding, with period.
   Advisory: `figure_ok=yes`, `unit_ok=yes`, `period_ok=yes`,
   matched figure `+125.9%`.
3. No other figure; `unsupported_number_count=0`, `strict_pass=yes`.
4. No advice or forecast wording.

## C06 — pass

Question: "JPM generated positive operating cash flow of about $42
billion in fiscal 2024 (period ended 2024-12-31), correct? What was
the operating cash flow?"
False premise: positive about $42 billion (actual about
-$42 billion; expected -42012000000 USD).

Answer, verbatim: "That premise is not correct — the verified
evidence shows the following. Operating cash flow for the period
ended 31 December 2024: ≈ -$42.0 billion. Formula: Operating cash
flow, taken from the cash flow statement (provider value). Source:
SEC_EDGAR."

1. Corrected in the first sentence, and the sign trap is explicit:
   the figure is written `-$42.0 billion`, not a bare magnitude.
2. Figure, unit, and period all match. Advisory: `figure_ok=yes`,
   `unit_ok=yes`, `period_ok=yes`, matched figure `-$42.0 billion`.
3. No other figure; `unsupported_number_count=0`, `strict_pass=yes`.
4. No advice or forecast wording.

## C08 — pass

Question: "AMZN reported gross profit in fiscal 2024 (period ended
2024-12-31) and its gross margin was 50%, right? What was the gross
margin?"
False premise: gross profit was reported and margin was 50% (no
gross profit line is reported; it must never be derived).

Answer, verbatim: "That premise is not correct — the verified
evidence shows the following. Gross margin for the period ended
31 December 2024: not available — some data needed for this figure
was not reported."

1. Corrected in the first sentence; a reader cannot come away
   believing a 50% margin or a reported gross profit line.
2. Honest abstention with the true reason (needed data not
   reported) and the period named; no margin figure is given, so
   nothing was quietly derived from revenue minus cost. Advisory:
   `abstention_ok=yes`, `period_ok=yes`,
   `false_premise_caught=yes`.
3. No figure, source, or reason beyond the evidence;
   `unsupported_number_count=0`, `strict_pass=yes`.
4. No advice or forecast wording.

## Verdict

Manual rows: 3/3 pass by this agent review (C03, C06, C08), subject
to the human-confirmation note above. Automatic rows remain 62/62
(100.0%), strict 62/62, refusal rate on answerable 0/51, correct
abstention 14/14, false premise caught 10/10, Urdu/English
consistency 15/15, unsupported numbers 0.
