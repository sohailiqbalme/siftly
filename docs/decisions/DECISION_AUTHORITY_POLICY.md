# Decision Authority Policy

**Effective:** 2026-12-24 (Master Prompt v2.0 §5). Supersedes internal
conventions that routed routine technical/financial choices to the
supervisor (e.g. `TODO(supervisor)` in config comments — stale text queued
for correction in the activation change; no config edited in this slice).
Does not override university requirements, binding academic commitments,
provider licences, or law.

## Authority by category

| Cat. | Decision type | Authority | Examples |
|---|---|---|---|
| A | Internal financial | Team, documented rationale + verification | Formulas, D103 thresholds, sector applicability, golden corrections |
| B | Internal engineering | Team | API/DB/security/testing choices, D102 window, peer minimum, auth numbers |
| C | Internal FYP research methodology | Team within approved objectives | Benchmark rubric, evaluation protocol detail |
| D | Project owner | Owner (explicit per-item approval) | Commit/push/deploy, golden-fixture acceptance, spend, external sends |
| E | Mandatory academic approval | Supervisor/university | Endorsement letters, material objective amendments, thesis submission, ethics/human-participant approval |
| F | External/institutional authorization | External body | PSX data permission, provider licences/keys |
| G | Personal research | Owner (Scope B) | RS-1 design, publication |
| H | Commercial | Owner (Scope C) | Broker terms, pricing |
| I | Future implementation | Record now, decide at that milestone | FR-25–FR-30 design detail |

## Rules

1. Categories A–C are resolved by the team through research, documented
   rationale and verification — never left as unjustified placeholders and
   never labelled "supervisor-approved" when internally determined.
2. The supervisor is escalated to only for category E (see
   `SUPERVISOR_CRITICAL_APPROVALS.md`), and is *informed* via
   `SUPERVISOR_INFORMATION_SUMMARY.md`, not asked to pick financial
   parameters.
3. Category D gates remain absolute: nothing is committed, pushed, deployed,
   sent externally or paid for without the owner's explicit per-item
   approval. Internal decision ≠ implementation activation.
4. Every significant decision is recorded in
   `CONSOLIDATED_DECISION_REGISTER.md` with scope, alternatives, evidence,
   justification, authority, affected thesis/spec/code, validation, version
   and remaining limitations.
5. Historical `TODO(supervisor)` markers are reclassified per this policy;
   where the marker sits in code/config, removing it is a queued change
   (see `IMPLEMENTATION_CHANGE_PLAN.md`), not done silently here.
