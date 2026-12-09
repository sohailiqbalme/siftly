# Spec: Testing and evaluation
Objective: O9   Module: M10   Status: specified (Step 12, 2026-12-09)

## Purpose
Test the system automatically and evaluate it against the NFR targets
(NFR-1–NFR-10, SRS §5, status: proposed — provisional targets, to confirm
with the supervisor). This step evaluates the whole system; it does NOT
build new features. Its deliverable is the measured truth: one per-NFR
result (pass / fail / blocked) with the evidence behind each, plus a final
release checklist. A measurement that cannot run is reported BLOCKED with
the reason and the owner — that is a correct result. A fabricated PASS is
a failed step.

## Requirements
- **R-01 (NFR-1, calculation accuracy):** each metric formula matches a
  hand-calculated value from an official filing, within a written rounding
  limit, for a reference set of at least 10 companies. 100% of the
  reference cases pass before release. Rounding limit (Step 5, D4, written
  in `backend/tests/golden/test_m3_golden.py`): ratios and multiples
  ±0.001, money (MET-014, MET-015) ±0.01, Altman Z-Score (MET-025) ±0.01,
  Piotroski F-Score (MET-024) exact.
- **R-02 (NFR-2, performance):** for a company whose data is already
  loaded, a saved report opens in 5 seconds or less. A new analysis
  finishes in 30 seconds or less. 90% of assistant answers, with
  verification, come back in 15 seconds or less, under the test conditions
  used in the evaluation. The conditions (machine, database, data state,
  run count) are stated in the report.
- **R-03 (NFR-3, AI faithfulness):** on a fixed set of at least 50
  questions, at least 95% of the numbers shown in assistant answers match
  the saved evidence. The verifier catches at least 90% of wrong figures
  placed in answers on purpose. The rate of unsupported claims is at least
  50% lower than that of an open LLM on the same questions. Leg 3 is
  BLOCKED: there is no real LLM and no baseline model — the comparison
  protocol is written only, never a fake baseline called an open LLM.
  `TODO(supervisor)`: LLM provider/model/budget.
- **R-04 (NFR-4, reliability and error handling):** if a provider is down,
  if data is invalid, or if an answer fails verification, the system shows
  a clear message or a fixed fallback answer. No half-finished or unchecked
  analysis is saved. This holds in 100% of the fault tests. Every call to
  an outside service has a timeout, a retry with a pause, and a safe
  fallback. Backups are tested by restore, and a broken release can be
  rolled back. Changes go to staging first, never straight to production
  (FR-24). Anything not testable on this VM is BLOCKED with the reason,
  not claimed.
- **R-05 (NFR-5, security):** provider and LLM keys stay in server
  settings only, never sent to the browser or the mobile app. All outside
  traffic uses HTTPS. Each API input is checked against a typed schema. No
  personal user data is sent to the LLM. User passwords are stored as
  hashes with a pinned modern library, never as plain text. Tokens expire
  after a fixed time. Login attempts are rate-limited. Login events are
  written to an audit log. API keys follow the same rules as passwords and
  tokens: stored hashed, never in plain text, never logged, revocable. The
  threat model is written down and checked before each release. Dependency
  scanning runs on every build. No secret is ever logged. 2FA is not built
  now (FR-23).
- **R-06 (NFR-6, usability):** in the user study with 10 to 15 target
  users, at least 80% of the set tasks are finished with no help. Ease of
  use and trust are recorded with a questionnaire. The time for a first
  look at a company is recorded and compared with the time for the same
  work done by hand. The study itself is BLOCKED: it needs 10–15 real
  target users. This step delivers the protocol, task script and
  questionnaire only — never invented participants, answers, times, or a
  pass rate.
- **R-07 (NFR-7, maintainability and testability):** each formula and each
  rule has automatic tests, with edge cases and missing-data cases.
  Statement coverage of the analysis, risk and peer engines is at least
  80%. The system starts from the container setup with written commands.
  The security test set in NFR-10 covers the OWASP basics in FR-23.
  Container start is BLOCKED on this VM (no Docker — needs the Mac);
  commands are documented, the run is pending.
- **R-08 (NFR-8, data-provider compliance):** data loading follows the
  terms of each provider. For SEC EDGAR the system stays within the
  published limit of 10 requests per second and follows the SEC rules for
  automatic access.
- **R-09 (NFR-9, cost and observability):** model name and version, token
  use, response time and estimated cost are logged for each LLM call. Cost
  per analysis and cost per question are reported in the evaluation. A cost
  budget is fixed in FYP-I. The provider, model and budget are TBD at the
  time of writing. With the fake adapter the cost is zero — reported as
  zero with the reason, never an invented price. `TODO(supervisor)`.
- **R-10 (NFR-10, account security):** on a fixed set of at least 20
  login/security test cases (valid and invalid login, wrong password,
  expired token, non-admin access, rate limit, lockout, reset link expiry),
  100% pass before release. The set also covers the OWASP basics in FR-23
  (injection, scripting, session safety). Provisional — to confirm with
  the supervisor.

## Acceptance criteria
- **R-01:** GIVEN the golden set WHEN run THEN 11/11 cases pass within the
  written rounding limit (or the report says exactly which case fails and
  why).
- **R-02:** GIVEN the stated test conditions WHEN the timing harness runs
  THEN the report shows the measured saved-report time, new-analysis time,
  and the assistant-answer percentile, each against its target
  (5s / 30s / 15s at 90%).
- **R-03:** GIVEN the fixed 50-question set WHEN run through the assistant
  with the fake adapter THEN leg 1 (numbers vs evidence) and leg 2
  (verifier catch rate on planted wrong figures) are measured against
  95% / 90%; leg 3 is BLOCKED with the protocol written and the owner
  named.
- **R-04:** GIVEN the fault-test set WHEN run THEN 100% show a clear
  message or the fixed fallback and none saves a half-finished analysis.
- **R-05:** GIVEN the checklist WHEN verified against the code THEN every
  item is checked with evidence, the threat model is current, dependency
  scanning is recorded, and `gitleaks detect` is clean.
- **R-06:** GIVEN the protocol WHEN read THEN a stranger could run the
  study from it (tasks, questionnaire, timing sheet, participant bar) —
  and the report states plainly that no study has run yet.
- **R-07:** GIVEN the coverage run WHEN measured THEN the three engines
  are each at or above 80% (or the report says which is below and by how
  much), and the test inventory lists the edge + missing-data tests per
  formula and per rule.
- **R-08:** GIVEN the EDGAR client WHEN read THEN the 10 req/s limit and
  the SEC rules are shown in the code and the report cites them.
- **R-09:** GIVEN the call logs WHEN reported THEN the report shows model,
  version, tokens, response time and estimated cost per call, plus cost
  per analysis and per question (zero with the fake adapter, with the
  reason stated).
- **R-10:** GIVEN the fixed ≥20-case set WHEN run THEN 100% pass, and the
  report lists every case and which M11 test already covered it.
- **Quality bar:** `make check` exits 0 with zero warnings (counted with
  grep, including the "not wrapped in act" count, never eyeballed);
  backend pytest + frontend + mobile tests green; `gitleaks detect`
  clean; no banned wording anywhere new; every new/changed file read file
  by file; the evaluation report's every number traced to a test, a log,
  or a named BLOCKED reason.
- **Honesty bar:** no number in the report without a source; no PASS
  without a measurement; no BLOCKED without a reason and an owner. The
  report's per-NFR table is complete: 10 rows, none empty.

## Inputs and outputs (link to contracts)
Inputs: Step 5 golden fixtures (`backend/tests/fixtures/m3_golden/`,
10 companies, hand-calculated expected values); the M7 `verify_statements`
+ fake LLM adapter + `LlmCallRecord` logs; Step 4 seeded-invalid fixtures;
M11 auth tests (`backend/tests/security/test_m11_security_nfr10.py`, 23
cases); `docs/04-specs/formulas.md` and `docs/04-specs/risk-rules.md` as
the reference for the question set; `docs/05-quality/test-plan.md` and
`docs/05-quality/security-privacy.md` (threat model). Outputs: the harness
(`backend/tests/evaluation/`), the fixed sets, the evaluation report
(`docs/05-quality/evaluation-report.md`), the completed evaluation plan
(`docs/05-quality/evaluation-plan.md`), the user-study protocol
(`docs/05-quality/user-study-protocol.md`), the open-LLM comparison
protocol (`docs/05-quality/open-llm-comparison-protocol.md`).

## Harness shape (decided here)
- Home: `backend/tests/evaluation/` — a test harness, NOT a new
  user-facing module. No new endpoints, no new tables, no new migration.
- `golden_seeding.py`: load a golden fixture into rows (company,
  statements, price bars) and run validate → calculate → risk, with the
  reference date stated (2025-01-15, just after the latest fixture
  period, so VAL-009 staleness does not fire on old filing dates).
- `evaluation_env.py`: one shared fixture — Alembic-migrated SQLite DB,
  TestClient, the five seeded golden companies (AAPL, MSFT, NVDA, JNJ,
  JPM), one registered test user.
- `question_set.py`: the fixed 50-question set as data (id, company,
  question, intent, peers, source metric/rule ids). `wrong_figure_probes.py`:
  the leg-2 probe set as data. `fault_cases.py`: the NFR-4 fault inventory
  as data. `nfr10_cases.py`: the NFR-10 case inventory as data (case id,
  requirement, covering M11 test).
- `timing.py`: the timing harness (measure helper + run-conditions record).
- `test_nfr*.py`: one test file per NFR measurement, plus
  `test_harness.py` (harness self-tests — including one test that feeds
  the checker a deliberately wrong expected value and expects a FAIL,
  not a PASS).
- Numbers in answers are compared as values at the stored NUMERIC(20,6)
  precision (`values_match_at_stored_precision`), never as strings
  (Step 8, D29).

## Out of scope
New features, new screens, new endpoints, new tables. Any real LLM call,
any real price fetching, any contact with a real user. The user study
itself (protocol only), the open-LLM baseline (protocol only).
`docker compose up` on this VM. Any invented evaluation result, baseline,
participant, timing, or cost. No Yahoo Finance anywhere; no BYOK; no
project names; never edit applied migrations (0001–0005); never edit the
SRS Word file; never touch the old repo; never edit `constitution.md`,
golden expected files, or generated files.

## Open questions
- NFR targets are provisional (supervisor) — used as written, not
  re-decided here. Recorded as `TODO(supervisor)` where they bind.
- D54 (read endpoints without login — UI gate only) is reported as an
  open finding, not hidden. D59+ (this step) go to
  `docs/06-management/pending-decisions.md` §13 and to the handover
  decisions list, section D.
- See `docs/01-requirements/srs.md` section 5 and
  `docs/00-charter/understanding.md`.
