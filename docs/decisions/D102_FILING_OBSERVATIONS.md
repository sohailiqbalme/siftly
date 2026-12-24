# D102 — Filing-Event Observations (OBS-001)

**Decision (internal, category A/B, 2026-12-24):** OBS-001 is adopted as a
dated-evidence observation with a **365-calendar-day observation window**.
It is not a ninth risk rule: it never enters the M4 risk engine, produces no
finding label, score, ranking or advice. Supervisor approval is not
required (see `DECISION_AUTHORITY_POLICY.md`); the supervisor is informed
via the information summary. **No config changed in this slice**:
`config/risk_rules.yaml` still has `lookback_days: null`,
`status: provisional_tbd`; activation is queued in
`IMPLEMENTATION_CHANGE_PLAN.md`.

## Scope of the observation (unchanged from implementation)

Deterministic SEC submissions-feed field match only: late-filing notices
(NT 10-K, NT 10-K/A, NT 10-Q, NT 10-Q/A) and current reports (8-K, 8-K/A)
carrying Item 4.01 (change in outside auditor) or Item 4.02 (earlier
financial statements should no longer be relied on), per
`docs/04-specs/risk-rules.md`. No filing body is read; no free text is
interpreted. Each event stores form, item, filing date, report date,
accession number and the SEC Archives link.

## Window evaluation and decision

- **Adopted:** events with filing date in the 365 calendar days ending at
  the analysis cutoff, inclusive: `[cutoff − 364 days, cutoff]`.
- **Why 365 days:** it spans one full annual reporting cycle (one 10-K and
  its quarterly sequence), so a late annual filing, an auditor change or a
  non-reliance notice affecting the latest annual statements is visible,
  while older events — already reflected in superseded/restated statements
  handled by statement lineage — do not accumulate as stale warnings.
- **Alternatives rejected:** unbounded (current null: every feed row) makes
  the tile grow with feed length and mixes decades-old events with current
  evidence; 90/180 days can miss the annual-cycle event that matters most;
  fiscal-year-anchored windows vary by issuer and complicate cutoff
  reproducibility. 365 days is a project-defined observation parameter, not
  a regulatory definition.
- **Historical cutoff:** events filed after the analysis cutoff are never
  shown (no future-information leakage); the window is anchored to the
  cutoff, not to "today", so historical snapshots reproduce exactly.
- **Empty result** reads "none found in the data checked" with the actual
  date range read — never "no problems". Missing/empty/malformed feed fails
  closed as `not_available` with no range.

## Interpretation guardrails

- An auditor change, amendment or late notice is **not** evidence of
  distress or fraud and must never be worded as such; Item 4.02 is reported
  in its own terms (statements should no longer be relied on) with its link.
- Amendments (…/A forms) are linked to their original filing by accession
  lineage where available and are not double-counted as independent adverse
  events; duplicate feed rows for one accession collapse to one event.
- Restatement/supersession of statement *values* is handled by statement
  versioning (RM-04), not by OBS-001; the observation only dates the event.
- Wording stays neutral and dated, in English and Urdu, with the filing
  link as evidence. PSX/other-market equivalents require that market's
  authorized disclosure feed and a separate mapping decision (FR-25/FR-29);
  SEC item numbers must not be transplanted to PSX.
