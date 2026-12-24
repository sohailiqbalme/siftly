# RM-02 to RM-07 — Final Report

**Date:** 2026-12-23  
**Starting revision:** audit baseline `e32e7b5`; RM-01 + migrations 0011/0012 + benchmark results committed as `5475237` and `2600d95` (`main` HEAD at final phase).  
**Final revision:** `main` @ `2600d95` with the RM-02..RM-07 implementation **uncommitted** (164 paths at final-phase start: 149 modified, 15 untracked; final-phase documentation/artifacts added on top — see Files section). Nothing committed, pushed or deployed; no `.env` edit; no provider credits used.  
**Production readiness:** not claimed. Postgres execution, BEA live verification, D103 thresholds, golden-diff review and commit decision remain open (Table F).

## Executive summary

RM-02..RM-07 addressed 25 audit issues (counting shared AUD-009/011/029/040 once): 18 verified locally, 7 partial locally with named blockers. Benchmark integrity and AI critical fixes (RM-02/03) are verified with a byte-identical reproducible deterministic benchmark (62/62 automatic, 0 unsupported, 3 manual). Database and provider work (RM-04/05) is implemented and SQLite/fake-transport verified, but Postgres 18 execution and BEA live shapes are unverified in this environment. Financial correctness and risk/peer analysis (RM-06/07) are verified locally except legacy duration-unknown statements; golden AMZN/MSFT/NVDA expected values changed under independent calculation and await owner review; D103 risk thresholds remain null awaiting the supervisor. Cross-module integration (197 tests) and full suites pass as detailed in Table C; the only aggregate-gate failure is the drift step's git-diff-against-HEAD on intentionally uncommitted generated files, with regeneration byte-identical.

## Table A — Milestone summary

| Milestone | Title | Issues | Outcome (local, uncommitted) | Doc |
|---|---|---|---|---|
| RM-02 | Benchmark Integrity | AUD-005, AUD-041, AUD-049 | AUD-005 verified, AUD-041 verified, AUD-049 verified | `RM-02_BENCHMARK_INTEGRITY.md` |
| RM-03 | AI Critical Fixes | AUD-002, AUD-003, AUD-004, AUD-030 | AUD-002 verified, AUD-003 verified, AUD-004 verified, AUD-030 verified | `RM-03_AI_CRITICAL_FIXES.md` |
| RM-04 | Database Integrity | AUD-008, AUD-012, AUD-024, AUD-025, AUD-040 (cache part) | AUD-008 partial, AUD-012 partial, AUD-024 partial, AUD-025 partial, AUD-040 partial | `RM-04_DATABASE_INTEGRITY.md` |
| RM-05 | Provider Reliability | AUD-013, AUD-014, AUD-026, AUD-027, AUD-040 (BEA/unsigned parts) | AUD-040 partial, AUD-013 partial, AUD-014 verified, AUD-026 verified, AUD-027 verified | `RM-05_PROVIDER_RELIABILITY.md` |
| RM-06 | Financial Correctness | AUD-006, AUD-007, AUD-009, AUD-011, AUD-029, AUD-040 (Piotroski part) | AUD-040 partial, AUD-006 verified, AUD-007 partial, AUD-009 verified, AUD-011 verified, AUD-029 verified | `RM-06_FINANCIAL_CORRECTNESS.md` |
| RM-07 | Risk and Peer Analysis | AUD-009, AUD-010, AUD-011, AUD-021, AUD-022, AUD-028, AUD-029 | AUD-009 verified, AUD-010 verified, AUD-011 verified, AUD-021 verified, AUD-022 verified, AUD-028 verified, AUD-029 verified | `RM-07_RISK_AND_PEER_ANALYSIS.md` |

## Table B — Issue coverage

| Milestone(s) | Issue | Severity | Status | Evidence (short) |
|---|---|---|---|---|
| RM-02 | `AUD-005` | P1 | verified (local, uncommitted) | Provider credentials blanked in-process, deterministic-only M7, network guard (connect/connect_ex/sendto/sendmsg/DNS); validated --out/--questions; atomic no-overwrite answers+metadata; per-row execution_mode/answer_mode; metadata git/tree/runner v3/scorer v2/dataset+fixture SHA-256/adapter none/provider_calls=0/tokens=0/cost=0. |
| RM-02 | `AUD-041` | P2 | verified (local, uncommitted) | Scorer v2: repeated supported values supported (A05, A11 unsupported=0); each other claim judged on company/metric/period/duration/currency/unit/scale/sign/value incl. |
| RM-02 | `AUD-049` | P3 | verified (local, uncommitted) | Already fixed at HEAD; verified 18 passed under -W error::DeprecationWarning (RM-02 checkpoint).. |
| RM-03 | `AUD-002` | P1 | verified (local, uncommitted) | Every default-adapter generation (explain, assistant, line-item, follow-up, summary, unmatched, failover/retries within one generation) acquires exactly one quota unit before first provider attempt; counting semantics documented in llm_quota.py; failed/blocked count, deterministic/injected acquire nothing, exhausted returns deterministic fallback with no provider call. |
| RM-03 | `AUD-003` | P1 | verified (local, uncommitted) | required_notes carried through prompt, omitted notes re-added as plain statements, complete final text re-verified, else deterministic fallback carrying the notes. |
| RM-03 | `AUD-004` | P1 | verified (local, uncommitted) | Non-stock query guard + scope guard run before financial routing/evidence loads; strong off-topic/personal patterns win over financial words (EN/UR/mixed); unmatched falls back to unmatched_text, never summary, on no-LLM/quota/provider-failure paths.. |
| RM-03 | `AUD-030` | P2 | verified (local, uncommitted) | Line items use LLM-or-fallback path; _verify passes per-evidence periods; *_source stripped in matching and not verifier observations; verification period/duration/metric/currency/scale/sign aware (wrong variants block).. |
| RM-04 | `AUD-008` | P1 | partial (local, uncommitted) | Migration 0012 period_type + 0013 duration_kind; app writes/reads both; trends never mix annual/quarterly/cumulative/point-in-time/unknown; ambiguous legacy stays NULL. |
| RM-04 | `AUD-012` | P1 | partial (local, uncommitted) | Migration 0011 widens to 1000/1000/256; max-size round-trip + explicit over-limit rejection tests. |
| RM-04 | `AUD-024` | P2 | partial (local, uncommitted) | Versioned statement rows + supersession + cutoff selection (no future leakage), identical re-ingest idempotent, snapshots retain original evidence; ORM before_update/before_delete; Postgres triggers in 0013 with SET LOCAL bypass. |
| RM-04 | `AUD-025` | P2 | partial (local, uncommitted) | 0013 lineage/risk/peer/price uniqueness, snapshot user FK ON DELETE SET NULL, composite indexes, OHLC-envelope + vocabulary CHECKs, Numeric(38,12) metric/peer + Numeric(28,8) OHLC with deterministic quantization (ROUND_HALF_UP, 12dp) and fit validation, fail-closed preflight. |
| RM-04/RM-05/RM-06 | `AUD-040` | P2 | partial (local, uncommitted) | Permanent _TABLE_CACHE eliminated M1-M6 (fresh reflection, live-DDL test); unsigned items documented per item, no blind abs(); Piotroski signal 5/7 fixed in RM-06. |
| RM-05 | `AUD-013` | P1 | partial (local, uncommitted) | Per-source cache, TTL by failure class (permanent/rate-limit/auth/quota configurable in config/providers.yaml), single-flight, recovery tests; backend codes rate_limited/authentication_failed/quota_exhausted. |
| RM-05 | `AUD-014` | P1 | verified (local, uncommitted) | Duplicate identity instrument+date+provider+basis (version = correction counter), exact-occurrence flagging; VAL-015 signed-swing scope with zero/small/large/multiplier tests. |
| RM-05 | `AUD-026` | P2 | verified (local, uncommitted) | Decimal-safe JSON (parse_float=Decimal), 64 MiB config body cap, timeout/bounded retries/Retry-After, pacing <=10 req/s, per-archive-chunk isolation+alignment+dedupe+truncation flag, provenance log (URL/status/bytes/SHA-256/time). |
| RM-05 | `AUD-027` | P2 | verified (local, uncommitted) | 10-K/A + 10-Q/A parsed and versioned via RM-04 lineage; no 1970/fabricated dates, missing report/filing date skips+flags; period_start/acceptance_at/retrieved_at explicit-or-None; filing_events list items accepted, OBS-001 scope retained. |
| RM-06 | `AUD-006` | P1 | verified (local, uncommitted) | config/sic_sectors.yaml v1.1.0 canonical sectors, ranges/exact/description; JPM/BAC 6021 and GS/MS 6211 Financials, MET-025 not_applicable; explicit Unknown; empty psx_sector extension; sector_classification.py strict validation. |
| RM-06 | `AUD-007` | P1 | partial (local, uncommitted) | Per-item durations contract+parser+migration 0014; standalone derivation Q2=H1-Q1, Q3=9M-H1 compatible-only with evidence; cumulative withheld -> insufficient_data. |
| RM-06/RM-07 | `AUD-009` | P1 | verified (local, uncommitted) | Consecutive-only prior/prior2/trends (annual 300-430d, quarterly 60-120d), gap reasons named, QoQ/YoY/annual/cumulative distinct; RULE-005 gap-aware consecutive runs + threshold distance same counting; M4 prior only when consecutive.. |
| RM-07 | `AUD-010` | P1 | verified (local, uncommitted) | RULE-007 legs evaluate independently; missing receivables named not-judged, cash leg still fires.. |
| RM-06/RM-07 | `AUD-011` | P1 | verified (local, uncommitted) | All-26 formula edge audit: positive-denominator conventions, tax rate [0,1] no clamp, prior-loss growth uncomputed, loss numerators compute; RULE-003 negative/zero equity fires threshold-free; boundary equality never fires; missing never favourable. |
| RM-07 | `AUD-021` | P2 | verified (local, uncommitted) | Per-peer unit/currency/duration/period/formula-version/quote-date eligibility; dimensionless not rejected for currency; monetary mismatch not_comparable with reason; no invented FX.. |
| RM-07 | `AUD-022` | P2 | verified (local, uncommitted) | Partial peers: missing peer excluded with reason, median/range over eligible >= config min_peers (never reduced), counts/reasons/values/periods preserved, persistence reconstruction tested.. |
| RM-07 | `AUD-028` | P2 | verified (local, uncommitted) | RULE-008 provider_disabled/missing_credentials = not_configured; unavailable/stale/invalid/corrupt = data_quality. |
| RM-06/RM-07 | `AUD-029` | P2 | verified (local, uncommitted) | Formula version 1.1.0 config/metrics.yaml SSOT; config/validation.yaml + config/peers.yaml (v1.1.0) new; risk threshold config enabled/sector/unit/source/range validation, D103 nulls preserved, test_only labelled; M8 suggested count from config; invalid config fails closed; snapshots retain version.. |

Shared issues (AUD-009, AUD-011, AUD-029, AUD-040) counted once above; AUD-040 remains partial solely because BEA live verification is pending. AUD-014 was implemented under RM-05 although roadmap 18 does not list it there (deviation, recorded).

## Table C — Test execution (final phase, this tree)

| Suite | Command | Exit | Result |
|---|---|---|---|
| make check (aggregate) | `make check` | 2 | fmt-check, lint, typecheck, import-linter, backend+frontend+mobile tests all passed; final drift step exited 1 (make exit 2) ONLY because git diff --exit-code compares regenerated OpenAPI/types against HEAD and those files carry the uncommitted RM-02..07 changes. Regeneration was byte-identical (openapi.json SHA-256 15f2d55b... and generated.ts 52468060... unchanged before/after), so there is no generator drift. On a committed tree this step is expected to pass; not claimed as passed here. |
| Backend pytest (full) | `cd backend && uv run pytest -q (via make check)` | 0 | 1683 passed, 6 skipped in 238.84s. All 6 skips are docker-compose-CLI-absent infra tests (verified separately: test_infra_config.py 3 passed, 6 skipped). Skipped is not passed. |
| Frontend Vitest | `npm test --workspace=frontend (via make check)` | 0 | 60 test files, 380 tests passed. One React act(...) warning in SearchScreen test stderr; test passed. Warning recorded, not hidden. |
| Mobile Vitest | `npm test --workspace=mobile (via make check)` | 0 | 28 test files, 111 tests passed (jsdom + reactNativeMock; native android/ios projects absent, AUD-018 untouched). |
| Format | `ruff format --check + prettier --check (via make check)` | 0 | 433 backend files already formatted; all Prettier workspaces clean. |
| Lint | `ruff check + eslint frontend/mobile (via make check)` | 0 | All checks passed. |
| Typecheck | `mypy strict + tsc frontend/mobile (via make check)` | 0 | mypy: no issues in 396 source files. Frontend/mobile tsc clean. |
| Import-linter | `uv run lint-imports (via make check)` | 0 | 3 contracts kept, 0 broken (245 files, 681 dependencies). |
| Cross-module integration M1-M8 (+M11) | `uv run pytest -q -rs tests/integration` | 0 | 197 passed in 121.73s, 0 skipped. Covers M1 acquisition/filing-events/price-macro, M2 validation/repository/schema-migrations, M3 analysis, M4 risk, M5 peers (+M5/M6 repo-none), M6 evidence/export, M7 explain-verify, M8 assistant, M11 auth/api-keys, review2 bundle/headers, RM-04/05 regressions. No downstream cross-module defect found in this run. |
| Golden tests | `uv run pytest -q -m golden` | 0 | 12 passed, 1677 deselected. |
| Independent golden calculator | `m3_golden_calc.py --check <each of 10 fixtures>` | 0 | All 10 CHECK OK (aapl, amzn, bac, cat, ge, googl, jnj, jpm, msft, nvda). Note: invoking --check without a fixture argument exits 2 with usage; per-fixture invocation is the correct form. |
| Benchmark reproducibility | `run_deterministic.py --out /tmp/... x2 + score_answers.py x2` | 0 | Both runs 65 answers, 62/62 automatic + strict, 0 unsupported, 3 manual; answers/scores byte-identical to recorded sheet. |
| Playwright smoke | `npm run test:e2e --workspace=frontend` | 0 | 11 passed (chromium). API routes mocked; no live backend/Postgres/nginx exercised. Build warnings: chunk >500 kB, SystemPages dynamic/static import. |
| Frontend production build | `npm run build --workspace=frontend` | 0 | tsc + no-sample gate + vite build passed; same chunk-size warnings. |
| OpenAPI/types drift | `make drift (regenerate + git diff vs HEAD)` | 1 | Regeneration byte-identical (hashes unchanged); git diff vs HEAD non-empty due to uncommitted contract changes. Generator drift: none. Committed-tree drift: unverified until commit. |
| Docker compose config | `docker compose config` | 127 | BLOCKED: docker not installed in this VM (command not found). Compose validity on this tree unverified here; RM-01B verified compose on another machine at e32e7b5-era tree, not re-claimed for this tree. |
| Postgres 18 migration/trigger execution | `n/a` | blocked | BLOCKED: no Docker/psql in VM. SQLite-only verification; see RM-04 doc. |
| git diff --check | `git diff --check` | 2 | Fails only on CRLF line endings in docs/benchmark/results/deterministic_answer_sheet.csv and deterministic_scores.csv (132 lines). No other whitespace errors. |

Intermittent failures: none observed in final-phase runs. Warnings observed and not hidden: React `act(...)` warning (SearchScreen test, passed), Vite chunk-size and dynamic/static import warnings (build passed), CRLF `git diff --check` failure on benchmark CSVs.

## Table D — Benchmark before/after

| Measure | Audit baseline (e32e7b5, docs/audit/14) | HEAD 2600d95 recorded sheet | Final phase (2 fresh runs) |
|---|---|---|---|
| Runner safety | Ignored `--out`, hit live `.env` LLM keys (AUD-005); CSV restored | Isolated runner committed | Isolated; 0 provider calls/tokens/cost; network guard on |
| Automatic pass | 62/62 reported but contaminated by live keys; 2 strict flags | 62/62 | 62/62 both runs |
| Strict pass / unsupported | 2 strict flags (scorer repeat false positives) | 62/62 strict, 0 unsupported | 62/62 strict, 0 unsupported |
| Manual rows | C03/C06/C08 | C03/C06/C08 | C03/C06/C08 (human review pending) |
| Answer modes | Not recorded per row | deterministic_fallback/scope_declined/unavailable recorded | 59 / 4 / 2, byte-identical answers+scores to recorded sheet |
| Formula version | pre-1.1.0 | 1.1.0 (MSFT Piotroski 5->6) | 1.1.0 |

No percentage improvement is claimed: the audit-baseline run was not a valid deterministic measurement (live keys), so before/after pass-rate comparison would be invented precision. Counts only.

## Table E — Financial verification

| Area | Verification | Result |
|---|---|---|
| Golden fixtures (10 companies) | Independent calculator `--check` per fixture + golden suite | 10/10 CHECK OK; 12 golden tests passed; AMZN/MSFT/NVDA expected changed (owner review pending) |
| Formula edges (26 formulas) | Hand-computed regression matrix `test_rm06_rm07_regression.py` + unit suites | Negative/zero denominator, tax-rate, prior-loss, loss-numerator conventions verified locally |
| Named models | Piotroski 5/7, Altman sector exclusion (JPM/BAC/GS/MS Financials) | Verified locally; Visa Unknown by design; split data absent limits signal 7 proof |
| Durations/gaps | Standalone-quarter derivation, gap-safe priors/trends, RULE-005 | Verified locally; legacy duration-unknown partial |
| Risk rules (8) | Rule unit + integration suites, explicit finding status | Verified locally; D103 thresholds null (supervisor) |
| Peers | Eligibility, partial peers, min_peers, currency/unit/duration checks | Verified locally; median/range only, no FX invented |
| Precision | Numeric(38,12)/(28,8), deterministic quantization, fit validation | SQLite-verified; Postgres unverified |

## Table F — Outstanding decisions and blockers

| ID | Type | Item | Why open | Next step |
|---|---|---|---|---|
| BLK-01 | external | Postgres 18 execution unverified (migrations 0011-0014, triggers, FK, varchar, Numeric) | No Docker/psql in VM | Run upgrade/downgrade/trigger/FK/precision matrix on disposable Postgres 18 before release/commit claim of DB safety. |
| BLK-02 | external | BEA live table verification (T10101/T20804) | Key activation + live call not done; fixture-only | Activate BEA key, run live shape check, record evidence; AUD-040 stays partial until then. |
| BLK-03 | decision | D103 risk thresholds null | Supervisor decision pending; no values invented | Supervisor sets thresholds in config/risk_rules.yaml; then re-run risk suites + benchmark. |
| BLK-04 | decision | Golden expected AMZN/MSFT/NVDA changed | Do-not-touch files; independent-calc verified but needs owner review | Sohail reviews golden diff before any commit. |
| BLK-05 | external | Live SEC submissions check (OBS-001/amendments) and live LLM behaviour | No live calls in scope (no credits) | Optional controlled live smoke with approval; fake-transport/controlled-adapter evidence stands meanwhile. |
| BLK-06 | decision | C03/C06/C08 manual benchmark rows | Human judgement required | Human sign-off recorded in deterministic_manual_review.md. |
| BLK-07 | external | Docker compose config + real-stack E2E on this tree | Docker absent in VM | Verify on Docker machine (RM-14 real-stack E2E). |
| BLK-08 | decision | Commit/push of 164+ uncommitted paths | Explicit per-item approval required; nothing committed/pushed/deployed in RM-02..07 | Sohail review then explicit commit instruction; drift step then re-run on committed tree. |

## Cross-module integration (M1→M8)

Existing integration suites were run as the pipeline check: `tests/integration` 197 passed, 0 skipped, covering M1 acquisition/filing-events/price-macro → M2 validation/repository/schema → M3 analysis → M4 risk → M5 peers → M6 evidence/export → M7 explain-verify → M8 assistant, plus M11 auth/api-keys and RM-04/05 regressions. Import direction enforced by import-linter (3 contracts kept). No downstream cross-module defect was found in this run. Limits: SQLite not Postgres, mocked/fake providers, Playwright mocks all API routes — real-stack (FastAPI+PG18+nginx+web+mobile) E2E remains RM-14 and is not claimed.

## Per-milestone sections

### RM-02 — Benchmark Integrity (`RM-02_BENCHMARK_INTEGRITY.md`)

- Runner isolation: credentials blanked in-process, M7 deterministic_execution, network guard; validated --out/--questions/--help (duplicate IDs/columns, missing fields, language, UTF-8, .csv, no history overwrite); atomic answers+metadata pair (fsync + hard-link, rollback on metadata failure).
- Scorer v2 repeat/company/metric/duration/currency/unit/scale/sign checks; regression matrix for repeat, unsupported, wrong year/metric/company/duration/currency, percent-vs-decimal, millions-vs-billions, negative, zero-vs-missing, EN/UR, embedded/multiple claims, dates+figures.
- Final-phase reproducibility: 2 fresh deterministic runs to scratch, scored; answers and scores byte-identical to each other and to the recorded sheet (answers SHA-256 5b70eee9724985748e567d26f92ff59b25498965b6aad06c882d348b4444a3f5; scores c85564004e844636d6390309b49f7f448b5932affed30185d53e59cfb5512529); 62/62 automatic + strict, 0 unsupported, C03/C06/C08 manual, answer modes 59 deterministic_fallback / 4 scope_declined / 2 unavailable, provider_calls/tokens/cost 0. Earlier RM-02 checkpoint: 3 runs + dummy-credentials run identical normalized hash c33d9e98... (pre-RM-06 formula version).
- Limit: C03/C06/C08 remain human manual review; not counted as automatic passes.
- Limit: Newly discovered (final phase): generated benchmark CSVs use CRLF, so git diff --check exits 2 on those 132 lines only. Recorded history left byte-preserved; fix runner lineterminator + regenerate only on explicit approval.

### RM-03 — AI Critical Fixes (`RM-03_AI_CRITICAL_FIXES.md`)

- Quota on every default-adapter path, one unit per generation incl. failover/retries; exhausted -> deterministic fallback, no provider call.
- required_notes (premise correction, missing-data, applicability, conflict) survive LLM path or force fallback; final text re-verified.
- Guard before routing; unmatched never dumps summary. Line items aligned to LLM-or-fallback; period-aware verification; *_source stripped.
- Previously failing benchmark rows A03 A12 A20 C01 C02 C04 C05 C09 C10 D03 D05 D12 pass; honest answer_mode labelling corrected in stale tests (deterministic answers no longer labelled llm_verified; genuine failover tests still assert llm_verified).
- Limit: No live LLM calls were made in verification (controlled adapters only, no credits); live-provider behaviour unverified.
- Limit: AUD-031/032/045/046/051 (Urdu/Roman-Urdu scope, semantic verifier, bounds, prompt delimiters, ANSWER/CONFLICT/ABSTAIN) remain RM-09, untouched.

### RM-04 — Database Integrity (`RM-04_DATABASE_INTEGRITY.md`)

- Migrations 0011 (evidence 1000/1000/256) and 0012 (metric period_type, ambiguous legacy NULL) verified, not redone; 0013 adds statement lineage/versioning, metric duration_kind, risk period_type, snapshot user FK SET NULL, uniqueness, CHECKs, composite indexes, Numeric(38,12)/(28,8), Postgres immutability triggers with SET LOCAL bypass; fail-closed preflight; downgrade refuses data-losing steps.
- App writes/reads period_type+duration_kind, trends never mix; restatements versioned with supersession/cutoff; ORM before_delete added; permanent table caches eliminated M1-M6.
- Decimal quantization at build time so value = evidence result = stored figure; persistence validates exact fit, fails closed; no silent DB rounding.
- SQLite migration verification: fresh head, upgrade from 0010 with representative data, ambiguous backfill NULL, clean downgrade/re-upgrade, preflight-blocker and downgrade-refusal paths.
- Limit: Postgres 18 execution UNVERIFIED: no Docker/psql in this VM. Triggers, FK, varchar enforcement and Numeric behaviour must be verified on disposable Postgres 18 before release. SQLite results do not claim production safety.
- Limit: Price-bar corrections bump version in place; prior values not retained row-wise.

### RM-05 — Provider Reliability (`RM-05_PROVIDER_RELIABILITY.md`)

- Macro per-source cache, TTL by failure class in config/providers.yaml, single-flight, only expired sources refetch.
- SEC client Decimal-safe, body-capped, paced, chunk-isolated, provenance-logged; fake-transport acceptance matrix.
- Amendments versioned; fabricated dates removed; filing_events list items; exact duplicate identity; VAL-015 signed-swing scope.
- BEA tables config-driven; unsigned-item sign semantics documented per item; OpenAPI + generated types regenerated.
- Limit: BEA NOT live-verified (fixture/docs only; key activation + live shape check pending). Live SEC check not run.
- Limit: Frontend labels for rate_limited/authentication_failed/quota_exhausted still fall back to unknown.
- Limit: Primary price provider still TBD (not picked); Tiingo backup only; no thresholds invented.

### RM-06 — Financial Correctness (`RM-06_FINANCIAL_CORRECTNESS.md`)

- SIC canonical sectors v1.1.0; JPM/BAC/GS/MS Financials; Altman MET-025 not_applicable; explicit Unknown; PSX extension empty by design.
- Per-item durations + migration 0014; standalone-quarter derivation compatible-only with evidence; cumulative withheld -> insufficient_data.
- Gap-safe priors/trends/growth; all-26 formula edge conventions; Piotroski signal 5 original leverage (LT debt/avg assets), signal 7 split-factor aware, annual-only; catalogue example 7->8; formula version 1.1.0 config SSOT.
- Golden expected changed for AMZN/MSFT/NVDA only, recomputed with independent calculator; final phase re-ran calculator --check on all 10 fixtures (all CHECK OK) and golden suite 12 passed. Benchmark regenerated under formula 1.1.0 (MSFT Piotroski 5->6 on A05/D05), 62/62.
- Limit: Golden expected files are normally do-not-touch: AMZN/MSFT/NVDA changes flagged for Sohail review before any commit.
- Limit: Legacy statements without durations pass as unknown; Visa 7389 Unknown by design; split handling needs split data.

### RM-07 — Risk and Peer Analysis (`RM-07_RISK_AND_PEER_ANALYSIS.md`)

- 8 risk rules audited with explicit finding status (triggered/not_triggered/insufficient_data/not_configured/not_applicable/data_quality/cannot_judge); RULE-003 negative-equity, RULE-005 gap-aware, RULE-007 independent legs, RULE-008 provider-state distinction; boundary equality never fires; missing never favourable.
- Peer eligibility per peer; partial-peer comparison; min_peers from config/peers.yaml never reduced; currency/unit/duration/period/formula-version/quote-date checks; median/range only, no ranking, no invented FX.
- Threshold config metadata/range/enabled/sector validation; D103 thresholds remain null (supervisor decision), test_only labelled; no threshold values invented.
- Limit: D103 risk thresholds still null awaiting supervisor; rules depending on them cannot fully judge in production configuration.
- Limit: Unit coverage at RM-06/07 checkpoint: M3 87%, M4 81%, M5 66% (unit+regression runs; repository/api paths covered by integration suites). Coverage figures are checkpoint-reported, not re-measured in final phase.

## Partial / blocked (consolidated)

- Partial issues: AUD-008, AUD-012, AUD-024, AUD-025, AUD-040, AUD-013, AUD-007 (see Table B evidence).
- Blocked verification: Postgres 18 execution, docker compose config, BEA live, live SEC/LLM (Table F).

## Newly discovered in final phase

- Benchmark generated CSVs are CRLF; `git diff --check` exit 2 on those 132 lines only. Recorded history preserved byte-for-byte; runner lineterminator fix + regeneration needs explicit approval (would change recorded hashes).
- Frontend build warnings (chunk >500 kB; SystemPages dynamic+static import) and one React `act(...)` test warning; all suites still pass.
- `m3_golden_calc.py --check` without a fixture argument exits 2 (usage); per-fixture form passes all 10. Documentation nit only.
- No new functional cross-module defect found by integration/full suites.

## Files created/modified (summary)

- At final-phase start: 164 paths (149 modified, 15 untracked) across backend (141), docs (14), config (6), packages (1), STATUS.md, CHANGELOG.md. Tracked diff: 149 files, +5983/−1823 lines (pre-final-phase).
- Untracked implementation files include migrations 0013/0014, `decimal_precision.py`, `statement_lineage.py`, `validation_config.py`, `sector_classification.py`, `durations.py`, `peers_config.py`, `config/peers.yaml`, `config/validation.yaml`, and RM-02/03/04/05/06/07 regression test files.
- Final phase created: 6 milestone docs + this report in `docs/remediation/`, 10 JSON artifacts in `docs/remediation/artifacts/`; updated `RM_02_TO_07_PROGRESS.md` final checkpoint, `STATUS.md`, `CHANGELOG.md`, and audit register statuses (`docs/audit/17_COMPLETE_ISSUE_REGISTER.md`, `docs/audit/issues.json`) only where verified/partial, preserving historical finding text.
- Exact final `git status` counts are recorded in the progress-file final checkpoint and the parent report (documentation additions change the count).

## Migrations and rollback

| Migration | Change | Rollback |
|---|---|---|
| 0011_evidence_capacity | Evidence text widths 1000/1000/256 | Downgrade narrows widths; data-losing if values exceed old widths — verify on disposable PG18 first |
| 0012_metric_period_type | metric_results.period_type, ambiguous legacy NULL | Downgrade drops column (loses period identity) |
| 0013_rm04_integrity_versioning | Statement lineage/versioning, duration_kind, risk period_type, FK SET NULL, uniqueness/CHECKs/indexes, Numeric precision, PG immutability triggers | Downgrade refuses data-losing steps; trigger bypass `SET LOCAL aidss.immutable_bypass='on'` for recovery; PG execution unverified |
| 0014_rm06_item_durations | Per-item statement durations | Downgrade drops duration metadata (standalone derivation then unavailable) |

All migration verification is SQLite-only in this environment. Do not apply to a production database on this evidence alone.

## Formula / risk / provider / API changes

- Formula: version 1.1.0 (`config/metrics.yaml` SSOT); edge conventions, gap/duration rules, Piotroski/Altman fixes; `docs/04-specs/formulas.md` synced.
- Risk: explicit finding status + duration; RULE-003/005/007/008 fixes; threshold config validation; D103 nulls preserved; `docs/04-specs/risk-rules.md` synced.
- Provider: macro TTL-by-failure-class + new reason codes; SEC Decimal/bounded/paced/chunk-isolated; amendments; BEA config-driven (fixture-only); price provider still TBD.
- API/contracts: period_type/duration_kind/status/formula_version and related fields added; OpenAPI + generated types regenerated byte-identically in final phase; assistant/explanation/report specs synced. Frontend labels for new macro codes pending.

## Remaining warnings and technical debt

- CRLF benchmark CSVs (`git diff --check`); build chunk warnings; React act warning.
- AUD-015/016/018/020/023/031-039/042/044-053 remain open under RM-08..RM-14; not touched here.
- Coverage checkpoint figures (M3 87%, M4 81%, M5 66% unit+regression) not re-measured in final phase.
- Mobile native projects absent (AUD-018); real-stack E2E absent (RM-14).

## Deviations from roadmap

- AUD-014 implemented under RM-05 though roadmap 18 lists RM-05 as AUD-013/026/027/040.
- AUD-040 split across RM-04/05/06 as roadmap allows; remains partial (BEA live).
- Golden expected files changed (normally do-not-touch) under independent calculation; flagged for owner review, uncommitted.
- `make check` drift step cannot pass on an uncommitted tree by construction; byte-identical regeneration used as drift evidence instead, without claiming the step passed.

## Recommended RM-08 scope (exact)

Per roadmap 18 stage 7 (Evidence Integrity, prerequisites RM-04+RM-06, est. 1–2 days):
- AUD-023: freeze `prior2` and full provenance inside snapshots; zero live M2 join on export (`export_report_bundle` must not query live statements).
- AUD-034: escape `"-"` (and audit `item.value`) in `export_csv.py` `_safe_cell`.
- AUD-048 (evidence-relevant subset only; remainder stays RM-11): tighten `check_evidence`.
- Acceptance: snapshot export byte-stable after later restatement/ingest; CSV formula-injection matrix incl. `-`, `=`, `+`, `@`, tab/CR prefixes; evidence-check negative tests; full backend + integration + benchmark reproducibility re-run; no threshold/provider/golden changes.
- Before or alongside RM-08, clear Table F blockers that gate any release claim: disposable-Postgres-18 migration/trigger matrix, BEA live check after key activation, D103 supervisor thresholds, golden-diff review, C03/C06/C08 human sign-off, commit decision. RM-08 itself must not be used to claim production readiness.
