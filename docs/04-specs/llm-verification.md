---
id: DOC-LLM-VERIFICATION
title: LLM Explanation and Verification
version: 0.2
status: draft
owner: TODO(supervisor)
last_updated: 2026-12-13
---

# LLM Explanation and Verification

## Status
Step 9 (M7) implemented 2026-12-09 — see `docs/04-specs/explanation.md` for the
full specification. Providers behind the one `LlmAdapter` port: Gemini free
(primary) and Groq free (backup), selected in `config/providers.yaml`, keys in
`.env` only; plus an optional local provider (any OpenAI-compatible server the
user runs — Ollama, llama.cpp, LM Studio), configured in `config/llm.yaml`,
loopback-only by default and off by default (night run T3; setup in
`docs/07-delivery/local-model-setup.md`). BYOK deferred (ADR-0009). The fake
adapter is tests-only. Whichever provider answers, the verifier, scope guard,
and deterministic fallback below are identical and unchanged.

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
