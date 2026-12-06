---
id: DOC-ADR-0002
title: Deterministic pipeline; the LLM only explains
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# ADR-0002: Deterministic pipeline; the LLM only explains
Status: accepted
Date: 2026-12-06
## Context
Numbers must be traceable to evidence. An LLM must never calculate or invent numbers.
## Decision
The pipeline is deterministic. The LLM only explains validated results. A claim verifier checks every statement before display.
## Why
See Context. This decision follows the SRS Word file and the panel rulings where they apply.
## Consequences
Metrics, rules and peer analysis are plain code. The LLM needs a verifier and a deterministic fallback.
