# Spec: Financial analysis engine
Objective: O3   Module: M3   Status: draft

## Purpose
Calculate deterministic metrics and trends from validated data.

## Requirements
- FR-4: see `docs/01-requirements/srs.md` for the full wording (status: proposed).

## Acceptance criteria
- GIVEN the module spec is approved WHEN the module is built THEN it meets its
  requirements and `make check` passes. (Detailed GIVEN / WHEN / THEN criteria: TODO,
  to be written when the module is specified in full.)

## Inputs and outputs (link to contracts)
Inputs: canonical records (M2). Outputs: metric results with formulas, inputs and applicability. TODO: exact contract shapes.

## Out of scope
Everything outside the requirements listed above. No feature code beyond the module's
own requirements. No invented facts.

## Open questions
See `docs/01-requirements/srs.md` section 5 and `docs/00-charter/understanding.md`.
