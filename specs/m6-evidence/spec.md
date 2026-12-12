# Spec: Evidence, provenance and reporting
Objective: O6   Module: M6   Status: draft

## Purpose
Record provenance for every figure, store immutable snapshots, build the
structured company analysis report (FR-9, FR-10). Most of FR-9 already
exists: M3, M4 and M5 attach an Evidence record to every figure and finding
(labels `provider_retrieved`, `system_calculated`, `rule_produced`),
snapshots are immutable, and every module's read-back selects its own
latest snapshot (EXISTS pattern). Step 8 completes and proves it: a
provenance completeness check, the structured report itself (FR-10)
assembled from the existing modules' outputs, and an evidence view per
figure. Step 8 calculates no metric, runs no rule and compares no peers —
it assembles what M3/M4/M5 already produced. No LLM calls in this step;
no `llm_generated` output (that belongs to Steps 9–10).

## Requirements

- **M6-01 (FR-10, D1):** Report shape. The report is the new shared
  contract `CompanyReport` in `backend/app/contracts/report.py`
  (contract `1.0.0`): four sections in this fixed order — metrics
  (including trends), findings, peer comparison, data-quality information.
  Each section carries a status (`available` / `not_available`), a reason,
  and its rows. A per-figure entry reuses the existing contracts
  (`MetricResult`, `RiskFinding`, `PeerMetricComparison`), each carrying
  its Evidence record and its output label — no figure is copied without
  its Evidence. Every significant figure has a stable figure id:
  `metric:{metric_id}:{period_end}` (for example
  `metric:MET-005:2024-09-30`), `finding:{rule_id}` (for example
  `finding:RULE-001`), `peer:{metric_id}` (for example `peer:MET-005`).
  No report section beyond what FR-10 asks for.
- **M6-02 (FR-10):** Report builder. The pure-assembly builder in
  `domain/report_builder.py` builds a `CompanyReport` for a company from
  the latest persisted runs of the other modules, read only through their
  public APIs — M3 `list_latest_metrics`, M4 `list_latest_findings`, M5
  `list_latest_comparison`, M2 `get_latest_report` — never from another
  module's tables or domain. M6 calculates no metric, runs no rule,
  compares no peers, and reads no filing or price row directly.
- **M6-03 (FR-9, D2):** Provenance completeness check. Before a report is
  stored, `domain/provenance.py` checks every significant figure in it.
  A significant figure is every metric result row, every finding, and
  every peer metric comparison. A figure's provenance is complete when its
  Evidence record is present and: source, filing_or_field, formula,
  version and result are all non-empty; the timestamp is present; the
  output label is one of `provider_retrieved`, `system_calculated`,
  `rule_produced`, `llm_generated`; and the result matches the figure's
  displayed value where the producing module defines one — a computed
  metric's result is `str(value)`, an unavailable metric's result is its
  status, a peer comparison's result is `str(peer_median)` when a median
  exists and its status otherwise. The match is compared as values at the
  system's stored precision (NUMERIC(20,6), Step 1), not as strings:
  Evidence records the exact computed result while the stored figure is
  that result at 6 decimal places, so "0.12" vs "0.120000" and
  "0.1111111111..." vs "0.111111" are the same stored figure; anything
  further apart is a real mismatch. (A finding's result is the rule's
  free-text result, so no value match is asserted for findings.) A figure
  with missing or incomplete provenance is listed as a `ProvenanceGap`
  (`figure_id`, `reason`) in the report's data-quality section. The
  default is stored-with-gaps-listed: the report is stored with its gaps
  listed, never silently filled in, never a guessed value.
  `TODO(supervisor)`: confirm stored-with-gaps-listed over refusing an
  incomplete report outright (D24).
- **M6-04 (FR-9, D3):** Immutable report snapshots. One completed report
  is one new snapshot id under `analysis_snapshots`, plus one row in a new
  `reports` table (Alembic migration `0004_m6_reports`: `id` = report id =
  snapshot id, `company_id`, `report_json`, `created_at`). A second run
  writes new rows under a new snapshot id, never an edit: the `ReportRow`
  ORM model in `m6_evidence/models.py` carries a `before_update` guard
  (a module-local listener — the api.py-only boundary forbids importing
  the M2 guard). The report JSON is stored exactly: Decimals are stored
  as strings and the stored report is rebuilt with
  `CompanyReport.model_validate_json`, because `StrictDecimal` rejects
  floats and `model_dump(mode="json")` would turn Decimals into floats.
  Read-back selects the latest snapshot holding report rows (EXISTS
  pattern, as M3/M4/M5 do), so a later M3/M4/M5 run never hides the
  latest report and vice versa. NOTE — conflict with the prompt's D3
  proposal: the prompt proposed reusing the existing snapshot tables with
  no new migration. That is not implementable: `analysis_snapshots` has
  no payload column and no existing table can hold an assembled report
  (its sections, figure list and completeness record), so a report could
  not be stored, read back, or traced to the data it was based on. The
  spec therefore decides a new `reports` table is required; recorded as
  D25 for the end of the project.
- **M6-05 (FR-10, D4):** Evidence view. `get_figure_evidence(db,
  company_id, report_id, figure_id)` returns the full Evidence record
  for one figure in a stored report. Lookup keys are the report id and
  the figure id (M6-01). Unknown company, unknown report, or a figure id
  that is not in the report all raise `not_found` (404); the company is
  checked before the report is loaded, so a load failure is never
  misreported as 404 (Step 6 lesson 2).
  `TODO(supervisor)`: confirm the lookup keys (D26).
- **M6-06 (FR-10, D5):** Tables and chart-ready data. The report carries
  tables for metrics (every period of the latest M3 run, ordered by
  metric id then period end), trends (`previous_value` / `change` /
  `direction` as already carried on `MetricResult`), findings and peer
  comparison, plus one chart-ready `ChartSeries` per metric with at least
  one computed value: `metric_id`, `name`, `unit`, `periods` (ascending),
  `values` (Decimal or null per period), `labels` (period-end ISO
  strings). No charting library is picked and no chart is rendered in
  this step (B8 stays open).
- **M6-07 (FR-9, FR-10):** Section order and missing-section handling.
  Sections appear in the spec's order (metrics, findings, peer
  comparison, data-quality information) with no section silently dropped.
  A section whose module has no persisted run yet is present with status
  `not_available` and a reason naming what is missing (for example "no
  persisted metric run for this company yet"). The data-quality section
  is `not_available` only when there is no persisted validation report.
- **M6-08 (FR-3, FR-4):** Validated-only input gate, fail closed. An
  unknown company raises `not_found` (404). A company with no validated
  statements raises `insufficient_data` (422) — checked through the M2
  API (`get_company`, then `list_valid_statements`) before any module
  read-back is loaded, so a load failure is never misreported as 404
  (Step 6 lesson 2). An invalid or unvalidated row is refused, never
  reported from: every figure reaches M6 only through the M3/M4/M5/M2
  public APIs, which themselves read validated rows only.
- **M6-09 (FR-22, D6):** Public API and persistence. The builder is
  exposed only through `m6_evidence/api.py` — `build_report` (assemble,
  no persistence), `build_and_persist_report` (assemble + persist,
  returns the snapshot id and the report), `list_latest_report`,
  `get_figure_evidence` — plus versioned HTTP endpoints under
  `/api/v1/evidence`: `POST /companies/{company_id}` (201, build and
  persist), `GET /companies/{company_id}` (latest persisted report),
  `GET /companies/{company_id}/reports/{report_id}/figures/{figure_id}`
  (evidence view). Standard error shape, request IDs.
  `TODO(supervisor)`: confirm the endpoint paths (D28, B14).
- **M6-10 (FR-9):** Invariant. A report never shows a figure without its
  Evidence record. Proved by a real (un-skipped) invariant test in
  `backend/tests/invariants/test_invariants.py`, in the style of the M4
  and M5 invariant tests.
- **M6-11 (NFR-7):** Coverage. Statement coverage of the report builder,
  provenance check and chart-series code is at least 80%. No LLM calls,
  no real price fetching, no Yahoo Finance anywhere in this step. Prices
  come only from stored `PriceBar` rows (fake adapter in M1, provider
  TBD).

## Acceptance criteria

- **FR-10 / Report contents (M6-01, M6-02, M6-07):** GIVEN a company
  with metrics, findings, a peer comparison and a validation report WHEN
  a report is built THEN it contains all four sections plus data-quality
  information, in the spec's order, with no section silently dropped;
  GIVEN a missing section WHEN built THEN the report says the section is
  not available with a reason.
- **FR-9 / Provenance (M6-03):** GIVEN any significant figure in a report
  WHEN inspected THEN it carries its Evidence record (provider, period,
  metric, inputs, formula, result, timestamp) and its output label
  (`provider_retrieved` / `system_calculated` / `rule_produced`); GIVEN a
  figure whose provenance is missing WHEN built THEN the report lists it
  in the data-quality section instead of inventing one.
- **FR-9 / Immutable snapshot (M6-04):** GIVEN a completed report WHEN
  stored THEN it gets a new snapshot id, its rows cannot be edited, and a
  second run writes new rows; GIVEN the latest report WHEN read back THEN
  it is the newest stored run (EXISTS pattern).
- **FR-10 / Evidence view (M6-05):** GIVEN a figure in a stored report
  WHEN its evidence view is requested THEN the full Evidence record for
  that figure is returned.
- **FR-10 / Tables and chart data (M6-06):** GIVEN a report WHEN
  inspected THEN it carries tables for metrics, trends, findings and
  peer comparison, plus chart-ready series (periods + values + labels)
  for the same data.
- **Fail closed (M6-08):** GIVEN a company with no validated data WHEN a
  report is built THEN it returns `insufficient_data` / "not available"
  with a reason, never a guessed report; GIVEN an invalid (unvalidated)
  row WHEN M6 is asked to use it THEN it is refused.
- **No invented data (M6-11):** GIVEN the test suite WHEN inspected THEN
  every fixture is either clearly synthetic ("TEST") or a real filing
  value with its source recorded; no test calls the internet or a real
  LLM.
- **Quality bar:** `make check` exits 0 with zero warnings; backend
  pytest shows the new tests passing with the old 309 still green;
  `gitleaks detect` clean; no banned wording ("US only" etc.) anywhere
  new.

## Inputs and outputs (link to contracts)
Inputs: latest persisted metric results (M3 `list_latest_metrics`),
latest persisted findings (M4 `list_latest_findings`), latest persisted
peer comparison (M5 `list_latest_comparison`), latest validation report
(M2 `get_latest_report`), company existence and validated statements (M2
`get_company`, `list_valid_statements`). Outputs: `CompanyReport` /
section models / `ChartSeries` / `ProvenanceGap`
(`backend/app/contracts/report.py`, contract `1.0.0`); persisted rows in
the new `reports` table (migration `0004_m6_reports`) under a new
`analysis_snapshots` row.

## Out of scope
Verifier/assistant (Steps 9–10 / M7–M8), UI rendering or chart
components (Step 11 / M9), evaluation (Step 12 / M10), LLM calls or
`llm_generated` output, price provider selection or fetching, changing
metric formulas, risk rules or peer logic, picking a charting library,
inventing report figures, or real-company seed data beyond the test
fixtures.

## Open questions
- D23 (handover list, section D): confirm the report shape lives as the
  new shared contract `backend/app/contracts/report.py` (M6-01).
  `TODO(supervisor)`.
- D24: confirm stored-with-gaps-listed over refusing an incomplete
  report outright (M6-03). `TODO(supervisor)`.
- D25: confirm the new `reports` table (migration `0004_m6_reports`) —
  the prompt's no-new-migration proposal is not implementable (M6-04).
  `TODO(supervisor)`.
- D26: confirm the evidence-view lookup keys (report id + figure id)
  (M6-05). `TODO(supervisor)`.
- D27: confirm the chart-ready series shape (periods + values + labels
  per metric); no charting library is picked (B8 stays open) (M6-06).
  `TODO(supervisor)`.
- D28: confirm the endpoint paths (M6-09). `TODO(supervisor)`.
- D29 (found by the Step 8 integration tests): M3/M5 Evidence results
  carry the full-precision computed value while the stored figure is
  NUMERIC(20,6), so the strings never match exactly (for example
  evidence `0.1111111111...` vs stored figure `0.111111`). M6 compares
  them as values at the stored precision. Confirm whether M3/M5 should
  quantize evidence results to the stored precision at build time so the
  strings match exactly. `TODO(supervisor)`.
- See `docs/01-requirements/srs.md` section 5 and
  `docs/00-charter/understanding.md`.

## Addendum (night run T7): evidence bundle export
Export one persisted report snapshot (the saved analysis) as JSON +
CSV: figures, formula ids/versions, inputs with source
filing/period/filed date, findings with threshold version, validation
results, data-quality report. Login required (saved-analysis rule);
no user data in the bundle; raw close never exported (D99,
calculated metrics + as-of/provider only). `scripts/recompute_from_bundle.py`
recomputes every non-price metric from bundle inputs and flags
mismatches including tampering. Report-screen download buttons EN/UR.
Benchmark reproduction guide + CITATION; licence options listed, not
chosen. Detail: `docs/04-specs/report.md` §11.
