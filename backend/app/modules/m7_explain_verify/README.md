# M7 — Explanation and verification layer

Objective O7. Explain validated results in plain words and verify every statement.

Inputs: a `CompanyReport` (M6 `build_report`) or one `RiskFinding` (M4
`list_latest_findings`) with its Evidence; an optional user question.
Outputs: a `VerifiedExplanation` (mode `llm_verified` /
`deterministic_fallback` / `scope_declined`) with its `claims` and
`cited_evidence`, or a standard domain error (404 / 422).

## How it works

- The LLM sits behind the `LlmAdapter` protocol (`adapters/`). The only
  implementation is the deterministic fake adapter: it builds its draft
  from the Evidence in the prompt, copying evidence result strings
  verbatim — it calculates nothing, invents nothing, and never calls a
  network. The provider is TBD (ADR-0006); BYOK is deferred (ADR-0009).
- The claim verifier (`domain/verifier.py`) is deterministic code, never
  a model: number statements must match an Evidence result at the stored
  NUMERIC(20,6) precision (Step 8 D29 rule); evaluative statements must
  match a finding id + label; causal statements must be flagged as
  hypotheses (shown with "Hypothesis: "); plain text passes.
- Any blocked claim switches the whole answer to the deterministic
  template (`domain/fallback.py`), built from the evidence only.
- The scope guard (`domain/scope_guard.py`) declines buy/sell/hold
  advice, price predictions and personalised advice before any
  explanation is generated.
- The FR-14 notice is the shared translatable string
  `app.educationalNotice` (en + ur in `packages/i18n`); every
  explanation carries the key in `notice_key`.
- Every LLM call is logged with its NFR-9 record (model, version,
  tokens, response time, estimated cost) — the fake adapter declares
  model `fake-llm-adapter`, cost zero.
- Explanations are generated on demand, not stored: no migration, no
  table, no M7 persistence.

## Public API (`api.py` only)

`explain_finding`, `explain_report`, `verify_statements`. HTTP endpoints
under `/api/v1/explain`: `POST /companies/{company_id}/findings/{rule_id}`,
`POST /companies/{company_id}/reports`, `POST /verify`.
