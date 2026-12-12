---
id: DOC-EVALUATION-REPORT
title: Evaluation Report (Step 12, M10)
version: 0.1
status: draft
owner: TODO(supervisor)
last_updated: 2026-12-13
---

# Evaluation Report (Step 12, M10)

## Result at a glance
The system was measured against all ten non-functional targets. Five
NFRs are measured and pass, three pass with a leg or item BLOCKED, one
is wholly BLOCKED, and one passes with an open finding. Nothing in
this report is invented: every number traces to a test run (the
`EVAL-RESULT` lines, run with `pytest -s -m evaluation`), to the
coverage run, or to a named BLOCKED reason. The logs are stored as
`.txt` because `*.log` is gitignored (`.gitignore` line 41).

**Re-measurement 2026-12-13 (night run T2):** the numbers below are
the current measurement. Evaluation run at HEAD `4e10aea` (app code
identical to `d74624d`, tag `night-T1-done`; the commit adds only the
two T2 evaluation tests): `docs/05-quality/night-t2-eval-2026-12-13.txt`,
sha256 `e0d9a129656e9cb5eb6eee33fdb9ee3d4ad9b5f27f7db703eab1a9787eb37d3d`,
34 passed, exit 0. Coverage run at HEAD `d74624d`:
`docs/05-quality/night-t2-coverage-2026-12-13.txt`, sha256
`e47a170ced6153c118fdaad6e5e3f2633bec6bb72f5390f9b8c9b549484bd35a`,
1142 passed, exit 0. The Step 12 measurement (HEAD `2fe079e`, logs
`step12-eval-run-2026-12-09.txt` / `step12-coverage-2026-12-09.txt`)
is kept in the before/after table after the NFR sections; no NFR
changed pass/blocked status between the two measurements.

| NFR | Target | Measured | Result | Evidence |
|-----|--------|----------|--------|----------|
| NFR-1 accuracy | 100% of ≥10 reference cases within the rounding limit | 11/11 cases, 10 companies, pass rate 1.0 | **Pass** | `backend/tests/evaluation/test_nfr1_accuracy.py`, `backend/tests/golden/test_m3_golden.py` |
| NFR-2 performance | saved report ≤5s; new analysis ≤30s; assistant p90 ≤15s | saved report max 0.023s (10 runs); new analysis max 0.020s (5 runs); assistant p90 0.031s (10 runs) | **Pass** | `backend/tests/evaluation/test_nfr2_performance.py` |
| NFR-3 faithfulness | ≥95% numbers backed; verifier catches ≥90%; ≥50% lower unsupported rate than an open LLM | leg 1: 104/104 backed (100%); leg 2: 20/20 caught (100%), 7/7 controls still supported; T2 synthetic planted displayed-text cases 9/10 caught (wrong-period missed, see NFR-3); leg 3: no baseline run | **Pass (legs 1–2); leg 3 Blocked** | `backend/tests/evaluation/test_nfr3_faithfulness.py`, `docs/05-quality/open-llm-comparison-protocol.md` |
| NFR-4 reliability | 100% of fault tests fail closed; no unchecked analysis saved | 7/7 runnable cases fail closed; F08–F10 not run | **Pass (runnable); F08–F10 Blocked** | `backend/tests/evaluation/test_nfr4_reliability.py`, `fault_cases.py` |
| NFR-5 security | checklist verified against the code; gitleaks clean; scans in CI | 7 of 8 checks pass; API keys PARTIAL (no issue/revoke endpoint, D59) | **Pass with open finding D59** | `backend/tests/evaluation/test_nfr5_security.py`, `docs/05-quality/security-privacy.md` |
| NFR-6 usability | ≥80% of set tasks finished with no help (10–15 users) | no study run — no participants recruited | **Blocked** | `docs/05-quality/user-study-protocol.md`, `backend/tests/evaluation/test_nfr6_protocol.py` |
| NFR-7 maintainability | every formula/rule tested; ≥80% coverage; starts from the container setup | 26/26 formulas, 8/8 rules tested; coverage M3 98%, M4 97%, M5 99% (combined 98%); container start verified on macOS 2026-12-09 (see `docker-verification.md`), BLOCKED on this VM (no Docker) | **Pass; container start verified on Mac** | `backend/tests/evaluation/test_nfr7_maintainability.py` |
| NFR-8 provider compliance | SEC EDGAR ≤10 req/s, SEC rules followed | cap 10 enforced (configured 100 capped to 10); pacing 0.1s; declared User-Agent; all SEC URLs HTTPS | **Pass** | `backend/tests/evaluation/test_nfr8_compliance.py`, `docs/04-specs/data-sources.md` |
| NFR-9 cost | model/version, tokens, time and cost logged per call; cost per analysis/question reported | cost per analysis 0 (1 call, fake-llm-adapter v1.0.0, 487 tokens); cost per question 0 (0 calls, 0 tokens — a deterministic question makes no LLM call since the M03 scope-check change) | **Pass (zero, honestly)** | `backend/tests/evaluation/test_nfr9_cost.py` |
| NFR-10 account security | 100% of ≥20 login/security cases pass | 23/23 cases, 9/9 categories, 5 test functions, 5 passed | **Pass** | `backend/tests/evaluation/test_nfr10_account_security.py`, `backend/tests/security/test_m11_security_nfr10.py` |

## Conditions (shared)
- Machine: this VM — Linux 7.0.0-56-generic (x86_64, Python 3.12.3),
  SQLite file database (Alembic-migrated, per-test tmp_path), in-process
  TestClient (no real network).
- Data: the Step 5 golden fixtures (10 companies, statement items from
  official 10-K filings, hand-calculated expected values). Six
  companies seeded for the question/timing runs (AAPL, MSFT, NVDA,
  GOOGL, JNJ, JPM), reference date 2025-03-01.
- Run: `uv run pytest -q -s -m evaluation` from `backend/` — 34
  passed, 1110 deselected, exit 0, HEAD `4e10aea`
  (`docs/05-quality/night-t2-eval-2026-12-13.txt`, sha256
  `e0d9a129656e9cb5eb6eee33fdb9ee3d4ad9b5f27f7db703eab1a9787eb37d3d`).
  Coverage: full backend suite with `--cov` on M3/M4/M5 — 1142
  passed, exit 0, HEAD `d74624d`
  (`docs/05-quality/night-t2-coverage-2026-12-13.txt`, sha256
  `e47a170ced6153c118fdaad6e5e3f2633bec6bb72f5390f9b8c9b549484bd35a`).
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
min 0.013s / median 0.015s / max 0.023s (target 5s); new analysis
min 0.018s / median 0.019s / max 0.020s (target 30s); assistant
min 0.018s / median 0.020s / p90 0.031s / max 0.031s (target 15s).
These are local, in-process times on a small seeded database, not
production times — the conditions are part of the result.

## NFR-3 — AI faithfulness (Pass on legs 1–2; leg 3 Blocked)
**Method:** a fixed 50-question set (30 metric, 6 finding, 6
comparison, 4 definition, 2 summary, 2 out-of-scope), each answer
checked figure by figure against its own cited evidence — exact at
stored NUMERIC(20,6) precision, or exactly a canonical plain display
form of the evidence value in its unit/currency/metric context; 20
wrong figures planted on purpose plus 7 controls. **Measured:**
leg 1 — 104/104 displayed figures backed (100%, bar 95%), 0 unbacked.
The denominator is not comparable with Step 12's 243: answers now use
plain display forms and latest-period summaries, and the harness now
counts displayed figure spans instead of decimal tokens; the backed
rate is 100% in both measurements. Leg 2 — 20/20 planted wrong
figures caught (answer switched to the deterministic fallback), 7/7
controls still supported (bar 90%).
**T2 synthetic planted displayed-text cases (2026-12-13, test-only,
labelled synthetic):** 10 planted errors in the displayed words of a
`number` statement whose structured value stayed honest — wrong unit,
wrong currency, wrong period, flipped sign, 1000x scale, another
company's figure, invented percent, invented multiple, number in
words, Urdu numeral. **9/10 caught** (blocked, so the planted text is
never displayed); 3/3 correct-form controls stayed supported. The
miss is **wrong period**: a correct figure labelled with an earlier
period-end date passes, because dates are masked as references before
the quantity scan and metric Evidence carries no period-end input for
the verifier to check against. Recorded as an open finding below, not
fixed in T2 (it needs a period provenance decision, not a test
change). A spelled-out number in a `plain` statement is likewise not
detected (the number-in-words case is caught only because a `number`
statement with no verified figure in its text fails closed).
**Reproducibility (T2):** the same deterministic question ("What is
the net margin of AAPL in 2024?") asked 5 times gave identical
figures every time (mode `llm_verified`, figures `['24.0%']`). **Leg 3 Blocked:** no open-LLM baseline
exists in this project — the comparison protocol is written
(`docs/05-quality/open-llm-comparison-protocol.md`) and the provider,
model and budget are `TODO(supervisor)` (D60). A fake baseline is
never run or called an open LLM.
**Defect found and fixed during the Step 12 measurement:** RULE-007's reason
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
**Measured:** 7 of 8 checks pass — provider keys are server-side only (no legacy `llm_api_key`; no
web/mobile/API use); SEC URLs are
all HTTPS; typed schemas reject bad input (422); no personal data
reaches the LLM (proved with a RecordingAdapter: the prompt fields
are subject/question/evidence/findings/language/evidence_context
only); passwords are Argon2id;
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
**Method:** the test inventory plus a coverage run. **Measured
2026-12-13:** 26/26 formulas and 8/8 rules have unit/golden tests
(17 M3 + 14 M4 + 4 M5 test files); edge and missing-data cases exist,
including the M3 missing-input invariant. Coverage from the full-suite
`--cov` run at HEAD `d74624d` (1142 passed, exit 0; log
`docs/05-quality/night-t2-coverage-2026-12-13.txt`, sha256
`e47a170ced6153c118fdaad6e5e3f2633bec6bb72f5390f9b8c9b549484bd35a`):
M3 98% (643 stmts, 15 missed), M4 97% (657, 21 missed), M5 99%
(343, 5 missed) — combined 98% (1643 stmts, 41 missed), all above the
80% bar. Step 12 measured M3 98% (507, 10), M4 95% (652, 32), M5 98%
(314, 7), combined 97% (1473, 49); coverage rose on a larger code
base. **Container start:** verified on macOS 2026-12-09
(`docker-verification.md`); on this VM it is BLOCKED — Docker is not
installed here, so the 2026-12-13 run could not repeat it (D64).

## NFR-8 — Data-provider compliance (Pass)
**Method:** the EDGAR client re-verified from the code. **Measured:**
the rate-limit constant is 10 (a configured 100 is capped to 10);
pacing measured 0.1s between requests (fake clock); an empty
User-Agent is refused; the configured User-Agent names the project
and a contact; all three SEC URLs are HTTPS. (Step 3 verification is
recorded in `docs/04-specs/data-sources.md`.)

## NFR-9 — Cost and observability (Pass — zero, honestly)
**Method:** the M7 call logs. **Measured:** cost per analysis 0
(1 call, model `fake-llm-adapter` v1.0.0, 487 tokens); cost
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

## Before / after (Step 12, 2026-12-09 → T2 re-measurement, 2026-12-13)
| NFR | Step 12 (HEAD `2fe079e`) | T2 (HEAD `d74624d`/`4e10aea`) | Change |
|-----|--------------------------|------------------------------|--------|
| NFR-1 | 11/11, pass rate 1.0 | 11/11, pass rate 1.0 | none |
| NFR-2 | saved max 0.016s; new max 0.066s; assistant p90 0.040s | saved max 0.023s; new max 0.020s; assistant p90 0.031s | all pass with wide margins; saved-report max +0.007s is timing noise at this scale |
| NFR-3 leg 1 | 243/243 backed (100%) | 104/104 backed (100%) | rate unchanged; denominator not comparable (plain display forms + span counting, see NFR-3) |
| NFR-3 leg 2 | 20/20 caught, 7/7 controls | 20/20 caught, 7/7 controls; plus T2 synthetic planted displayed-text 9/10 (wrong-period missed) | new gap measured, not a regression |
| NFR-3 leg 3 | Blocked (D60) | Blocked (D60) | none |
| NFR-4 | 7/7 runnable; F08–F10 Blocked (D63) | 7/7 runnable; F08–F10 Blocked (D63) | none |
| NFR-5 | 7/8, open D59 (+D62, D54) | 7/8, open D59 (+D62, D54) | none |
| NFR-6 | Blocked (D61) | Blocked (D61) | none |
| NFR-7 | M3 98% / M4 95% / M5 98%, combined 97% | M3 98% / M4 97% / M5 99%, combined 98% | improved on a larger code base |
| NFR-8 | cap 10, pacing 0.1s, UA, HTTPS | cap 10, pacing 0.1s, UA, HTTPS | none |
| NFR-9 | cost 0 / 0, 740 tokens | cost 0 / 0, 487 tokens | none (token count follows the shorter plain summary) |
| NFR-10 | 23/23, 9/9 categories | 23/23, 9/9 categories | none |
| Evaluation suite | 31 passed | 34 passed (32 pre-T2 + 2 T2 tests) | — |
| Backend suite (coverage run) | 536 passed | 1142 passed | — |

No NFR regressed in pass/blocked status. The one new adverse finding
is the wrong-period displayed-text gap (NFR-3), which was previously
unmeasured rather than previously passing.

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
| — | Wrong-period displayed text passes the verifier (T2 planted case, 2026-12-13): dates are masked as references and metric Evidence has no period-end input to check against; needs a period-provenance decision | team | open |
| — | NFR targets are provisional — to confirm with the supervisor | supervisor | open |

## Release checklist (what is still needed before a release)
- [ ] Docker check on the Mac (D64) — container start + `docker compose up`.
- [ ] User study run (D61) — NFR-6 is the only wholly BLOCKED NFR.
- [ ] Open-LLM comparison run (D60) — NFR-3 leg 3.
- [ ] Backup/restore + rollback + staging (D63) — NFR-4 F08–F10.
- [ ] API-key issue/revoke endpoint (D59) and production TLS decision (D62) — NFR-5 open findings.
- [ ] End-of-project session: decide the open items in `docs/06-management/pending-decisions.md` (per-step D0–D5, D9–D64, review items R01–R12, developer findings D-M01–D-M14), then make the changes for 100%.
- [ ] Final push to `sohailiqbalme/siftly` — needs Sohail's explicit yes (nothing is pushed without it).
