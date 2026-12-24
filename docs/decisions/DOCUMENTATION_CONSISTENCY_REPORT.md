# Documentation Consistency Report

Audit date 2026-12-24, baseline `2600d95` + uncommitted RM-02–RM-07 tree
(~188 paths, preserved). This slice added `docs/scope/`, `docs/decisions/`,
`docs/financial/`, `docs/thesis/`, `docs/validation/` and edited nothing
else. Historical audit/remediation records were not rewritten.

## Consistent (verified against repo evidence)

- 26 metrics, IDs/groups in `config/metrics.yaml` (v1.1.0) match
  `docs/04-specs/formulas.md` catalogue; only MET-025 excludes Financials.
- 8 risk rules + OBS-001 in `config/risk_rules.yaml` match
  `docs/04-specs/risk-rules.md`; thresholds null/`0.1.0-provisional`
  everywhere, pinned by test.
- Golden fixtures: 10 companies; AMZN/MSFT/NVDA changes only, inputs/prices
  byte-identical to HEAD (closure review). Benchmark: 62/62 automatic,
  0 unsupported, C03/C06/C08 manual unsigned.
- RM issue accounting: 25 unique issues, 18 verified locally, 7 partial
  (AUD-007/008/012/013/024/025/040) — consistent across final report and
  `artifacts/remediation_issue_coverage.json`.

## Inconsistencies found (superseded or queued, not silently fixed)

| # | Inconsistency | Governing record / queued fix |
|---|---|---|
| 1 | `TODO(supervisor)` for D102/D103/D22/VAL/auth numbers in config + specs vs decision authority | `DECISION_AUTHORITY_POLICY.md` supersedes; comment cleanup in activation change |
| 2 | US-first wording (AGENTS, charter, FR-2) vs equal US+Pakistan scope | `../scope/SCOPE_CONFLICT_REGISTER.md` SC-1/SC-3 |
| 3 | Charter success FR-1–24 vs FR-25–FR-30 | SC-2; FR-25–30 = proposed enhancements |
| 4 | Thesis numbers describe 4a096db; RM tree is newer and uncommitted (backend 1683 passed/6 skipped, frontend 380, mobile 111, integration 197) | Thesis sync incomplete pending commit + final numbers; do not mix |
| 5 | Thesis check doc: 8-vs-6 chapters "confirmation required" vs owner record: 8 confirmed | SC-9; verify in writing before submission |
| 6 | `config/companies.yaml` cohort "proposed/unapproved" vs O2 requirement | Internal team decision; coverage evidence still pending |
| 7 | `config/peers.yaml` min_peers implemented but `provisional_tbd` | D22 decided internally (3); status text queued |
| 8 | Pending-decisions doc frames B2/B3/NFR targets as supervisor items | Reclassified: B2 owner/external, B3 team/owner, NFR targets internal methodology within O9 |
| 9 | AGENTS.md "first version: US companies" + SRS status "proposed" on all FRs vs built system | Status fields are stale; SRS Word file remains wording authority — update via approved docs change, not here |
| 10 | Production-readiness language vs open Postgres 18/BEA live/native mobile/TLS/backup items | Readiness is target, not claim (SC-11); blockers in RM final report Table F |

## Not checked in this slice

Thesis .docx internals (binary not edited/inspected here — amendment
package in `../thesis/`), SRS Word file (outside repo), live provider
shapes, PostgreSQL 18 execution. No claim is made for these.
