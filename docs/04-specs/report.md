---
id: DOC-REPORT-SPEC
title: Evidence and Reports Specification (M6)
version: 0.1
status: draft
owner: TODO(supervisor)
last_updated: 2026-12-09
---

# Evidence and Reports Specification (FR-9, FR-10, O6)

> Living specification for Step 8 (`M6`). Source spec: `specs/m6-evidence/spec.md`.
> Rule source: FR-9 and FR-10 in `docs/01-requirements/srs.md` — the only rule
> source. No report section is implemented unless the SRS asks for it. Most of
> FR-9 already existed before this step (M3, M4 and M5 attach an Evidence
> record to every figure, snapshots are immutable, read-backs use the EXISTS
> pattern); this step completes and proves it with a provenance completeness
> check, the structured report, and an evidence view per figure.

## 1. Report shape (D1, FR-10)

The report is the shared contract `CompanyReport`
(`backend/app/contracts/report.py`, contract `1.0.0`): four sections in this
fixed order — metrics (including trends), findings, peer comparison,
data-quality information. Each section carries a status (`available` /
`not_available`), a reason, and its rows. A per-figure entry reuses the
existing contracts (`MetricResult`, `RiskFinding`, `PeerMetricComparison`),
each carrying its Evidence record and its output label — no figure is copied
without its Evidence. Every significant figure has a stable figure id:
`metric:{metric_id}:{period_end}` (for example
`metric:MET-005:2024-09-30`), `finding:{rule_id}` (for example
`finding:RULE-001`), `peer:{metric_id}` (for example `peer:MET-005`).
Section validators enforce the shape: an `available` section carries rows,
a `not_available` section carries no rows and explains why in `reason`;
`provenance_complete` is False exactly when gaps are listed.

## 2. Report builder (FR-10)

`domain/report_builder.py` is pure assembly: it builds a `CompanyReport`
from the latest persisted runs of the other modules, read only through their
public APIs — M3 `list_latest_metrics`, M4 `list_latest_findings`, M5
`list_latest_comparison`, M2 `get_latest_report` — never from another
module's tables or domain. M6 calculates no metric, runs no rule, compares
no peers, and reads no filing or price row directly. Metric rows are ordered
by metric id then period end; findings by rule id. A section whose module
has no persisted run yet is present with status `not_available` and a reason
naming what is missing (for example "no persisted metric run for this
company yet") — no section is silently dropped. A company with validated
data but no runs at all builds a report whose four sections are all
`not_available`.

## 3. Provenance completeness check (D2, FR-9)

Before a report is stored, `domain/provenance.py` checks every significant
figure: every metric result row, every finding, and every peer metric
comparison. A figure's provenance is complete when its Evidence record is
present and: source, filing_or_field, formula, version and result are all
non-empty; the timestamp is present; the output label is one of
`provider_retrieved`, `system_calculated`, `rule_produced`,
`llm_generated`; and the result matches the figure's displayed value where
the producing module defines one — a computed metric's result is
`str(value)`, an unavailable metric's result is its status, a peer
comparison's result is `str(peer_median)` when a median exists and its
status otherwise. (A finding's result is the rule's free-text result, so no
value match is asserted for findings.) The match is compared as values at
the system's stored precision (NUMERIC(20,6), Step 1), not as strings:
Evidence records the exact computed result while the stored figure is that
result at 6 decimal places, so "0.12" vs "0.120000" and "0.1111111111..." vs
"0.111111" are the same stored figure; anything further apart is a real
mismatch. A figure with missing or incomplete provenance is listed as a
`ProvenanceGap` (`figure_id`, `reason`) in the report's data-quality
section. The default is stored-with-gaps-listed: the report is stored with
its gaps listed, never silently filled in, never a guessed value.
`TODO(supervisor)`: confirm stored-with-gaps-listed over refusing an
incomplete report outright (D24).

## 4. Immutable report snapshots (D3, FR-9)

One completed report is one new snapshot id under `analysis_snapshots`,
plus one row in a new `reports` table (Alembic migration
`0004_m6_reports`: `id` = report id = snapshot id, `company_id`,
`report_json`, `created_at`). A second run writes new rows under a new
snapshot id, never an edit: the `ReportRow` ORM model carries a
`before_update` guard (a module-local listener — the api.py-only boundary
forbids importing the M2 guard). The report JSON is stored exactly:
Decimals are stored as strings and the stored report is rebuilt with
`CompanyReport.model_validate_json`, because `StrictDecimal` rejects floats
and `model_dump(mode="json")` would turn Decimals into floats. Read-back
selects the latest snapshot holding report rows (EXISTS pattern, as
M3/M4/M5 do), so a later M3/M4/M5 run never hides the latest report and
vice versa. NOTE: the prompt's D3 proposal was to reuse the existing
snapshot tables with no new migration. That is not implementable:
`analysis_snapshots` has no payload column and no existing table can hold
an assembled report (its sections, figure list and completeness record), so
a report could not be stored, read back, or traced to the data it was based
on. The spec therefore decides a new `reports` table is required; recorded
as D25 for the end of the project.

## 5. Evidence view (D4, FR-10)

`get_figure_evidence(db, company_id, report_id, figure_id)` returns the
full Evidence record for one figure in a stored report. Lookup keys are the
report id and the figure id (§1). Unknown company, unknown report, or a
figure id that is not in the report all raise `not_found` (404); the company
is checked before the report is loaded, so a load failure is never
misreported as 404 (Step 6 lesson 2).
`TODO(supervisor)`: confirm the lookup keys (D26).

## 6. Tables and chart-ready data (D5, FR-10)

The report carries tables for metrics (every period of the latest M3 run),
trends (`previous_value` / `change` / `direction` as already carried on
`MetricResult`), findings and peer comparison, plus one chart-ready
`ChartSeries` per metric with at least one computed value: `metric_id`,
`name`, `unit`, `periods` (ascending), `values` (Decimal or null per
period), `labels` (period-end ISO strings). No charting library is picked
and no chart is rendered in this step (B8 stays open).

## 7. Fail closed (FR-3, FR-4)

An unknown company raises `not_found` (404). A company with no validated
statements raises `insufficient_data` (422) — checked through the M2 API
(`get_company`, then `list_valid_statements`) before any module read-back
is loaded, so a load failure is never misreported as 404 (Step 6 lesson 2).
An invalid or unvalidated row is refused, never reported from: every figure
reaches M6 only through the M3/M4/M5/M2 public APIs, which themselves read
validated rows only.

## 8. Public API (D6, FR-22)

`m6_evidence/api.py` — `build_report` (assemble, no persistence),
`build_and_persist_report` (assemble + persist, returns the snapshot id and
the report), `list_latest_report`, `get_figure_evidence` — plus versioned
HTTP endpoints under `/api/v1/evidence`: `POST /companies/{company_id}`
(201, build and persist), `GET /companies/{company_id}` (latest persisted
report), `GET /companies/{company_id}/reports/{report_id}/figures/{figure_id}`
(evidence view). Standard error shape, request IDs.
`TODO(supervisor)`: confirm the endpoint paths (D28, B14).

## 9. Invariant (FR-9)

A report never shows a figure without its Evidence record. Proved by the
real (un-skipped) invariant test
`test_report_never_shows_a_figure_without_its_evidence` in
`backend/tests/invariants/test_invariants.py`, in the style of the M4 and
M5 invariant tests.

## 10. Precision note (D29, FR-9)

M3/M5 Evidence results carry the full-precision computed value while the
stored figure is NUMERIC(20,6), so the strings never match exactly (for
example evidence `0.1111111111...` vs stored figure `0.111111`). M6
compares them as values at the stored precision (§3). Whether M3/M5 should
quantize evidence results to the stored precision at build time so the
strings match exactly is recorded as D29 for the end of the project.

## 11. Evidence bundle export (night run T7, FR-9, FR-10, FR-22)

One persisted report snapshot is the saved analysis (per-user saved
lists remain D67 scope; snapshots are company-level). It exports as a
portable evidence bundle, contract `EvidenceBundle`
(`backend/app/contracts/export_bundle.py`, bundle version `1.0.0`,
Decimals as strings): figures with formula id/version, inputs with
source filing, period and filed date (frozen Evidence values win;
validated statements enrich provenance and supply prior2 inputs),
rule findings with threshold version, validation results, the
data-quality report, peer median/range, and machine-readable notices
(educational only; raw close withheld). Endpoints (login required —
the saved-analysis rule; no user data in the file, so no other user's
data can be exported): `GET .../reports/{report_id}/export.json` and
`.../export.csv` (flat, one row per figure input) under
`/api/v1/evidence/companies/{company_id}`. The report screen carries
both download buttons in English and Urdu. D99: price metrics export
the calculated figure plus provider/as-of labelling only; the
`share_price` input is the withheld marker, enforced in the contract.
`scripts/recompute_from_bundle.py` recomputes every non-price metric
from the bundle inputs with the M3 formula code and flags mismatches
(tampered value/input included); price metrics are reported
not-recomputable-withheld-close, never guessed. Reproduction guide:
`docs/benchmark/REPRODUCTION.md`; citation: `CITATION.cff`; licence
options for Sohail (not chosen): `docs/benchmark/LICENCE-OPTIONS.md`.
