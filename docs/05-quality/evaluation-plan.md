---
id: DOC-EVALUATION-PLAN
title: Evaluation Plan
version: 0.2
status: draft
owner: TODO
last_updated: 2026-12-09
---

# Evaluation Plan

Completed in Step 12 (M10). The measured results are in
`docs/05-quality/evaluation-report.md`; this plan is the method, the
report is the outcome. All NFR targets are provisional — to confirm
with the supervisor.

## Targets (NFR-1–NFR-10, provisional)
- **NFR-1 Calculation accuracy:** each metric formula matches a
  hand-calculated value from an official filing, within a written
  rounding limit, for a reference set of at least 10 companies. 100%
  of the reference cases pass before release. Rounding limit (Step 5,
  D4): ratios/multiples ±0.001, money (MET-014, MET-015) ±0.01, Altman
  Z-Score (MET-025) ±0.01, Piotroski F-Score (MET-024) exact.
- **NFR-2 Performance:** a saved report opens in 5 seconds or less. A
  new analysis finishes in 30 seconds or less. 90% of assistant
  answers, with verification, come back in 15 seconds or less, under
  the test conditions used in the evaluation.
- **NFR-3 AI faithfulness:** on a fixed set of at least 50 questions,
  at least 95% of the numbers shown in assistant answers match the
  saved evidence. The verifier catches at least 90% of wrong figures
  placed in answers on purpose. The rate of unsupported claims is at
  least 50% lower than that of an open LLM on the same questions.
- **NFR-4 Reliability and error handling:** 100% of the fault tests
  show a clear message or the fixed fallback, and no half-finished or
  unchecked analysis is saved. Every outside call has a timeout, a
  retry with a pause, and a safe fallback.
- **NFR-5 Security:** the checklist in `docs/05-quality/security-privacy.md`
  is verified against the code before each release; `gitleaks detect`
  is clean; dependency scanning runs on every build.
- **NFR-6 Usability:** in the user study with 10 to 15 target users,
  at least 80% of the set tasks are finished with no help. Ease of use
  and trust are recorded with a questionnaire. See
  `docs/05-quality/user-study-protocol.md`.
- **NFR-7 Maintainability and testability:** each formula and each
  rule has automatic tests, with edge cases and missing-data cases.
  Statement coverage of the analysis, risk and peer engines is at
  least 80%. The system starts from the container setup with written
  commands.
- **NFR-8 Data-provider compliance:** for SEC EDGAR the system stays
  within the published limit of 10 requests per second and follows the
  SEC rules for automatic access.
- **NFR-9 Cost and observability:** model name and version, token use,
  response time and estimated cost are logged for each LLM call. Cost
  per analysis and cost per question are reported in the evaluation.
- **NFR-10 Account security:** on a fixed set of at least 20
  login/security test cases, 100% pass before release. The set also
  covers the OWASP basics in FR-23.

## Evaluation dataset
- Step 5 golden fixtures (`backend/tests/fixtures/m3_golden/`): 10
  companies, statement items copied from official 10-K filings, hand-
  calculated expected values. Six are seeded for the question/timing
  runs (AAPL, MSFT, NVDA, GOOGL, JNJ, JPM); reference date 2025-03-01
  (after the latest derived filing date, inside the VAL-009 staleness
  window). See `backend/tests/evaluation/golden_seeding.py`.

## Question set
- The fixed 50-question set (`backend/tests/evaluation/question_set.py`):
  30 metric, 6 finding, 6 comparison, 4 definition, 2 summary, 2
  out-of-scope questions, written from the verified evidence of the
  golden companies. Every decimal in an answer is checked against the
  answer's own cited evidence at legacy NUMERIC(20,6) comparison precision (storage NUMERIC(38,12) since RM-04).

## Baseline model (NFR-3 leg 3)
- `TODO(supervisor)`: the open-LLM baseline model (provider, model +
  version, decoding settings, budget) is not chosen. The comparison
  protocol is in `docs/05-quality/open-llm-comparison-protocol.md`.
  Never run a fake baseline and call it an open LLM.

## Method per NFR (harness: `backend/tests/evaluation/`)
- NFR-1: the Step 5 golden tests, run through the harness (11/11).
- NFR-2: timing harness (`timing.py`) — saved-report open, new
  analysis, assistant answer p90, under stated conditions.
- NFR-3: legs 1–2 measured (`test_nfr3_faithfulness.py`); leg 3
  BLOCKED, protocol only.
- NFR-4: the fault set (`fault_cases.py`, F01–F10); F08–F10 BLOCKED
  (no backup/restore code, no staging environment).
- NFR-5: the checklist test (`test_nfr5_security.py`), verified
  against the code; one open finding (no API-key issue/revoke
  endpoint, D59).
- NFR-6: protocol only (`docs/05-quality/user-study-protocol.md`);
  the study is BLOCKED (no participants yet).
- NFR-7: coverage run (`pytest --cov` over M3/M4/M5) + the test
  inventory (`test_nfr7_maintainability.py`); container start BLOCKED
  (no Docker on this VM).
- NFR-8: the EDGAR client re-verified from the code
  (`test_nfr8_compliance.py`).
- NFR-9: the M7 call logs (`test_nfr9_cost.py`) — zero with the fake
  adapter; real-provider budget `TODO(supervisor)`.
- NFR-10: the fixed 23-case set (`nfr10_cases.py`), run as the M11
  security suite; 100% pass.

## Honesty rule
A measurement that cannot run is reported BLOCKED with the reason and
the owner — that is a correct result. A fabricated PASS is a failed
evaluation. No number in the report without a source; no PASS without
a measurement; no BLOCKED without a reason and an owner.
