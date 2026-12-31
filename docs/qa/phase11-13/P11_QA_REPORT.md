# Phase 11 — Independent QA report (2026-12-31)

Candidate: branch `cont-f` at `8e520eb` (CI green per handoff) plus this
QA/docs commit. **Same-agent limitation disclosed (P11-001):** this QA was
run by the implementing agent in a fresh read-only-first pass over the
frozen candidate, not by a separate human reviewer; oracles below are
independent recounts/recalculations, not production-code imports, wherever
stated. Blocked is never reported as passed.

## Mismatch log (P11-004)

| ID | Severity | Repro | Expected | Actual | Fix | Retest |
|---|---|---|---|---|---|---|
| QA-01 | Medium | `grep "all thresholds null" docs/01-requirements/rtm.md` | RTM matches D103 active thresholds | RTM (2026-12-09) said all thresholds null, FR-5/FR-6 | RTM updated to D103 project-defined active values, version 0.2 | grep clean; this commit |
| QA-02 | Medium | `grep "no API-key" docs/01-requirements/rtm.md` | D59 closed: issue/list/verify/revoke exist | RTM FR-22/FR-23/NFR-5 said no endpoint | RTM corrected; endpoints in inventory (auth module, 16 ops) | inventory test |
| QA-03 | Medium | Compare SRS Word v5 vs `docs/01-requirements/srs.md` sections | Living copy covers §3.9–§3.11 | §3.10 risk register missing from living copy | §6A pointer added; Word wins; AUD-042 stays open (generator not found) | section grep |
| QA-04 | Low | Internal-link audit over `docs/**/*.md` | Links resolve in any checkout | 47 `file:///Users/canopus/...` absolute links | Rewritten relative where target exists (47/47) | link audit 0 broken |
| QA-05 | Low | `docs/04-specs/formulas.md` header | Header matches RM-06 v1.1.0 content | v0.2 / 2026-12-06 header on newer content | Bumped to v0.3 / 2026-12-31 | header check |
| QA-06 | Info | First `make check` in this VM | Gates run | pytest F/E + INTERNALERROR at 62% | Root cause: `/tmp` tmpfs 100% full (512M), not code; reran with `TMPDIR` on disk | rerun below |
| QA-07 | Info | Feature-dir parity web vs mobile | Full parity claim needs evidence | Web-only: about/admin/companies/landing/onboarding/system; mobile-only: cover/more | No code change; parity gate reported PARTIAL, not passed | inventory |
| QA-08 | Low | Frontend vitest under parallel load | 835/835 | 1 test timeout (CompanyReportScreen, 5s) at 834/835 | No code change; file rerun alone 18/18 — load flake, disclosed | rerun log |

No release-blocking regression was found in the candidate itself; QA-01–05
are documentation mismatches fixed in this commit (P11-047: zero unresolved
release-blocking regressions **in scope checked**; blocked rows below stay
blocked).

## Gates evidence (P11-005–P11-021)

Environment: Python 3.12.3, Node 24.22.1, `uv sync --all-extras`,
`npm ci`. `make check` is the local subset; CI additionally runs frontend
build, Playwright, pip-audit, npm audit, gitleaks (Makefile header).

| Gate | Result | Evidence |
|---|---|---|
| Format (005) | PASS | ruff format: 470 files already formatted; prettier in make check |
| Lint (006) | PASS | ruff: all checks passed; eslint web+mobile in make check |
| Type (007) | PASS | mypy: no issues in 432 source files; tsc web+mobile |
| Import boundary (008) | PASS | lint-imports: 3 contracts kept, 0 broken |
| Unit (009) | PASS (sharded) | backend pytest 1,856 passed + 6 skipped (all 1,862 collected, run by directory in parallel shards; single-process run exceeded VM time, see 021); frontend vitest 834/835 with 1 timeout under parallel load (QA-08), failed file rerun 18/18 alone; mobile vitest 116/116 (29 files) |
| Property (010) | PARTIAL | No hypothesis/property suite exists; invariant + golden + architecture tests are the substitute — not claimed as property testing |
| Integration (011) | PASS (offline) | backend/tests/integration flows inside pytest run; no live provider |
| Contract (012) | PASS | OpenAPI/types drift check in make check; inventory recount test added |
| Migration (013) | PARTIAL | Migrations 0001–0015 inventoried, schema tests in pytest; disposable-PostgreSQL run not repeated here (P11-022 blocked) |
| Regression (014) | PASS | Full suites rerun on candidate + this commit; QA-01–05 fixes are docs-only |
| Accessibility (015) | PARTIAL | 13 axe test files + keyboard/focus tests pass in jsdom; screen-reader evidence BLOCKED (030) |
| Security (016) | PASS (offline) | backend/tests/security + evaluation NFR-5/NFR-10 in pytest; no live third-party testing |
| Dependency (017) | PARTIAL | pip-audit: no known vulnerabilities; npm audit blocked locally (registry policy 403 on audit endpoint, not a vulnerability finding); CI runs both |
| Secret (018) | PASS (local grep) | No key-shaped literals; no `.env`/key/docx tracked (only `rm02-dummy-credentials` fixtures); gitleaks is CI-only here |
| Production build (019) | PASS | `npm run build --workspace=frontend` exit 0 (chunk-size warning only) |
| E2E (020) | PARTIAL | Playwright Chromium 13/13 passed (intercepted `/api/**`); Firefox/WebKit BLOCKED (025/026) |
| make check (021) | PARTIAL | Every constituent gate passed (fmt-check, lint, typecheck, import-linter, methodology-check, sharded tests, drift exit 0), but not as one uninterrupted `make check` invocation: first run invalidated by full /tmp (QA-06), second killed during single-process backend pytest (7% in ~9 min on shared CPU) and completed via shards. CI on push is the exact single-gate proof |

## Interface inventory reconciliation (P11-023)

`scripts/qa_phase11_inventory.py` → `interface-inventory.json`, recounted
independently by `backend/tests/unit/test_phase11_qa_inventory.py`:
50 paths / 57 operations (GET 30, POST 24, DELETE 2, PATCH 1); by module
auth 16, evidence 9, acquisition 7, assistant 6, peers 5, analysis/risk/
validation/explain 3 each, health 2. Roles: anonymous (public cover/docs/
health), User, Admin (admin-only user list/disable). 22 tables, migrations
0001–0015. i18n: EN 1,922 keys = UR 1,922, 0 missing/extra/empty, 14
identical values (names/numbers/formulas). Test files: backend 164,
frontend 67, mobile 29. No advice/prediction/trading endpoint exists
(asserted in the inventory test).

## Layout / theme / language / parity / states (027–029, 031–035, 039)

Evidence is jsdom component tests + CSS, **not** browser/device renders
(024–026, 030, 036–038 BLOCKED: no browser/device/screen-reader/native
evidence producible in this VM; not passed by proxy).

- Narrow/wide (027/028): PARTIAL — breakpoints at 560/640/700/780/820/930/
  1100px plus forced-colors and reduced-motion in `frontend/src/index.css`;
  component tests pass; no viewport render evidence.
- Keyboard (029): PASS (jsdom) — skip-link focus, `?` shortcuts sheet with
  Esc, dialog focus trap/return, retry focus restoration tests.
- Light/dark (031/032): PASS (jsdom) — default dark, switch to warm-stone
  light and back, appearance-setting tests web + mobile theme tokens.
- EN (033) / UR RTL (034): PASS — key parity above; Urdu RTL switch,
  localized headline, Urdu error message with request ID, Urdu date/currency
  formatting tests.
- Web parity (035) / gate 046: PARTIAL — shared API/i18n/types and matching
  feature dirs for analysis/assistant/auth/company/docs/evidence/learn/
  legal/market/peers/saved/search/settings/shell/sources; web-only and
  mobile-only dirs listed in QA-07; native parity unverified.
- States (039): PASS (jsdom) — loading skeleton (aria-busy), empty, stale
  labelling, partial macro, restricted/denied, error + request ID, retry
  without focus loss or duplicate mutation, offline banner, rate-limit
  wait, success paths; FE-04 recovery tests per surface.

## Evaluation 1,000+ (040–045)

Protocol: `docs/evaluation/v1/` (rubric RUBRIC-V1 frozen before run,
manifest sha256 `0c1104eb…d45c7` re-verified against questions file,
held-out = sha256(id) mod 5). Re-run 2026-12-31, byte-identical results:
1,348 distinct ids and questions; dev 1,054 / held-out 294; EN 674 / UR 674;
intents 156 each ×8 + not-applicable 48 + unknown-company 52; deterministic
classifier 1,348/1,348. **Template sanity only — not accuracy, no LLM, no
human ratings.** Balance limits: single-turn template questions, US-ticker
set, no market/expertise/multi-turn/retrieval balance; latency/recall/
citation/relevance not recorded because nothing generative was scored
(041 PARTIAL). Gate 042 (≥95% relevant+correct): BLOCKED, not measurable,
ratings not fabricated. Gate 043 (100% displayed values vs independent
expected): PARTIAL — golden independent-calculator tests cover the fixture
set, not every displayed value. Gate 044 (100% traceability incl. book
pages): BLOCKED on lawfully accessible edition/pages (003). Gate 045 (zero
fabricated citations/disclosures/internal labels/unnecessary company
gates): PASS in scope checked — standalone assistant endpoint exists
(no company gate), no advice/prediction endpoints, citation mapping marks
inaccessible pages blocked rather than inventing them.

## Row verdicts P11-001–047

PASS: 002 (independent recounts/oracles), 004, 005, 006, 007, 008, 009,
011, 012, 014, 016, 018, 019, 023, 029, 031, 032, 033, 034, 039, 045, 047.
PARTIAL: 001 (same-agent disclosed), 010, 013, 015, 017, 020, 021, 027,
028, 035, 040, 041, 043, 046.
BLOCKED: 003, 022 (PSX licence + disposable PostgreSQL), 024, 025, 026,
030, 036, 037, 038, 042, 044.
