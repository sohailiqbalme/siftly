---
id: DOC-TEST-PLAN
title: Test Plan
version: 0.2
status: draft
owner: TODO
last_updated: 2026-12-09
---

# Test Plan

## Levels
Architecture, unit, integration, golden, invariant, security, evaluation, slow (pytest markers: `unit`, `integration`, `golden`, `invariant`, `slow`, `evaluation`).
- `backend/tests/architecture/`: AST module boundary enforcement (`api.py`-only, no `utils`/`helpers`/`misc`), `/api/v1/` route & no-ranking contract invariants, `config/*.yaml` ↔ docs sync, and i18n/no-AI-icon UI invariants.
- `backend/tests/security/`: API key hashing, rate limiter, and OWASP security headers baseline.
- `backend/tests/evaluation/`: the Step 12 NFR measurement harness (fixed question/probe/fault sets, timing harness, per-NFR measurement tests). Run with `uv run pytest -q -m evaluation`.

## Rules
- Each formula and each rule has automatic tests, with edge cases and missing-data cases.
- Statement coverage of the analysis, risk and peer engines is at least 80% (NFR-7).
- Golden tests compare formulas with hand-calculated values. Expected files change only
  with an approved reason.
- Tests never call a real LLM or the internet. A fake LLM client fixture returns fixed text.
- Invariant tests (all six un-skipped since Step 10): an LLM number with no Evidence record
  is blocked (M7); every risk rule returns its evidence (M4); a metric with missing input
  returns "not available", never a guess (M3); a saved analysis or assistant history
  request without login is rejected (M11); a peer comparison never returns a ranking or
  a "best company" (M5); an assistant answer never shows a number without its metric,
  period, formula and source (M8) — every decimal in the answer text is backed
  by a cited Evidence result, formula, or input value, and every cited record carries a
  formula, source and filing reference.
- Evaluation tests (Step 12, marker `evaluation`): the NFR-1–NFR-10 measurements in
  `backend/tests/evaluation/`, with the results in `docs/05-quality/evaluation-report.md`.
  A measurement that cannot run is reported BLOCKED with its reason and owner, never faked.
