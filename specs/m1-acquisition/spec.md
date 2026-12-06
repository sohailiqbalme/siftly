# Spec: Company search and data acquisition
Objective: O2   Module: M1   Status: draft

## Purpose
Search for and select a company, then load its filings and prices through adapters.

## Requirements
- FR-1, FR-2: see `docs/01-requirements/srs.md` for the full wording (status: proposed).

## Acceptance criteria
- GIVEN the module spec is approved WHEN the module is built THEN it meets its
  requirements and `make check` passes. (Detailed GIVEN / WHEN / THEN criteria: TODO,
  to be written when the module is specified in full.)

## Inputs and outputs (link to contracts)
Inputs: company name or ticker; market-data provider settings. Outputs: selected company; raw filings and price data. TODO: exact contract shapes.

## Out of scope
Everything outside the requirements listed above. No feature code beyond the module's
own requirements. No invented facts.

## Open questions
See `docs/01-requirements/srs.md` section 5 and `docs/00-charter/understanding.md`.
