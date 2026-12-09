# Plan: Evidence, provenance and reporting
## Approach
Follow the Section 5 workflow in BOOTSTRAP.md: specify, plan, tasks, implement one task
at a time with tests, check (`make check`), update docs, open a small pull request.
Phase order: (1) report contract (`backend/app/contracts/report.py`) + domain
(`figure_ids.py`, `chart_series.py`, `provenance.py`, `report_builder.py`,
`errors.py`) with unit tests; (2) migration `0004_m6_reports` + `models.py`
(ReportRow + immutability guard) + `repository.py` (reflection, EXISTS
read-back) with persistence tests; (3) `api.py` + `schemas.py` + `router.py`,
mount in `main.py`, regenerate OpenAPI + shared types; (4) integration tests
(end to end + interleave vs M3/M4/M5 + evidence view + 404/422) and the
un-skipped M6 invariant test; (5) docs + RTM + CHANGELOG + STATUS +
pending-decisions + handover decisions list; (6) full verification
(`make check`, pytest, gitleaks, banned-wording sweep, coverage).

## Files and modules touched
- `specs/m6-evidence/spec.md`, `plan.md`, `tasks.md` (this step, in place).
- New: `backend/app/contracts/report.py`; `backend/app/modules/m6_evidence/domain/`
  (`report_builder.py`, `provenance.py`, `chart_series.py`, `figure_ids.py`,
  `errors.py`); `backend/alembic/versions/0004_m6_reports.py`.
- Changed: `backend/app/modules/m6_evidence/` (`api.py`, `router.py`,
  `schemas.py`, `models.py`, `repository.py`, `README.md`);
  `backend/app/main.py` (mount router + `ReportDomainError` handler).
- Tests: `backend/tests/unit/m6_evidence/` (new folder, one test file per
  source file), `backend/tests/integration/test_m6_evidence_flow.py`,
  `backend/tests/invariants/test_invariants.py` (new M6 invariant test),
  `backend/tests/integration/test_m2_schema_and_migrations.py` (0004
  upgrade/downgrade cycle).
- Docs: `docs/04-specs/report.md` (new companion), `docs/03-design/api.md`,
  `docs/03-design/database.md`, `docs/01-requirements/rtm.md`,
  `docs/06-management/pending-decisions.md`, `STATUS.md`, `CHANGELOG.md`,
  `~/workspace/your_files/fyp-handover/DECISIONS-FOR-END-OF-PROJECT.md`
  (section D, D23–D28).

## Data and contracts
- New shared contract `backend/app/contracts/report.py` (contract `1.0.0`,
  `STRICT_FROZEN_CONFIG`): `CompanyReport` with four section models
  (`MetricsSection`, `FindingsSection`, `PeerSection`,
  `DataQualitySection`), each with `status` (`available` /
  `not_available`), `reason`, and rows; `ChartSeries` (periods + values +
  labels per metric); `ProvenanceGap` (`figure_id`, `reason`). Sections
  reuse `MetricResult`, `RiskFinding`, `PeerComparison`,
  `DataQualityReport` — no figure is copied without its Evidence.
- Figure ids (M6-01): `metric:{metric_id}:{period_end}`,
  `finding:{rule_id}`, `peer:{metric_id}`.
- Storage: one `reports` row per run (`id` = report id = snapshot id,
  `company_id`, `report_json`, `created_at`) under a new
  `analysis_snapshots` row; Decimals stored as strings inside
  `report_json`, rebuilt with `CompanyReport.model_validate_json`
  (`StrictDecimal` rejects floats, so `model_dump(mode="json")` cannot
  round-trip). Repository uses SQLAlchemy Core reflection (as M3/M5 do),
  inserts only, never updates.
- M6 reads every figure through the M3/M4/M5/M2 public APIs only
  (`list_latest_metrics`, `list_latest_findings`,
  `list_latest_comparison`, `get_latest_report`, `get_company`,
  `list_valid_statements`). Import direction allows m6 → m5, m4, m3, m2.

## Errors and edge cases
- Unknown company → `not_found` (404); company with no validated
  statements → `insufficient_data` (422); both checked before any module
  read-back is loaded (Step 6 lesson 2).
- A module with no persisted run yet → its section is `not_available`
  with a reason naming what is missing; the report is still built and
  stored. A company with validated data but no runs at all builds a
  report whose four sections are all `not_available` (plus its gaps).
- A figure with missing/incomplete provenance → listed in
  `provenance_gaps`, never invented, never silently filled.
- Unknown report id or figure id in the evidence view → `not_found`
  (404). Company checked before the report is loaded.
- A second build writes new rows under a new snapshot id; an in-place
  UPDATE of a `reports` row raises the immutability guard.
- Chart series: only metrics with at least one computed value get a
  series; unavailable periods carry `null` values.
- `model_validate_json` on a stored report must reproduce the built
  report exactly (Decimal-exact round-trip test).

## Test strategy (unit, golden, invariant)
- Unit: builder (assembly, fixed section order, missing-section handling,
  figure ids, ordering of metric rows); provenance (complete pass;
  missing evidence; empty source/formula/result; computed-metric
  result mismatch; peer median/status result match; findings exempt from
  the value match); chart series (periods ascending, nulls for
  unavailable periods, no series for never-computed metrics); figure ids;
  contract (frozen/strict, Decimal rejection of floats).
- Integration (Alembic-migrated SQLite, seeded TEST companies +
  statements + price bars, validated, M3/M4/M5 persisted first): POST
  builds + persists, GET reads the same report back (Decimal-exact);
  second POST writes a new snapshot id; interleave test — an M3/M4/M5
  run after a report run (and vice versa) hides neither module's latest;
  evidence view per figure (metric, finding, peer); unknown company 404,
  no-statements 422, unknown report/figure 404; report with no prior runs
  has all sections `not_available`; immutability — UPDATE attempt raises;
  migration 0004 upgrade/downgrade/upgrade cycle.
- Invariant: a report never shows a figure without its Evidence (real
  test, not skipped).
- No golden tests: M6 calculates nothing, so there is nothing to
  hand-calculate. Coverage of builder/provenance/series code ≥ 80%.

## Risks
- The `reports` table is a new migration: the chain order and the
  downgrade must work (tested by the migration cycle test). The D3
  conflict (prompt proposed no new migration) is recorded in the spec and
  as D25 — the spec's decision stands unless the supervisor rules
  otherwise.
- Decimal round-trip through JSON: `model_dump(mode="json")` loses
  exactness (floats), so the repository must use the
  `default=str` + `model_validate_json` path; a round-trip test pins it.
- Shared-snapshot read-back: the EXISTS pattern must be used from the
  start, with the interleave regression test (Step 6 lesson 1).
- Validate-before-load ordering in `api.py` and in `get_figure_evidence`
  (Step 6 lesson 2).
