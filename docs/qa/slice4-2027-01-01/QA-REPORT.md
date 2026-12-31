# Slice-4 fixes/parity report (2027-01-01)

Base: `overnight/2027-01-01` HEAD `3e2ea87`, ledger 363 PASS / 55 TODO /
30 BLOCKED / 4 FAIL (historical) / 31 N/A. Local commits only, nothing
pushed, sent, scraped, or paid. PSX unlicensed (no scraping), free
providers only, primary price provider TBD, no demo data, no
advice/prediction/ranking, closure candidate untouched.

## Defects fixed

| ID | Fix | Evidence |
|---|---|---|
| QA-S3-02 flaky frontend App search test | Root cause: tests typed and waited on the real 300ms search debounce plus lazy screen load against the default 1000ms async-util timeout, so parallel load timed out (839/840, passed alone). Fix is not a timeout increase: the three App search tests now submit the form, which runs the search immediately and clears the debounce timer (the same path a user pressing Enter takes). Debounce behaviour itself stays covered by SearchScreen tests. | `frontend/src/App.test.tsx` |
| QA-S3-06 search no-match vs provider-down | Search now returns an explicit `state`: `complete` / `no_match` (searched everywhere) / `degraded` / `degraded_no_match` (saved companies searched, none matched, directory down — 200 degraded empty with EN/UR notice "this does not mean the company does not exist", never fake results). 503 `provider_unavailable` only when nothing at all could be searched (local store and directory both down). Web/mobile clients carry `state`; screens show degraded-no-match wording instead of the true-empty line. OpenAPI/types regenerated. | `test_search_degradation.py` (13), web/mobile client + SearchScreen tests |
| QA-S3-07 Altman applicability + ambiguous ticker (33 eval failures) | Altman value/evidence/change questions with no stored/selected company now state the Financials exclusion (config `exclude_sectors`) and insufficient verified inputs/sector proof, EN/UR/Roman Urdu — no sector guessed for the named company, no score stated; stored-company path keeps engine not-applicable/insufficient verdicts. Ambiguous-ticker ("MS") clarification now also states the abstention (insufficient evidence, not available, no peer median/range, missing input never estimated) without weakening the no-guess rule. EV/EBITDA definitions name the abbreviation. | `test_standalone.py` regressions; eval rerun below |

## Evaluation rerun (honest)

Same 1,348-question bank, same rubric-v2 scorer, through
`POST /api/v1/assistant/ask` (`run_eval_http.py` in this folder):
**1,348/1,348 automated** (EN 674/674, UR 674/674; not_applicable
48/48; all intents full). This is template sanity only:
template-effective N=27, dev/held-out leakage audited in slice 3, and
the held-out split is **not pristine** — slice-3/4 fixes were informed
by aggregate failure patterns. It is not a model-accuracy claim and
does not close P11-040/P11-041. Human >=95% gate (P11-042) stays
BLOCKED; blind packet ratings remain empty (regenerated sample in
this folder, ratings blank).

## Parity implemented (existing backend contracts only)

Mobile (EN/UR via i18n, a11y roles/labels, 44pt targets, tests):
- Report export JSON/CSV/PDF/XLSX: authenticated `export.{format}`
  download in ReportScreen + OS share sheet (text body for JSON/CSV,
  data URI for PDF/XLSX; no native file-system library in this build,
  stated in UI note — device save proof still native-BLOCKED).
- Statements + filing-events screen (stored statements with source
  provenance; OBS-001 check with none-found range / not-available /
  events + SEC filing links), reachable from Analysis.
- Password reset request/confirm + email verify (reset never leaks
  account existence; verify does not sign in).
- History `export.json` + retention run (confirm first, provisional
  period stated) in the account panel.
- API keys list/create (plaintext once)/revoke; admin user
  list/disable for Admin role (backend enforces).
Web: API-keys panel in Profile (list/create-once/revoke), same
contract. Admin already existed on web.
Not built, documented: mobile ingest/validation operator actions —
the ingest endpoint is unauthenticated today and an operator surface
needs the recorded auth decision first; register/profile editing stay
web-only (D56). Native Android/iOS, emulator/device, Firefox/WebKit
and real screen-reader evidence remain BLOCKED, so P11-046 stays
TODO (partial) despite the code-level gaps above closing.

## Omission sweep of remaining TODO rows

Every TODO row was re-checked for a locally achievable part:
methodology rows (P04) still wait on book edition/pages and real
prices; voice rows (P09-024..026) on a chosen native library;
journeys (P09-029..044) on book pages/native devices; backup/
migration (P10-016/017) on Postgres binaries; QA rows (P11) on
human ratings, distinct-question bank, browsers/devices; thesis rows
(P12) on chapter rewrite approval and the missing SRS generator.
No further code-level part was found that does not need an external
input, licence, device, human, or supervisor decision. Partial
evidence updated for P11-040/P11-041/P11-046 and P12-003..017;
counts unchanged (363/55/30/4/31) — partial is not pass.

## Thesis

New private copy outside Git `AIDSS_Thesis_slice4_2027-01-01.docx`
(slice-3 copy and all originals preserved, sha256 recorded in the
run summary, nothing sent): Appendix I now has its own section and
running header ("Appendix I — Measured Update (1 January 2027)") and
a Table of Contents entry (p.93); Appendix H header/TOC unchanged
(p.92). LibreOffice render inspected: 110 pages, headers/footers and
printed page numbers correct, no blank page added. Chapter rewrite
still pending, so P12-003..017 stay TODO (partial).

## Gates

Focused suites first, then `make check`: backend 1,949 passed / 6 skipped, frontend 842/842,
mobile 136/136 (single invocation; exit 2 only at the drift stage
because the regenerated OpenAPI/types are uncommitted by design --
drift compares against HEAD and passes once committed, verified
after the local commit). Earlier exit-2 runs fixed at root: lint
import order, mobile set-state-in-effect, test type annotation,
architecture feature-mirror (panel moved into auth), NFR-5 exact
user-key token exemption, QA inventory regeneration (1,994 i18n
keys), ProfilePanel api-keys mock, mobile degraded-empty wording.
No masking pipelines; exit codes recorded directly.
