# Spec: Evidence, provenance and reporting
Objective: O6   Module: M6   Status: draft

## Purpose
Record provenance for every figure, store immutable snapshots, build the report.

## Requirements
- FR-9, FR-10: see `docs/01-requirements/srs.md` for the full wording (status: proposed).

## Acceptance criteria
- GIVEN the module spec is approved WHEN the module is built THEN it meets its
  requirements and `make check` passes. (Detailed GIVEN / WHEN / THEN criteria: TODO,
  to be written when the module is specified in full.)

## Inputs and outputs (link to contracts)
Inputs: metric results, findings, comparisons. Outputs: Evidence records, immutable analysis snapshot, structured report. TODO: exact contract shapes.

## Out of scope
Everything outside the requirements listed above. No feature code beyond the module's
own requirements. No invented facts.

## Open questions
See `docs/01-requirements/srs.md` section 5 and `docs/00-charter/understanding.md`.
