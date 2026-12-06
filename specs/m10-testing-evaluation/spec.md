# Spec: Testing and evaluation
Objective: O9   Module: M10   Status: draft

## Purpose
Test the system automatically and evaluate it against the NFR targets.

## Requirements
- All FR (tested): see `docs/01-requirements/srs.md` for the full wording (status: proposed).

## Acceptance criteria
- GIVEN the module spec is approved WHEN the module is built THEN it meets its
  requirements and `make check` passes. (Detailed GIVEN / WHEN / THEN criteria: TODO,
  to be written when the module is specified in full.)

## Inputs and outputs (link to contracts)
Inputs: reference data, hand-calculated values, 50-question set, user study. Outputs: test results, evaluation report. TODO: exact datasets and question set.

## Out of scope
Everything outside the requirements listed above. No feature code beyond the module's
own requirements. No invented facts.

## Open questions
See `docs/01-requirements/srs.md` section 5 and `docs/00-charter/understanding.md`.
