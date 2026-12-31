# Phase 13 — Publish prep (2026-12-31, NO PUSH)

This task commits locally on `cont-f` only. Nothing was pushed, deployed,
or sent. Rows that require publishing stay TODO/BLOCKED by instruction,
not by failure.

| Row | Verdict | Evidence |
|---|---|---|
| 001 Full diff review | PASS | Diff is docs + 1 inventory script + 1 inventory test + generated inventory/manifest; no secrets (grep clean), no confidential/thesis binary, no generated-file hand edits, licensing unchanged |
| 002 Migrations/docs/tests match candidate | PASS | Migrations 0001–0015 inventoried; docs updated with code state; tests rerun |
| 003 Fetch/integrate newer main | NOT DONE | No fetch/push authorized in this task; branch base `8e520eb` as handed off |
| 004 Conflicts | N/A | No integration performed |
| 005 Repeat tests + final gate on exact commit | PARTIAL | Gates rerun on candidate tree (see P11 report); exact-commit CI only after a future push |
| 006 Clean checkout verify | PARTIAL | Fresh `uv sync --all-extras` + `npm ci` in this worktree; a separate clean clone was not made |
| 007 Publish to main | NOT DONE | Explicitly out of scope: commit locally only |
| 008 Race handling | N/A | No publish attempted |
| 009 Confirm on remote main | NOT DONE | Nothing published |
| 010 Monitor CI | NOT DONE | No push, no CI run triggered |
| 011 No production deployment | PASS | None performed or claimed |
| 012 Handoff + machine-readable manifest | PASS | `evidence-manifest.json` beside this file; no confidential data |
| 013 Omission sweep + separate verdicts | PASS | Ledger P11/P12/P13 rows each verdict-ed in P11/P12/P13 reports; implementation/QA/academic/publication verdicts separated in P12 report |
| 014–017 Scope C / RS-1 / PSX scraping / paid providers | N/A | Out of scope / prohibited / TBD, unchanged |

## Release blockers that remain true after this prep

PSX licence/undertaking, primary price provider TBD, book-page citations,
native/screen-reader/browser-matrix evidence, ≥95% relevance gate,
participant study + baseline, thesis final format pass (Appendix H TOC,
running header), signatures/viva/AI-disclosure, hosted staging/TLS/backup.
A future publish must fetch origin, integrate without history rewrite,
rerun the full gate on the exact integrated commit, push via the permitted
workflow, and monitor CI to completion (rows 003–010).
