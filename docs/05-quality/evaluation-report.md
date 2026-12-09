---
id: DOC-EVALUATION-REPORT
title: Evaluation Report (Step 12, M10)
version: 0.1
status: draft
owner: TODO(supervisor)
last_updated: 2026-12-09
---

# Evaluation Report (Step 12, M10)

## Result at a glance
The system was measured against all ten non-functional targets. Five
NFRs are measured and pass, three pass with a leg or item BLOCKED, one
is wholly BLOCKED, and one passes with an open finding. Nothing in
this report is invented: every number traces to a test run (the
`EVAL-RESULT` lines, run with `pytest -s -m evaluation`, log
`docs/05-quality/step12-eval-run-2026-12-09.txt`), to the coverage runs
(`docs/05-quality/step12-coverage-2026-12-09.txt`), or to a
named BLOCKED reason. The Step 12 numbers below are the measurement at HEAD
`2fe079e`; the committed logs are a re-run from the 2026-12-09 review loop
(see the re-run note in NFR-7). The logs are stored as `.txt` because `*.log`
is gitignored (`.gitignore` line 41).

| NFR | Target | Measured | Result | Evidence |
|-----|--------|----------|--------|----------|
| NFR-1 accuracy | 100% of ≥10 reference cases within the rounding limit | 11/11 cases, 10 companies, pass rate 1.0 | **Pass** | `backend/tests/evaluation/test_nfr1_accuracy.py`, `backend/tests/golden/test_m3_golden.py` |
| NFR-2 performance | saved report ≤5s; new analysis ≤30s; assistant p90 ≤15s | saved report max 0.016s (10 runs); new analysis max 0.066s (5 runs); assistant p90 0.040s (10 runs) | **Pass** | `backend/tests/evaluation/test_nfr2_performance.py` |
| NFR-3 faithfulness | ≥95% numbers backed; verifier catches ≥90%; ≥50% lower unsupported rate than an open LLM | leg 1: 243/243 backed (100%); leg 2: 20/20 caught (100%), 7/7 controls still supported; leg 3: no baseline run | **Pass (legs 1–2); leg 3 Blocked** | `backend/tests/evaluation/test_nfr3_faithfulness.py`, `docs/05-quality/open-llm-comparison-protocol.md` |
| NFR-4 reliability | 100% of fault tests fail closed; no unchecked analysis saved | 7/7 runnable cases fail closed; F08–F10 not run | **Pass (runnable); F08–F10 Blocked** | `backend/tests/evaluation/test_nfr4_reliability.py`, `fault_cases.py` |
| NFR-5 security | checklist verified against the code; gitleaks clean; scans in CI | 7 of 8 checks pass; API keys PARTIAL (no issue/revoke endpoint, D59) | **Pass with open finding D59** | `backend/tests/evaluation/test_nfr5_security.py`, `docs/05-quality/security-privacy.md` |
| NFR-6 usability | ≥80% of set tasks finished with no help (10–15 users) | no study run — no participants recruited | **Blocked** | `docs/05-quality/user-study-protocol.md`, `backend/tests/evaluation/test_nfr6_protocol.py` |
| NFR-7 maintainability | every formula/rule tested; ≥80% coverage; starts from the container setup | 26/26 formulas, 8/8 rules tested; coverage M3 98%, M4 95%, M5 98%; container start verified on macOS 2026-12-09 (see `docker-verification.md`), not run on this VM | **Pass; container start verified on Mac** | `backend/tests/evaluation/test_nfr7_maintainability.py` |
| NFR-8 provider compliance | SEC EDGAR ≤10 req/s, SEC rules followed | cap 10 enforced (configured 100 capped to 10); pacing 0.1s; declared User-Agent; all SEC URLs HTTPS | **Pass** | `backend/tests/evaluation/test_nfr8_compliance.py`, `docs/04-specs/data-sources.md` |
| NFR-9 cost | model/version, tokens, time and cost logged per call; cost per analysis/question reported | cost per analysis 0 (1 call, fake-llm-adapter v1.0.0, 740 tokens, 0.3 ms); cost per question 0 (0 calls, 0 tokens — a deterministic question makes no LLM call since the M03 scope-check change) | **Pass (zero, honestly)** | `backend/tests/evaluation/test_nfr9_cost.py` |
| NFR-10 account security | 100% of ≥20 login/security cases pass | 23/23 cases, 9/9 categories, 5 test functions, 5 passed | **Pass** | `backend/tests/evaluation/test_nfr10_account_security.py`, `backend/tests/security/test_m11_security_nfr10.py` |

## Conditions (shared)
- Machine: this VM — Linux 7.0.0-56-generic (x86_64, Python 3.12.3),
  SQLite file database (Alembic-migrated, per-test tmp_path), in-process
  TestClient (no real network).
- Data: the Step 5 golden fixtures (10 companies, statement items from
  official 10-K filings, hand-calculated expected values). Six
  companies seeded for the question/timing runs (AAPL, MSFT, NVDA,
  GOOGL, JNJ, JPM), reference date 2025-03-01.
- Run: `uv run pytest -q -s -m evaluation` — 31 passed, exit 0
  (`docs/05-quality/step12-eval-run-2026-12-09.txt`, sha256
  `aa383bd064e0bafb226eec4eccc3bf5dc8b478cb82e25e37a9e84fc239f73c98`).
  The harness lives in `backend/tests/evaluation/`; its self-tests
  (`test_harness.py`) prove the checker and the timing helper fail on
  purpose-built wrong inputs.

## NFR-1 — Calculation accuracy (Pass)
**Method:** the Step 5 golden tests run through the harness: 10
companies, 11 reference cases, each metric value compared with the
hand-calculated expected value within the written rounding limit
(ratios/multiples ±0.001, money MET-014/MET-015 ±0.01, Altman Z-Score
MET-025 ±0.01, Piotroski F-Score MET-024 exact). **Measured:** 11/11,
pass rate 1.0. **Evidence:** `test_nfr1_accuracy.py`,
`test_m3_golden.py`.

## NFR-2 — Performance (Pass)
**Method:** the timing harness (`timing.py`) measures, under the
conditions above: a saved report opened 10 times; a new analysis
(validate → calculate → risk → build report) run 5 times; an assistant
answer with verification run 10 times. **Measured:** saved report
min 0.011s / median 0.012s / max 0.016s (target 5s); new analysis
min 0.060s / median 0.062s / max 0.066s (target 30s); assistant
min 0.028s / median 0.030s / p90 0.040s / max 0.040s (target 15s).
These are local, in-process times on a small seeded database, not
production times — the conditions are part of the result.

## NFR-3 — AI faithfulness (Pass on legs 1–2; leg 3 Blocked)
**Method:** a fixed 50-question set (30 metric, 6 finding, 6
comparison, 4 definition, 2 summary, 2 out-of-scope), each answer
checked number by number against its own cited evidence at stored
NUMERIC(20,6) precision; 20 wrong figures planted on purpose plus 7
controls. **Measured:** leg 1 — 243/243 numbers backed (100%, bar
95%); 48 answers `llm_verified`, 2 out-of-scope questions correctly
declined, 0 intent mismatches. Leg 2 — 20/20 planted wrong figures
caught (answer switched to the deterministic fallback), 7/7 controls
still supported (bar 90%). **Leg 3 Blocked:** no open-LLM baseline
exists in this project — the comparison protocol is written
(`docs/05-quality/open-llm-comparison-protocol.md`) and the provider,
model and budget are `TODO(supervisor)` (D60). A fake baseline is
never run or called an open LLM.
**Defect found and fixed during this measurement:** RULE-007's reason
text showed "receivables grew by X while revenue grew by Y" but its
Evidence record carried only the raw values, so those two numbers had
no cited backing. The growth rates are now recorded as evidence
inputs whenever computable (regression test in
`test_rule_007_sales_cash_divergence.py`). No other rule embeds
numbers missing from its evidence.

## NFR-4 — Reliability and error handling (Pass on the runnable part; F08–F10 Blocked)
**Method:** the fault set F01–F10. **Measured:** 7/7 runnable cases
fail closed — provider down and provider 500 both return
`provider_unavailable` 503 after 3 attempts; retry-then-success
returns 200 on the 3rd attempt; invalid data fails validation and no
metric is computed from it; a tampered answer falls back and the
tampered value is never shown, and only checked answers are saved to
history; an unknown company returns `not_found` 404 and saves no
rows; an ask with no data returns `insufficient_data` 422 and saves
no history entry. **Blocked:** F08 backup restore, F09 rollback,
F10 staging — there is no backup/restore code, no rollback run and no
staging environment (owner supervisor, D63; the backup schedule is
already B13).

## NFR-5 — Security (Pass with open finding D59)
**Method:** the checklist test verifies each item against the code.
**Measured:** 7 of 8 checks pass — keys are server-side only (only
`backend/app/core/config.py` references `llm_api_key`); SEC URLs are
all HTTPS; typed schemas reject bad input (422); no personal data
reaches the LLM (proved with a RecordingAdapter: the prompt fields
are subject/question/evidence/findings only); passwords are Argon2id;
the login audit log records logins and the cookie is HttpOnly with
`SameSite=lax`; the threat model (5 actors) is current and was
reviewed 2026-12-09; pip-audit, npm audit and gitleaks run in CI;
`.env.example` values are fake. **Open finding D59:** the API-key
hash/verify helpers pass, but no issue/revoke endpoint exists, so
FR-22.4 "revocable" has no endpoint. **Open finding D62:** production
HTTPS/TLS termination is not configured in the repo
(`AUTH_COOKIE_SECURE` defaults false for local HTTP dev); the
production value is a deployment decision. Also carried: D54 (read
endpoints without login — UI gate only).

## NFR-6 — Usability (Blocked)
No study has run: no participants have been recruited, no tasks have
been attempted, no times have been recorded, no pass rate exists. The
protocol is complete (`docs/05-quality/user-study-protocol.md`): 10–15
target users, a 6-task script, an ease-of-use + trust questionnaire,
and a timing sheet (first look at a company vs the same work by hand).
Owner: supervisor (D61).

## NFR-7 — Maintainability and testability (Pass; container start Blocked)
**Method:** the test inventory plus a coverage run. **Measured:**
26/26 formulas and 8/8 rules have unit/golden tests (14 M3 + 13 M4 +
3 M5 test files); edge and missing-data cases exist, including the M3
missing-input invariant (un-skipped). Coverage from full-suite `--cov` runs (first run 521 passed, re-run
536 passed after the remaining evaluation tests were added, both exit
0; the original logs lived in ephemeral `/tmp` and are superseded by the
committed re-run below): M3 98%
(507 stmts, 10 missed), M4 95% (652, 32 missed), M5 98% (314, 7
missed) — combined 97% (1473 stmts, 49 missed), all above the 80%
bar. **Re-run 2026-12-09 (review pass 2, M37):** the evaluation suite was
re-run (`31 passed`, same result) and the full suite with coverage
(`536 passed`, exit 0) — log
`docs/05-quality/step12-coverage-2026-12-09.txt`, sha256
`214fb47f5395a2fcd312b3caec09b407c738a001368b0ecbc42b6e2e30f12cd6`.
That re-run's coverage is M3 87% (525 stmts, 70 missed), M4 95% (652, 32
missed), M5 93% (317, 22 missed) — combined 92% (1494 stmts, 124 missed).
It is **not** a new Step 12 measurement: it ran on a working tree holding
uncommitted review-loop changes to M3/M5 (bulk inserts, evidence-input
trimming), so it is not directly comparable to the Step 12 HEAD `2fe079e`
numbers above, which stand. **Blocked:** the container start —
Docker is not installed on this VM; the commands are in
`docker-compose.yml` and the run is pending on the Mac (D64).

## NFR-8 — Data-provider compliance (Pass)
**Method:** the EDGAR client re-verified from the code. **Measured:**
the rate-limit constant is 10 (a configured 100 is capped to 10);
pacing measured 0.1s between requests (fake clock); an empty
User-Agent is refused; the configured User-Agent names the project
and a contact; all three SEC URLs are HTTPS. (Step 3 verification is
recorded in `docs/04-specs/data-sources.md`.)

## NFR-9 — Cost and observability (Pass — zero, honestly)
**Method:** the M7 call logs. **Measured:** cost per analysis 0
(1 call, model `fake-llm-adapter` v1.0.0, 740 tokens, 0.3 ms); cost
per question 0 (0 calls, 0 tokens). Zero because the fake adapter
costs nothing — no price was invented. Since the M03 change (review
Round 1), a question makes no adapter call at all: the scope guard is
a keyword check and the answer is a verified draft, so the question
phase logs nothing; verification itself makes no adapter call. The
real-provider budget stays `TODO(supervisor)`.

## NFR-10 — Account security (Pass)
**Method:** a fixed 23-case set (TC-SEC-01–23) mapped to the covering
M11 tests, plus the scripting case TC-SEC-22b. **Measured:** 23/23
cases (100%, bar 100%), all 9 required categories covered; the suite
itself (`backend/tests/security/test_m11_security_nfr10.py`) runs 5
test functions, 5 passed.

## Open findings (all of them)
| # | Finding | Owner | Status |
|---|---------|-------|--------|
| D54 | Read endpoints without login (UI gate only) — carried from Step 11 | supervisor | open |
| D59 | No API-key issue/revoke endpoint; FR-22.4 "revocable" has no endpoint | supervisor | open |
| D60 | NFR-3 leg 3: baseline provider, model + version, budget | supervisor | open |
| D61 | NFR-6: user-study participants and recruitment | supervisor | open |
| D62 | Production HTTPS/TLS termination not configured in the repo | supervisor / Sohail | open |
| D63 | No backup/restore code, no rollback run, no staging environment (F08–F10) | supervisor | open |
| D64 | Docker check on the Mac (container start + `docker compose up`) | Sohail | open |
| — | NFR targets are provisional — to confirm with the supervisor | supervisor | open |

## Release checklist (what is still needed before a release)
- [ ] Docker check on the Mac (D64) — container start + `docker compose up`.
- [ ] User study run (D61) — NFR-6 is the only wholly BLOCKED NFR.
- [ ] Open-LLM comparison run (D60) — NFR-3 leg 3.
- [ ] Backup/restore + rollback + staging (D63) — NFR-4 F08–F10.
- [ ] API-key issue/revoke endpoint (D59) and production TLS decision (D62) — NFR-5 open findings.
- [ ] End-of-project session: decide the open items in `docs/06-management/pending-decisions.md` (per-step D0–D5, D9–D64, review items R01–R12, developer findings D-M01–D-M14), then make the changes for 100%.
- [ ] Final push to `sohailiqbalme/siftly` — needs Sohail's explicit yes (nothing is pushed without it).
