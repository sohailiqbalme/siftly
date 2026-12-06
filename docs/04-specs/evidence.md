---
id: DOC-EVIDENCE
title: Evidence and Provenance
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# Evidence and Provenance

## Status
Draft. The Evidence contract is the most important contract in the system. It is DRAFT
and needs team approval (Phase 6, `backend/app/contracts/evidence.py`).

## Evidence record (FR-9)
Source, filing or field, formula, inputs, timestamp, version. Every significant value and
finding records its provenance: provider, reporting period, metric, input values, formula,
result, rule, threshold, peer group, timestamp.

## Rules
- Every number shown to a user comes from deterministic code and has an Evidence record.
- Each output is labelled: provider-retrieved value, system-calculated value, rule-produced
  finding, or LLM-generated text.
- Each completed analysis is stored as an immutable snapshot.
