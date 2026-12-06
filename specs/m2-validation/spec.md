# Spec: Data validation and canonical model
Objective: O2   Module: M2   Status: draft

## Purpose
Validate retrieved data and store it in one market-independent canonical model.

## Requirements
- FR-3: see `docs/01-requirements/srs.md` for the full wording (status: proposed).

## Acceptance criteria
- GIVEN the module spec is approved WHEN the module is built THEN it meets its
  requirements and `make check` passes. (Detailed GIVEN / WHEN / THEN criteria: TODO,
  to be written when the module is specified in full.)

## Inputs and outputs (link to contracts)
Inputs: raw filings and price data (M1). Outputs: validated canonical records; data-quality and availability indicator. TODO: exact contract shapes.

## Out of scope
Everything outside the requirements listed above. No feature code beyond the module's
own requirements. No invented facts.

## Open questions
See `docs/01-requirements/srs.md` section 5 and `docs/00-charter/understanding.md`.
