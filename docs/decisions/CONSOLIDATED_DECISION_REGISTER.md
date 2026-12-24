# Consolidated Decision Register

One row per significant decision. Detail for financial decisions:
`FINANCIAL_DECISIONS_V1.md`, `D102_FILING_OBSERVATIONS.md`; D103 values and
evidence: `../remediation/closure-d103-threshold-recommendations.md`.
"Decided (docs)" = internal decision recorded; activation in code/config is
a separate owner-approved change (none made in this slice).

| ID | Scope | Decision | Prev. status | Final decision | Authority (cat.) | Validation / limitation |
|---|---|---|---|---|---|---|
| D102 | A | OBS-001 filing-event observation scope + window | TODO(supervisor), `lookback_days: null` | Adopted internally; 365-calendar-day window ending at analysis cutoff; observation only, no score/advice | Team (A/B) | Config still null/provisional until activation change |
| D103 | A | 7 risk thresholds | null, `0.1.0-provisional`, TODO(supervisor) | Project-defined screening values adopted: current 1.2, quick 0.8, net margin 0.02, D/E max 2.0, coverage 2.0, FCF margin 0.02, declining periods 2; Financials excluded from RULE-001/003/004 threshold legs | Team (A) | Not yet activated in config (null + pinning test); activation + version bump queued |
| D22 | A | Minimum eligible peers | provisional_tbd TODO(supervisor) | 3 eligible peers (smallest set with a true median); never silently reduced | Team (A/B) | Already implemented; comment cleanup queued |
| D9(b) | A | Reported lines only, no derived line items | Decided | Unchanged; alternate tag for same line only, tag disclosed | Team (A) | Enforced in parser/evidence |
| Formula v1.1.0 | A | Duration/gap/denominator/tax conventions (RM-06) | Implemented uncommitted | Adopted as methodology of record (`docs/04-specs/formulas.md`) | Team (A) | Golden-verified locally; commit pending owner |
| Golden AMZN/MSFT/NVDA | A | Expected-value changes | Owner review pending | Independently justified (see `../validation/`); acceptance still owner's | Owner (D) | Do-not-touch files; no commit without approval |
| B2 | A/C | Primary price provider | TBD, TODO(supervisor) | FYP: free terms-compliant adapters, fail-closed without key, Yahoo rejected, Tiingo backup only. Licensed primary = Scope C/future | Owner+external (D/F) | No provider picked as paid primary; keys pending |
| B3 | A | LLM provider/model/cost | TBD | Free adapters (Gemini primary/Groq backup per pending-decisions), deterministic fallback; paid budget = owner decision | Team/owner (B/D) | Live behaviour unverified; no credits spent |
| D54 | A | Backend login on read endpoints | Open | Internal engineering decision required: align backend gating with FR-19.9/FR-20.2 or document public-read design; not decided here | Team (B) | Security-relevant; queued, not silently resolved |
| D60 | A | Open-LLM comparison baseline | Blocked | Required-baseline leg is Scope A (O9); provider/model/settings chosen by team within free/no-budget rule; extended comparison is Scope B | Team (C) | Not run; no results claimed |
| D61 | A | User-study participants (10–15) | Blocked | Scope A evaluation; recruitment/scheduling is team+owner; human-participant approval per university rules if required (cat. E) | Team/owner, poss. E | Protocol exists; study not run |
| D62 | A | Production TLS termination | Open | Internal engineering decision at deployment milestone; local HTTP dev default unchanged | Team (B/I) | Production claim blocked until configured |
| D63 | A | Backup/restore, rollback, staging | Open | Internal engineering; restore drill required before production claim | Team (B/I) | Not verified |
| D81 | A/B | FinBERT | Parked | Remains parked; production assistant must not depend on it | Owner (D) | — |
| D82 | A | PSX pilot/adapter | Parked | PSX is Scope A requirement; adapter work gated on PSX permission (cat. F), not supervisor parameter approval | External (F) | Permission pending, not granted |
| VAL-009/011/012/015 | A | Staleness 400d, fiscal-year, $1 tolerance, scaling floor | Provisional TODO(supervisor) | Reclassified internal engineering/financial parameters; current values stand as project-defined until sensitivity review | Team (A/B) | Sensitivity evidence queued |
| Auth/rate-limit numbers | A | Session/lockout/password/rate limits | Provisional TODO(supervisor) | Reclassified internal engineering defaults (as built); review before production | Team (B) | Comment cleanup queued |
| 30-company list | A | Candidate cohort (ADR-0010) | Proposed/unapproved | Internal team decision; cohort coverage still to be demonstrated (O2) | Team (B) | Loaded-cohort evidence pending |
| FR-25–FR-30 | A | Advanced enhancements | Absent from specs/code | Internally adopted Scope A enhancements, later milestone; not formal academic amendments; RM-08 frozen in this slice | Owner/team (D/B) | Specs required before implementation |
| RS-1 | B | Research experiment | Absent | Scope B only; never an FYP blocker | Owner (G) | Not started |
| Commit/push RM tree | A | ~188 uncommitted paths @2600d95 | Awaiting owner | No commit/push/deploy in this slice | Owner (D) | Drift check unverified until committed |

Alternatives considered and full rationale for D102/D103/financial items are
in their dedicated documents; for pre-existing decisions, in
`docs/06-management/pending-decisions.md` and ADRs
(`docs/02-architecture/decisions/`), which remain the historical record.
