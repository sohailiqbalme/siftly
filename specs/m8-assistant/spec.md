# Spec: Fundamental Analyst Assistant
Objective: O7   Module: M8   Status: draft

## Purpose
Answer natural-language questions with cited, verified answers, typed or spoken.

## Requirements
- FR-12, FR-13, FR-16: see `docs/01-requirements/srs.md` for the full wording (status: proposed).

## Acceptance criteria
- GIVEN the module spec is approved WHEN the module is built THEN it meets its
  requirements and `make check` passes. (Detailed GIVEN / WHEN / THEN criteria: TODO,
  to be written when the module is specified in full.)

## Inputs and outputs (link to contracts)
Inputs: user question, validated analysis (M6, M7). Outputs: cited answer with metric, period, formula and source; or a refusal / fallback. TODO: exact contract shapes.

## Out of scope
Everything outside the requirements listed above. No feature code beyond the module's
own requirements. No invented facts.

## Open questions
See `docs/01-requirements/srs.md` section 5 and `docs/00-charter/understanding.md`.
