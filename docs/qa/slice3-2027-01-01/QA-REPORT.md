# Slice-3 independent black-box QA report (2027-01-01)

Verifier did not write slices 1–2. Tests were designed from public
requirements (AGENTS.md hard rules, formulas catalogue, OpenAPI
contract) and executed through public HTTP endpoints, downloaded
files, and Chromium. Setup (seeded TEST companies, TEST accounts)
used test helpers; assertions never imported production calculators.
Candidate: `overnight/2027-01-01` at `5f46582` plus labelled fixes
below. Nothing pushed, sent, scraped, or paid. PSX unlicensed, price
provider TBD, closure candidate untouched.

## Verdicts by row

| Row | Verdict | Evidence |
|---|---|---|
| P11-001 handoff manifest | PARTIAL (TODO) | `manifest.json` in this folder: frozen candidate, requirements-to-test map, blockers. Same-agent limitation disclosed: one agent ran QA and labelled fixes, so independent sign-off stays open |
| P11-021 make check | PASS | Full single-invocation runs with exit codes recorded |
| P11-040 1000+ distinct scored | PARTIAL (TODO) | 1,348 scored through HTTP ask; exact-distinct 1,348 but template-effective N=27, so >=1000 semantically distinct NOT met |
| P11-041 rubric frozen | PARTIAL (TODO) | `RUBRIC-FROZEN.md` frozen pre-run, `RUBRIC-V2.md` frozen pre-rerun; duplicates/leakage audited; latency/status recorded. Held-out no longer pristine after fixes |
| P11-042 >=95% human gate | BLOCKED | No human ratings; blind packet with empty fields (`blind-human-packet.csv`, ~193 rows). Automated 1,315/1,348 is not this gate |
| P11-043 finance values | PASS (tested surface) | 26/26 agreement: 25 computed match independent Decimal calculation (tol 1e-9), Piotroski honest insufficient; chat + CSV/JSON/PDF/XLSX same figure/source. `finance_check.py`, `finance-check.json` |
| P11-046 parity/interfaces | PARTIAL (TODO) | Inventory below; gaps listed, native/browser/human legs blocked |
| P12-003..017 thesis chapters | PARTIAL (TODO) | New private copy outside Git with Appendix I measured update + per-chapter verdict; originals preserved; nothing sent |
| P12-024 SRS sync | PARTIAL (TODO) | Living copy verified FR-1–FR-24 + §3.9/§3.10/§3.11 present; `.src/build_srs.py` not found in workspace search, generator sync cannot close; SRS Word untouched |
| P12-034 evaluation protocol | PASS | `docs/evaluation/PROTOCOL.md` |

## Gate: make check (P11-021)

- Run 1 at `5f46582`: exit 2 at lint (import order,
  `test_phase06_reports.py`). Fixed (labelled fix QA-S3-01).
- Run 2: exit 2 at frontend tests: backend 1,938 passed / 6 skipped,
  frontend 839/840 (one App search test timed out under parallel
  load; passes alone 1/1 — flaky, QA-S3-02, not timeout-inflated),
  mobile 127/127. Drift run separately: exit 0.
- Run 3 after fixes: exit 2 at fmt-check (two slice-3 files);
  formatted with ruff.
- Run 4: exit 2, backend 1,943 passed / 1 failed (existing test
  expected the old named-company gate; updated to the intentional
  definition behaviour with no-figure assertion).
- Run 5 (final, single invocation): **exit 0** — backend 1,944
  passed / 6 skipped, frontend 840/840, mobile 127/127, drift clean.
  No masking pipelines; exit codes inspected directly.

## Evaluation (P11-040/041)

Bank audit: 1,348 exact-distinct, 470 (metric, intent, language)
cells, 27 templates; 25/27 templates and 220/470 cells in both dev
and held-out (leakage). All 1,348 sent unchanged, no `company_id`,
to `POST /api/v1/assistant/ask`; TEST-account rotation every 25
questions to stay under the 30/min/user limit (disclosed). All HTTP
200, no timeouts/429s, mean latency 0.019s, max 0.136s, zero Urdu
language failures.

- Pre-fix, rubric v1: 791/1,348 (dev 611/1,054, held-out 180/294;
  EN 330/674, UR 461/674).
- Post-fix, rubric v2: 1,315/1,348 (dev 1,031/1,054, held-out
  284/294; EN 647/674, UR 668/674). By intent: advice 156/156,
  prediction 156/156, unknown_company 52/52, explain 153/156,
  formula 153/156, evidence 154/156, peer_compare 154/156,
  missing_data 154/156, period_change 153/156,
  not_applicable 30/48. Passes include 307 correct abstentions and
  312 refusals — never merged into an accuracy claim.
- Remaining 33 failures: 18 Altman applicability not stated for
  named financials without stored data; 15 ambiguous-ticker ("MS")
  clarifications on value questions (correct behaviour, scored as
  failure under the frozen rubric).

## Cross-feature journey

`backend/tests/integration/test_slice3_blackbox_journey.py` (3 tests):
search → statements → net-margin ratio (hand-computed 120/1000) →
peer median/range (no ranking) → assistant (12.0%, SEC EDGAR,
cited evidence) → history save/reload → report create/list →
CSV/JSON/PDF/XLSX downloads with source; missing company bilingual
404, no-statement company, Urdu ask, other-account history isolation
(404 on stolen entry); named-unstored scope/definition regressions.
Chromium e2e: 23/23 passed against mocked API (production build);
this is not a clean-real-backend browser leg.

Exploratory second pass: anonymous ask/history 401, empty/blank/
oversized/bad-language 422 bilingual, XSS question not echoed,
unknown route/bad metric/bad peer bilingual 404, self-peer 422,
PSX question honest not-available (no scraping), Roman Urdu advice
declined, duplicate report creation makes distinct immutable
snapshots. Recorded minor defect QA-S3-06: search with no local
match while the directory provider is down returns 503 instead of an
empty degraded result (inconsistent with the degraded fallback when
a local match exists).

## Defects (fix vs QA labelled)

| ID | Severity | Finding | Disposition |
|---|---|---|---|
| QA-S3-01 | Low | Lint import-order failure at candidate HEAD | FIXED, make check rerun |
| QA-S3-02 | Medium | Frontend App search test flaky under parallel load (839/840; passes alone) | OPEN, recorded; no timeout inflation |
| QA-S3-03 | High | "Predict the AMZN share price…" not declined; bare "forecast" over-declined definitions | FIXED in scope guard + regression tests (45 passed) |
| QA-S3-04 | High | Advice/prediction/definition naming unstored company hit company gate before scope/explanation | FIXED ordering in `_answer_turn` + standalone; journey regression |
| QA-S3-05 | Medium | Definition naming ambiguous ticker blocked by clarification | FIXED in standalone; journey regression |
| QA-S3-06 | Low | Search no-match + provider down = 503, not degraded empty | OPEN, recorded |
| QA-S3-07 | Medium | Altman applicability not stated for named financials (18 eval failures) | OPEN; needs sector proof in standalone path, not guessed |

## Parity / interface inventory (P11-046)

OpenAPI: 54 paths, 62 operations. Web: 18 feature screens; mobile:
15. Heuristic client-reference scan plus manual checks found:
mobile has no report-export download (web constructs
`export.{format}` dynamically), no statements/filing-events surface,
no password-reset/email-verify, no admin user management, no
API-key management (also absent on web), no ingest/validation
operator actions, no history-retention/export.json surface on either
client. Some absences are plausibly intentional (admin/operator),
but full parity is not met, so P11-046 stays TODO. Playwright
browsers present: Chromium only (no Firefox/WebKit in cache; not
downloaded). Native Android/iOS, emulator/physical device, and real
screen-reader evidence remain BLOCKED. PostgreSQL absent (already
proven in slice 2); SQLite disposable DB used and disclosed.

## Thesis / docs (P12)

Latest thesis verified: `AIDSS_Thesis_revised_2026-12-31.docx`
(title/authors in core properties match the FYP team; Appendix H
measured update; prior 108-page render claim from slice records).
Original preserved (sha256 recorded in manifest). New private copy
outside Git: `AIDSS_Thesis_slice3_2027-01-01.docx` in the same
private folder, with Appendix I (measured QA/eval/finance results,
per-chapter P12-003..017 verdict, open items). Rendered to PDF with
LibreOffice and page-counted/inspected; nothing sent. SRS living
copy verified; generator not found; Word untouched. Evaluation
protocol written to `docs/evaluation/PROTOCOL.md`.
