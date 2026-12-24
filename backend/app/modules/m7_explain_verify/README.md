# M7 — Explanation and verification layer

Objective O7. Explain validated results in plain words and verify every statement.

Inputs: a `CompanyReport` (M6 `build_report`) or one `RiskFinding` (M4
`list_latest_findings`) with its Evidence; an optional user question.
Outputs: a `VerifiedExplanation` (mode `llm_verified` /
`deterministic_fallback` / `scope_declined`) with its `claims` and
`cited_evidence`, or a standard domain error (404 / 422).

## How it works

- The LLM sits behind the `LlmAdapter` protocol (`adapters/`). Real
  providers are free tiers behind a failover adapter: Gemini primary,
  Groq backup (models/timeouts in `config/providers.yaml`, keys in
  `.env` only). One key = that provider alone; no keys or both down =
  the deterministic fallback, honestly labelled. The deterministic
  fake adapter is for tests only (explicit injection). Disclosure:
  Gemini's free tier uses submitted content to improve Google products
  with possible human review, so only verified public figures and the
  question are sent — never personal data. Full detail, including how
  a paid provider is adopted later (new adapter class + registration
  in `adapter_factory.py` + config block + key — not config-only), is
  in `adapters/README.md`. BYOK remains deferred (ADR-0009).
- The claim verifier (`domain/verifier.py` + `domain/text_guard.py`) is
  deterministic code, never a model, and checks the displayed text as
  well as the structured fields: a number statement must match an
  Evidence result at legacy NUMERIC(20,6) comparison precision (Step 8 D29; storage is NUMERIC(38,12) since RM-04
  rule) and its text must contain the exact verified value and no other
  numeric token; evaluative statements must match a finding id + label;
  causal statements must be flagged as hypotheses (shown with
  "Hypothesis: "); plain/evaluative/causal text carries no unverified
  number and no causal claim outside a flagged hypothesis; every kind
  passes an advice/prediction/personal-advice output guard (English and
  Urdu patterns). Dates and identifier tokens (MET-005, RULE-001) are
  references, not quantity claims. Residual limit: deterministic
  patterns cannot prove free-text semantics (a mislabelled figure, a
  spelled-out number) — anything the guards block downgrades the whole
  answer to the fallback.
- `cited_evidence` in verified mode is exactly the supporting checks'
  evidence; in fallback mode it is exactly the evidence the fallback
  text was built from.
- Failover safety: every adapter failure is sanitized to a reason
  category so the backup is tried; token counts are validated;
  attempts are bounded by the remaining total budget; attempt details
  are immutable and travel with the draft/error (no shared mutable
  adapter state); the circuit breaker is locked with a single
  half-open trial; a small per-provider concurrency cap and a daily
  LLM call quota guard protect the free tiers (past the quota, the
  fallback answers). Malformed provider config fails closed.
- Any blocked claim switches the whole answer to the deterministic
  template (`domain/fallback.py`), built from the evidence only.
- The scope guard (`domain/scope_guard.py`) declines buy/sell/hold
  advice, price predictions and personalised advice before any
  explanation is generated.
- The FR-14 notice is the shared translatable string
  `app.educationalNotice` (en + ur in `packages/i18n`); every
  explanation carries the key in `notice_key`.
- Every LLM attempt is logged with its NFR-9 record (provider, model,
  version, input/output tokens, response time, estimated cost 0 on the
  free tiers, plus shadow cost from the config price table). The test
  fake declares model `fake-llm-adapter`, cost zero.
- Explanations are generated on demand, not stored: no migration, no
  table, no M7 persistence.

## Public API (`api.py` only)

`explain_finding`, `explain_report`, `verify_statements` (all accept an
explicit answer `language`, "en"/"ur"). HTTP endpoints under
`/api/v1/explain`: `POST /companies/{company_id}/findings/{rule_id}`,
`POST /companies/{company_id}/reports`, `POST /verify` — request body
`{question?, language?}` for the explain endpoints.

Auth posture: the explain endpoints are currently **unauthenticated**
(no login gate). They are per-IP rate limited (explain 30/min, verify
60/min, provisional) and real LLM generations sit behind the daily
quota guard. Whether they should require login is an open decision
for the API-docs/auth review.
