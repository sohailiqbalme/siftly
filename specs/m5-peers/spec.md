# Spec: Peer comparison engine
Objective: O5   Module: M5   Status: draft

## Purpose
Compare a company with its peers by median and range only, never ranking.

## Requirements
- FR-7, FR-8: see `docs/01-requirements/srs.md` for the full wording (status: proposed).

## Acceptance criteria
- GIVEN the module spec is approved WHEN the module is built THEN it meets its
  requirements and `make check` passes. (Detailed GIVEN / WHEN / THEN criteria: TODO,
  to be written when the module is specified in full.)

## Inputs and outputs (link to contracts)
Inputs: metric results (M3), peer selection. Outputs: peer comparison with values, differences, median and range. TODO: exact contract shapes.

## Out of scope
Everything outside the requirements listed above. No feature code beyond the module's
own requirements. No invented facts.

## Open questions
See `docs/01-requirements/srs.md` section 5 and `docs/00-charter/understanding.md`.
