# RM-02 — Benchmark Integrity

**Date:** 2026-12-23  
**Baseline:** `main` @ `2600d95` plus uncommitted RM-02..RM-07 working tree (preserved; nothing committed, pushed or deployed)  
**Scope:** AUD-005, AUD-041, AUD-049. Evidence detail: `RM_02_TO_07_PROGRESS.md`; consolidated view: `RM_02_TO_07_FINAL_REPORT.md`.

## Issue outcomes

| Issue | Severity | Finding | Status (local, uncommitted) | Evidence |
|---|---|---|---|---|
| `AUD-005` | P1 | run_deterministic.py ignores --out and hits live .env LLM keys | **verified** | Provider credentials blanked in-process, deterministic-only M7, network guard (connect/connect_ex/sendto/sendmsg/DNS); validated --out/--questions; atomic no-overwrite answers+metadata; per-row execution_mode/answer_mode; metadata git/tree/runner v3/scorer v2/dataset+fixture SHA-256/adapter none/provider_calls=0/tokens=0/cost=0. Final phase: 2 fresh runs byte-identical to recorded sheet (answers SHA-256 5b70eee9..., scores c8556400...), 62/62 automatic, 0 unsupported. |
| `AUD-041` | P2 | score_answers.py double-count false positive and documentation drift | **verified** | Scorer v2: repeated supported values supported (A05, A11 unsupported=0); each other claim judged on company/metric/period/duration/currency/unit/scale/sign/value incl. accounting-parentheses negatives. Benchmark README synced. Wider doc drift outside benchmark remains RM-14 scope. |
| `AUD-049` | P3 | 4 pytest DeprecationWarnings in test_w4_backend_security.py | **verified** | Already fixed at HEAD; verified 18 passed under -W error::DeprecationWarning (RM-02 checkpoint). |

## Implementation summary

- Runner isolation: credentials blanked in-process, M7 deterministic_execution, network guard; validated --out/--questions/--help (duplicate IDs/columns, missing fields, language, UTF-8, .csv, no history overwrite); atomic answers+metadata pair (fsync + hard-link, rollback on metadata failure).
- Scorer v2 repeat/company/metric/duration/currency/unit/scale/sign checks; regression matrix for repeat, unsupported, wrong year/metric/company/duration/currency, percent-vs-decimal, millions-vs-billions, negative, zero-vs-missing, EN/UR, embedded/multiple claims, dates+figures.
- Final-phase reproducibility: 2 fresh deterministic runs to scratch, scored; answers and scores byte-identical to each other and to the recorded sheet (answers SHA-256 5b70eee9724985748e567d26f92ff59b25498965b6aad06c882d348b4444a3f5; scores c85564004e844636d6390309b49f7f448b5932affed30185d53e59cfb5512529); 62/62 automatic + strict, 0 unsupported, C03/C06/C08 manual, answer modes 59 deterministic_fallback / 4 scope_declined / 2 unavailable, provider_calls/tokens/cost 0. Earlier RM-02 checkpoint: 3 runs + dummy-credentials run identical normalized hash c33d9e98... (pre-RM-06 formula version).

## Partial / blocked / limits

- C03/C06/C08 remain human manual review; not counted as automatic passes.
- Newly discovered (final phase): generated benchmark CSVs use CRLF, so git diff --check exits 2 on those 132 lines only. Recorded history left byte-preserved; fix runner lineterminator + regenerate only on explicit approval.

## Verification (final phase, this tree)

- Full backend 1683 passed / 6 skipped (all skips: docker compose CLI absent); integration 197 passed; frontend 380, mobile 111, Playwright 11, production build passed; ruff/mypy (396 files)/import-linter (3 kept)/format clean. `make check` aggregate exit 2 solely from the drift step comparing uncommitted generated files against HEAD; regeneration byte-identical (no generator drift).
- Skipped is not passed; blocked items are named above, not hidden. No production-readiness claim is made.

## Rollback

Work is uncommitted: rollback is discarding the relevant working-tree paths after owner review (no commit to revert). Database rollback: migrations 0013/0014 downgrades refuse data-losing steps; test downgrade on disposable Postgres 18 before relying on it. Do not discard without explicit owner instruction — the tree also contains other milestones' work.
