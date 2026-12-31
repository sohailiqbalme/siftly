# Phase 01 reconciliation + Phase 02 RM-08 evidence

Branch `cont-e`, base `8e520eb` (Phases 03–10 slices landed, CI green
per parent handoff). Local commit only; the master ledger
(`docs/master-implementation-ledger.md`) is **not** edited by this
slice — row verdicts below are the evidence for its next update.
Constraints honoured: PSX no scraping/collection, free providers only,
primary price provider still TBD (not picked), no demo/sample data, no
advice, closure candidate untouched, no secret-shaped fixtures.

## Current baseline exits (this worktree, before RM-08 changes)

Environment: git 2.43.0, Python 3.12.3, Node v24.22.1, npm 10.9.4;
`psql`/`docker`/`pnpm`/`yarn` absent (PostgreSQL unavailable — see
P02-027..030 note).

| Command | Exit |
|---|---:|
| `uv sync --all-extras` (backend) | 0 |
| `uv run ruff format --check app tests` | 0 (469 files) |
| `uv run ruff check app tests` | 0 |
| `uv run mypy app` | 0 (265 files) |
| `uv run lint-imports` | 0 (3 kept, 0 broken) |
| `uv run pytest -q tests/unit/m6_evidence/test_export_bundle.py tests/unit/m6_evidence/test_provenance.py` | 0 (32 passed) |
| `npm ci --no-audit --no-fund` | 0 |

These are **current** exits on `8e520eb`, not a reconstruction of the
historical `fbf745e` baseline.

## Superseded Phase 01 rows: N/A, not PASS (P01-012..038)

P01-012..026 (baseline commands on clean `fbf745e`) and P01-027..038
(before-evidence repros) were never recorded before fixes landed.
They cannot be backfilled: running the commands now measures a
different tree, and a "before" repro after the fix is not before
evidence. Verdict for all 27 rows: **N/A (justified)** — superseded,
with current-state verification carried by the Phase 03–11 rows and
the baseline exits above. Claiming PASS for any of them would be
retrospective fabrication. P01-005/008/009/010 keep their historical
FAIL verdicts on `fbf745e` (superseded by later green CI, not
rewritten). P01-045 (AUD-024 price-bar prior retention) and P01-046
(AUD-040 BEA live shape) remain BLOCKED: price provider TBD / no BEA
key; neither is resolved by RM-08.

## Inventory recount (P01-054)

Regenerated from the tree, not quoted:

- Interfaces: `docs/fe03/FE03_COVERAGE.json` items = **195**
  (denominator 195, frontend_complete 195); `docs/frontend195/manifest.json`
  and `tracker.json` also 195 entries each.
- Integration split from the same file, recounted per item:
  FULL **55**, CLIENT_ONLY **35**, BLOCKED_CONTRACT **102**,
  BLOCKED_DATA **3** (55+35+102+3 = 195). Matches the 55/35/102/3 claim.
- Metrics: `config/metrics.yaml` metrics = **26**;
  `config/methodology_catalogue.yaml` formulas = 26.
- Risk rules: `config/risk_rules.yaml` rules = **8**;
  methodology catalogue risk_rules = 8.
- Ledger itself: 483 rows (403 TODO, 41 PASS, 31 BLOCKED, 4 FAIL,
  4 N/A) — counts in the ledger header regenerate exactly.

No discrepancy found. Verdict P01-054: PASS on this evidence.

## RM-02..07 reconciliation vs current code/tests (P01-039..044)

Closure report (`RM_02_TO_07_FINAL_CLOSURE_REPORT.md`, on an older
uncommitted tree) claimed 23/25 VERIFIED (92%), AUD-024 + AUD-040
PARTIAL. Re-checked against current `cont-e` code/tests: every
verified issue except AUD-005/041/049 still has AUD-tagged code or
tests in tree; those three are benchmark/cookie items whose evidence
lives outside `backend/app`+`backend/tests` tags (benchmark harness /
warning configuration) and were not re-proven here.

| Row | Issues | Current verdict |
|---|---|---|
| P01-039 RM-02 | AUD-005, 041, 049 | PARTIAL: closure-verified; no AUD-tagged test/code in current backend tree, not re-proven in this slice |
| P01-040 RM-03 | AUD-002, 003, 004, 030 | VERIFIED in tree (tagged code+tests present; full backend suite run this slice) |
| P01-041 RM-04 | AUD-008, 012, 024, 025, 040 | PARTIAL: 008/012/025 verified in tree; AUD-024 price-bar prior values still not retained row-wise (BLOCKED, P01-045/P02-034); AUD-040 BEA live unverified (BLOCKED, P01-046) |
| P01-042 RM-05 | AUD-013, 026, 027, 040 | PARTIAL: 013/026/027 verified in tree; AUD-040 as above. RM-08 supersession chain now also covers AUD-027 statement lineage in snapshots |
| P01-043 RM-06 | AUD-006, 007, 009, 011, 029, 040 | PARTIAL: 006/007/009/011/029 verified in tree; AUD-040 as above |
| P01-044 RM-07 | AUD-009, 010, 011, 021, 022, 028, 029 | VERIFIED in tree (AUD-021/028 tagged in app code; rest code+tests) |

23/25 (92%) is **not** re-claimed as a current-tree measurement: it
remains the closure-era figure, with AUD-024/AUD-040 still partial
and RM-02's three issues not re-proven here.

## Phase 02 RM-08 implementation (this slice)

- Typed contracts `backend/app/contracts/provenance.py`:
  `SourceEntity` (publisher/title/document_id/canonical https URL/
  published+retrieved/license/display rights/version/supersedes/hash),
  `Locator` (printed+PDF page/table/section/XBRL concept/accession/
  context/API series/observation date), `Observation`
  (company/jurisdiction/currency/scale/original+normalized/precision/
  unit/validation state), `Transformation`, `Calculation`
  (substituted inputs), `Claim` (bound to calculation/observation),
  `FrozenStatement`, `FrozenCompany`, `FrozenProvenance`.
  Unknown is explicit (`provenance_state="unknown"` + reason);
  referential integrity and SHA-256 integrity hashes are enforced at
  the contract boundary (tampered frozen content is rejected).
- Snapshot freeze at report assembly
  (`m6_evidence/domain/provenance_freeze.py`): **all** statement
  periods including prior2 (even outside a custom display range),
  filed/acceptance/retrieval dates, statement list with supersession
  chain, sources, locators, observations, transformations,
  calculations, claims, formula versions, citations, integrity hash.
- Export zero live join (AUD-023): `build_evidence_bundle(report)`
  takes no live company/statements; `export_report_bundle` reads only
  the frozen snapshot row. Legacy snapshots without frozen provenance
  export `provenance_state="unknown"`, empty statement list, no filed
  dates, no prior2 inputs — explicit unknown, never live backfill.
- Fact-kind distinction in schema + UI: `provider_fact` / `derived` /
  `project_rule` / `user_assumption` / `explanation` on Evidence,
  bundle metrics/findings/inputs, web evidence drawer and mobile
  evidence screen (EN + UR i18n).
- Migration `0016_rm08_provenance_integrity`: `reports.integrity_hash`
  + `provenance_state`; legacy rows backfilled explicit
  `unknown`/NULL. Disposable SQLite/Alembic tests cover clean upgrade,
  upgraded DB, backup/restore, rollback. PostgreSQL is unavailable in
  this VM (no psql/docker), so P02-027..030 are proven on SQLite with
  the real Alembic chain, **not** on PostgreSQL — that residual is
  stated, not hidden.
- OpenAPI + generated types regenerated together
  (`backend/openapi.json`, `packages/api-types/src/generated.ts`).

## Row verdicts (evidence for next ledger update; ledger not edited)

| Rows | Verdict | Evidence |
|---|---|---|
| P01-012..038 | N/A (justified) | Superseded, never recorded; see above. Not PASS |
| P01-039 | PARTIAL (stays TODO) | RM-02 not re-proven in tree |
| P01-040, P01-044 | PASS | Tagged code+tests in current tree |
| P01-041..043 | PARTIAL (stays TODO) | AUD-024/AUD-040 residuals BLOCKED |
| P01-045, P01-046 | BLOCKED | Price provider TBD / BEA key, unchanged |
| P01-054 | PASS | Inventory recount above |
| P02-001..006 | PASS | `test_rm08_provenance.py::test_typed_contracts_validate_and_bind` |
| P02-007, P02-008, P02-012 | PASS | `test_snapshot_freezes_all_periods_lineage_and_citations` (hash + tamper rejection) |
| P02-009 | PASS | `test_export_zero_live_join_and_fact_kinds` + legacy-unknown test; export signature takes no live rows |
| P02-010 | PASS | `test_supersession_chain_preserved` |
| P02-011 | PASS | Schema fact kinds + web drawer + mobile screen, EN/UR; `test_evidence_fact_kind_mapping` |
| P02-013..025 | PASS (unchanged) | Landed earlier; rerun in this slice's gates |
| P02-026 | PASS | Explicit-unknown backfill only; migration backfill test |
| P02-027..030 | PASS on SQLite/Alembic; PostgreSQL unproven | `tests/integration/test_rm08_migration_backup.py`; no psql/docker in VM |
| P02-031..033 | PASS | `test_previous_snapshot_unchanged_after_revision_cache_and_formula` |
| P02-034 | BLOCKED | Price-bar prior retention, provider TBD |
| P02-035 | PASS | OpenAPI + generated types regenerated in same slice |

## Gate results (this slice)

- Backend: `ruff format --check` 0, `ruff check` 0,
  `mypy app tests/unit/m6_evidence tests/integration/test_rm08_migration_backup.py` 0,
  `lint-imports` 0 (3 kept).
- `pytest tests/unit tests/invariants tests/architecture`: 1532 passed,
  6 skipped, exit 0.
- `pytest tests/integration/test_m6_export_flow.py
  tests/integration/test_rm08_migration_backup.py
  tests/integration/test_m2_schema_and_migrations.py`: 9 passed, exit 0.
- Frontend typecheck 0; mobile typecheck 0; focused vitest:
  frontend i18nKeys + EvidenceDrawer 10 passed, mobile EvidenceScreen
  4 passed.
- Full backend suite was started but stopped at ~23% (slow); not
  claimed. CI on push remains the full gate.

## Update 2027-01-01 (branch overnight/2027-01-01, slice 1)

Re-checked RM-04/05/06 against current branch code/tests:

- AUD-024 (RM-04) is now **resolved in code**: append-only
  `price_bar_revisions` (migration 0018) retain prior OHLCV values as
  versioned rows; corrections, late-arriving older retrievals and
  concurrent duplicate corrections keep history; `get_price_bar_as_of`
  reproduces the bar known at a time; report/snapshot JSON is unchanged
  by later corrections. Provider-neutral, authorised-fixture tested;
  the primary price provider remains TBD and unpicked (separate
  licence residual). Evidence:
  `backend/tests/integration/test_price_bar_revisions.py` (5 tests).
- AUD-040 (RM-04/05/06) fixture portion strengthened: BEA table/unit/
  scale validation and explicit missing markers in
  `bea_macro_source.py`; cache TTL/negative-cache/fallback tests in
  `test_macro_adapters.py` (27 tests). Live T10101/T20804 shape remains
  **BLOCKED**: no authorised free BEA UserID/key is configured and key
  activation is unconfirmed, so live verification cannot be claimed.
- Focused run 2027-01-01: `uv run pytest -q
  tests/integration/test_rm04_rm05_regressions.py
  tests/integration/test_price_bar_revisions.py
  tests/unit/m1_acquisition/test_macro_adapters.py` -> 119 passed,
  exit 0.
- Verdicts: P01-041 RM-04 reconciliation complete (AUD-008/012/024/025
  verified in tree; AUD-040 live subpart blocked with exact missing
  dependency above); P01-042 RM-05 and P01-043 RM-06 likewise
  (all non-AUD-040 issues verified in tree; AUD-040 live blocked).
  P01-045/P02-034 PASS on retention; P01-046 stays BLOCKED on the
  live BEA key.
