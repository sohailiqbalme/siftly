# Plan: Financial analysis engine

## Approach
Follow the Section 5 workflow in BOOTSTRAP.md: specify, plan, tasks, implement one
task at a time with tests, check (`make check`), update docs, open a small pull
request. Gates inside this step are superseded by Sohail's full-run instruction
(2026-12-09): build, verify the complete code, commit locally, report — do not stop
at gates, do not push.

## Design

- **Pure domain functions.** One file per group under
  `backend/app/modules/m3_analysis/domain/`: `growth.py` (MET-001–002),
  `profitability.py` (MET-003–008), `liquidity.py` (MET-009–010), `leverage.py`
  (MET-011–013), `cash_flow.py` (MET-014–016), `efficiency.py` (MET-017–019),
  `valuation.py` (MET-020–023), `named_models.py` (MET-024–026). Each file holds
  one function per formula. Functions take plain inputs (current + prior
  `FinancialStatement` item dicts, share price) and return a `Decimal` or raise
  `MetricUnavailable` (status + reason) — no I/O, no database, no HTTP inside a
  formula. Shared helpers live in `domain/inputs.py` (input lookup, average,
  zero-denominator guard) and `domain/outcome.py` (build a `MetricResult` +
  `Evidence` from a value or an unavailability).
- **Engine.** `domain/engine.py` runs all 26 formulas over validated statements:
  it takes a company, its validated statements (sorted oldest first internally;
  periods compared only within the same `period_type`, so annual and quarterly
  filings never mix) and its validated price bars, calls one formula at a time,
  attaches trends from the previous period's results (D2), and returns a list of
  `MetricResult`s. It never touches the database; the `api.py` facade loads data
  and the repository persists results.
- **Validated-data gate.** `api.py` loads the company and statements only through
  `m2_validation/api.py` (`get_company`, `list_valid_statements`,
  `list_valid_price_bars` — added in this step; M3 may import another module only
  through its `api.py`). A statement with no explicit valid status never reaches
  a formula. `api.calculate_company_metrics(db, company_id)` returns the
  `MetricResult` list; `api.calculate_and_persist_company_metrics(db, company_id)`
  also writes them (new snapshot id per run, never an edit).
- **Persistence.** `repository.py` uses SQLAlchemy Core reflection (the M1 pattern)
  to insert into `analysis_snapshots`, `evidence_records` and `metric_results`
  — inserts only, never updates, so the Step 1 immutability guard is never
  triggered. One `EvidenceRecordRow` per metric result; the snapshot id groups
  one run. Trend fields are not stored (derived from the previous period's row).
- **Trends.** `domain/trends.py`: `attach_trend(current, previous)` fills
  `previous_value` / `change` / `direction` on a computed `MetricResult` when a
  previous-period result with the same `metric_id` exists.
- **Contracts.** `MetricResult` gains three optional fields (`previous_value`,
  `change`, `direction`) with a validator enforcing the D2 rules (see spec).
  No other contract changes.
- **HTTP.** `router.py`: `POST /api/v1/analysis/companies/{company_id}` (calculate
  + persist, returns the metric list), `GET /api/v1/analysis/companies/{company_id}`
  (latest persisted results), `GET /api/v1/analysis/companies/{company_id}/metrics/{metric_id}`
  (one metric, latest period, with trend). Thin endpoints: validate schemas, call
  `api.py`, return typed schemas. Mounted in `main.py` with a domain-error
  handler like M1/M2/M11.

## Files and modules touched
- `specs/m3-analysis/` — `spec.md`, `plan.md`, `tasks.md` (this step, Phase 1).
- `backend/app/contracts/metrics.py` — D2 trend fields + validator.
- `backend/app/modules/m2_validation/api.py` — `get_company`,
  `list_valid_statements`, `list_valid_price_bars` (read-only, validated-only).
- `backend/app/modules/m3_analysis/` — `domain/` (8 group files + `inputs.py`,
  `outcome.py`, `engine.py`, `trends.py`, `errors.py`), `api.py`, `repository.py`,
  `schemas.py`, `router.py`, `models.py` (module-owned tables: none — M3 writes
  the Step 1 tables; the file records that), `README.md`.
- `backend/app/main.py` — mount the M3 router + error handler.
- `backend/tests/unit/m3_analysis/` — one test file per domain file + engine,
  api and repository tests.
- `backend/tests/golden/` — `test_m3_golden.py` + fixtures in
  `backend/tests/fixtures/m3_golden/` (one JSON per company: inputs + expected).
- `backend/tests/integration/test_m3_analysis_flow.py` — calculate + persist +
  read back end to end.
- `backend/tests/invariants/test_invariants.py` — un-skip the M3 invariant test.
- Docs: `docs/04-specs/metrics.md` (companion to the catalogue),
  `docs/03-design/api.md`, `docs/01-requirements/rtm.md`, `STATUS.md`,
  `CHANGELOG.md`, `docs/06-management/pending-decisions.md`.

## Data and contracts
Contracts in `backend/app/contracts/` (`MetricResult`, `Evidence`); module imports
only through `api.py`. Metric IDs MET-001–MET-026 from `config/metrics.yaml`
(registry test already enforces the 26 + catalogue sync).

## Errors and edge cases
- Missing input → `insufficient_data` with the missing input named in `reason`.
- Sector-excluded or no-inventory/no-receivables metric → `not_applicable`.
- Zero denominator → `insufficient_data` ("denominator is zero").
- Unvalidated/invalid statement or price bar → refused before any formula runs.
- Unknown company → 404 standard error; no stored statements → empty result list
  with no error (nothing to calculate).
- Only one period → growth/average/trend metrics are `insufficient_data`, the
  rest still calculate.
- Piotroski needs 3 periods (signal 3 compares ROA with last period's ROA);
  with fewer periods it is `insufficient_data`.
- A failed formula never aborts the run: the engine records the unavailability
  for that metric and continues with the rest.

## Test strategy (unit, golden, invariant)
- Unit: every formula — correct value (catalogue worked example as synthetic
  "TEST" inputs), missing input → `insufficient_data`, wrong company type →
  `not_applicable`, zero denominator → `insufficient_data`. One test file per
  domain file.
- Golden: one test per formula per company where the company has the inputs;
  fixtures hand-calculated from official filings (see spec D1/D4); tolerance
  written in each test.
- Invariant: un-skip `test_metric_with_missing_input_returns_not_available`.
- Integration: seed a company + validated statements + price bars in a temp DB,
  calculate + persist + read back; verify rows are immutable (update raises).

## Risks
- **Annual vs quarterly mixing.** The engine calculates one metric set per
  statement period and compares only same-`period_type` consecutive periods for
  growth/averages/trends. Mixed filing sets are out of scope for this step;
  recorded as `TODO(supervisor)` (peer year-end handling is Step 7).
- **Item-key vocabulary.** Real filings use many XBRL tags; the engine reads the
  canonical item keys in the spec table. Mapping a new tag to a key is M1 work,
  not M3 work.
- **Golden data volume.** 10 companies × ~26 metrics is a large hand-calculation
  set. Mitigation: one fixture file per company, expected values calculated once
  with independent arithmetic from the filing values, stored next to the inputs;
  each formula needs at least one golden case, not every formula on every company.
- **Share price source.** Valuation metrics need a stored price bar. Golden
  fixtures record the fiscal-year-end close with its source; the engine never
  fetches a price.
