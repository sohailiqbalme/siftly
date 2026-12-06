---
id: DOC-LLM-VERIFICATION
title: LLM Explanation and Verification
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# LLM Explanation and Verification

## Status
Draft. LLM provider and model: TBD (ADR-0006). BYOK deferred (ADR-0009).

## Rules (FR-11, FR-12, FR-13)
- The LLM only explains validated results. It never extracts, calculates or invents numbers.
- The LLM has no direct access to the database or to external sources.
- Every numerical and evaluative statement is verified against its supporting evidence
  before display. Unsupported claims are blocked.
- If verification fails, a deterministic answer is shown.
- The assistant declines buy, sell or hold advice, price predictions and personalised
  advice, and explains what it can answer.
- Model name and version, token use, response time and estimated cost are logged for
  every LLM call (NFR-9).
