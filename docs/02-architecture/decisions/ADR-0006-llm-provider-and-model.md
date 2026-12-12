---
id: DOC-ADR-0006
title: LLM provider and model
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-12
---

# ADR-0006: LLM provider and model
Status: SUPERSEDED in part by the free-provider adapters (D93–D98,
2026-12-12) — see the annotation below. The original text is kept as
history; do not delete it.
Date: 2026-12-06

## Annotation 2026-12-12 (audit fix batch)
Sohail's ruling (no budget for paid things, free only, universal
adapters) supersedes the "not decided yet" state below for the free
tier: Gemini free primary + Groq free backup adapters are built behind
the `LlmAdapter` port (models/timeouts in `config/providers.yaml`,
keys in `.env` only), key-blocked until free keys exist, with the
claim verifier unchanged and the deterministic fallback when no key is
configured; the fake adapter is tests-only. What remains open from
this ADR: a paid provider/model and cost budget (B3), and BYOK
(ADR-0009, still deferred). Decisions: D93, D96, D98 in
`docs/06-management/pending-decisions.md` §21.
## Context
The provider, model and cost budget are not chosen.
## Decision
Not decided yet.
## Why
See Context. This decision follows the SRS Word file and the panel rulings where they apply.
## Consequences
Do not invent them. Free Gemini was suggested for demo/tests, not decided. BYOK is deferred.
