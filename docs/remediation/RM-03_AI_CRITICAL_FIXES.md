# RM-03 — AI Critical Fixes

**Date:** 2026-12-23  
**Baseline:** `main` @ `2600d95` plus uncommitted RM-02..RM-07 working tree (preserved; nothing committed, pushed or deployed)  
**Scope:** AUD-002, AUD-003, AUD-004, AUD-030. Evidence detail: `RM_02_TO_07_PROGRESS.md`; consolidated view: `RM_02_TO_07_FINAL_REPORT.md`.

## Issue outcomes

| Issue | Severity | Finding | Status (local, uncommitted) | Evidence |
|---|---|---|---|---|
| `AUD-002` | P1 | Daily LLM quota bypassed for all M8 assistant calls | **verified** | Every default-adapter generation (explain, assistant, line-item, follow-up, summary, unmatched, failover/retries within one generation) acquires exactly one quota unit before first provider attempt; counting semantics documented in llm_quota.py; failed/blocked count, deterministic/injected acquire nothing, exhausted returns deterministic fallback with no provider call. Controlled-adapter tests, no credits. |
| `AUD-003` | P1 | False-premise corrections and missing-metric notes dropped on LLM response | **verified** | required_notes carried through prompt, omitted notes re-added as plain statements, complete final text re-verified, else deterministic fallback carrying the notes. C01-C10 shapes tested with omitting controlled adapter; benchmark C rows pass (7/7 automatic, 3 manual). |
| `AUD-004` | P1 | query_guard only on unmatched intent; bypass / summary dump | **verified** | Non-stock query guard + scope guard run before financial routing/evidence loads; strong off-topic/personal patterns win over financial words (EN/UR/mixed); unmatched falls back to unmatched_text, never summary, on no-LLM/quota/provider-failure paths. |
| `AUD-030` | P2 | _answer_line_items bypasses LLM; _verify omits periods; *_source breaks period types | **verified** | Line items use LLM-or-fallback path; _verify passes per-evidence periods; *_source stripped in matching and not verifier observations; verification period/duration/metric/currency/scale/sign aware (wrong variants block). |

## Implementation summary

- Quota on every default-adapter path, one unit per generation incl. failover/retries; exhausted -> deterministic fallback, no provider call.
- required_notes (premise correction, missing-data, applicability, conflict) survive LLM path or force fallback; final text re-verified.
- Guard before routing; unmatched never dumps summary. Line items aligned to LLM-or-fallback; period-aware verification; *_source stripped.
- Previously failing benchmark rows A03 A12 A20 C01 C02 C04 C05 C09 C10 D03 D05 D12 pass; honest answer_mode labelling corrected in stale tests (deterministic answers no longer labelled llm_verified; genuine failover tests still assert llm_verified).

## Partial / blocked / limits

- No live LLM calls were made in verification (controlled adapters only, no credits); live-provider behaviour unverified.
- AUD-031/032/045/046/051 (Urdu/Roman-Urdu scope, semantic verifier, bounds, prompt delimiters, ANSWER/CONFLICT/ABSTAIN) remain RM-09, untouched.

## Verification (final phase, this tree)

- Full backend 1683 passed / 6 skipped (all skips: docker compose CLI absent); integration 197 passed; frontend 380, mobile 111, Playwright 11, production build passed; ruff/mypy (396 files)/import-linter (3 kept)/format clean. `make check` aggregate exit 2 solely from the drift step comparing uncommitted generated files against HEAD; regeneration byte-identical (no generator drift).
- Skipped is not passed; blocked items are named above, not hidden. No production-readiness claim is made.

## Rollback

Work is uncommitted: rollback is discarding the relevant working-tree paths after owner review (no commit to revert). Database rollback: migrations 0013/0014 downgrades refuse data-losing steps; test downgrade on disposable Postgres 18 before relying on it. Do not discard without explicit owner instruction — the tree also contains other milestones' work.
