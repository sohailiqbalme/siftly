---
id: DOC-EXPLANATION-SPEC
title: Explanation and Verification Specification (M7)
version: 0.1
status: draft
owner: TODO(supervisor)
last_updated: 2026-12-09
---

# Explanation and Verification Specification (FR-11, FR-13, FR-14, O7)

> Living specification for Step 9 (`M7`). Source spec: `specs/m7-explain-verify/spec.md`.
> Rule source: FR-11, FR-13 and FR-14 in `docs/01-requirements/srs.md` — the only rule
> source. No explanation feature is implemented unless the SRS asks for it. The LLM
> provider is TBD (ADR-0006) and BYOK is deferred (ADR-0009), so the only LLM
> implementation in this step is a deterministic fake adapter used by the tests.

## 1. Explanation shape (D1, FR-11)

The explanation shape is the existing shared contract `VerifiedExplanation`
(`backend/app/contracts/assistant.py`, contract `1.0.0`): `answer_text`, `mode`
(`llm_verified` / `deterministic_fallback` / `scope_declined`), `language`,
`claims`, `cited_evidence`, `generated_at`, plus `notice_key` (default
`"app.educationalNotice"`, see §5). No new contract file. Two shapes were added
to the same file: `ExplanationStatement` (one statement in a generated draft,
`kind` of `number`, `evaluative`, `causal` or `plain`, with the fields each
kind's check needs) and `LlmCallRecord` (NFR-9: model name and version, token
use, response time, estimated cost). The generator receives only the report or
finding plus its Evidence — verified numbers and the user's question only,
never the database and never an external source.

## 2. LLM adapter (D1, FR-11)

The adapter interface is `adapters/llm_adapter.py` (`LlmAdapter` protocol:
`explain(prompt)`, `model_name`, `model_version`; `LlmPrompt` carries a
subject, an optional question, the Evidence and the findings). The only
implementation is `adapters/fake_llm_adapter.py`: it builds its draft from the
Evidence in the prompt, copying evidence result strings verbatim — it
calculates nothing, invents nothing, and never calls a network. A test may
pass a `draft_override` to feed the verifier a chosen draft (for example a
tampered number). When the supervisor picks a provider, a real adapter is
added later without touching the verifier.

## 3. Claim verifier (D2, FR-11)

`domain/verifier.py` checks every statement deterministically, one
`ClaimCheckResult` per statement, in order:

- `number`: supported only when `evidence_index` is in range and the value
  matches that Evidence record's `result` as a value at the stored
  NUMERIC(20,6) precision — both sides parsed as `Decimal` and compared
  after quantizing to 6 places (`domain/number_match.py`, the Step 8 D29
  rule: "0.12" vs "0.120000" match; anything further apart is a real
  mismatch). A non-decimal evidence result, an out-of-range index, or a
  mismatch blocks the claim with a reason.
- `evaluative`: supported only when a finding with the claimed `finding_id`
  exists in the findings given and its label equals the claimed label.
- `causal`: supported only when the `hypothesis` flag is true, and the
  displayed text is prefixed with "Hypothesis: " so the claim is marked
  clearly as a hypothesis. An unflagged causal claim is blocked.
- `plain`: text with no claim; always supported.

An unsupported claim is BLOCKED: removed from the displayed answer and
recorded in `claims` with `supported=False` and a reason. The verifier is
plain code, never a model. M3/M5 code is not changed (the open D29 question
stays open).

## 4. Deterministic fallback (D3, FR-11)

When any claim in a draft is blocked, the displayed answer is the
deterministic template answer built from the evidence only
(`domain/fallback.py`): for a finding, one line naming the rule, its reason
and its evidence result; for a report, one line per computed metric
("Metric {name} ({metric_id}) for {period_end}: {value}") plus one line per
finding; for a caller-supplied draft, one line per Evidence record. A report
with no figures at all falls back to "No computed figures or findings are
available to explain for this company." No unverified LLM text and no guessed
number is ever shown, and the mode is `deterministic_fallback`. When every
claim is supported the mode is `llm_verified` and the answer is the supported
statements joined in order. Explanations are generated on demand, not stored:
no new migration, no new table, no M7 persistence.

## 5. Scope guard (D4, FR-13)

`domain/scope_guard.py` classifies an optional user question deterministically
(keyword matching, plain code, no model): buy / sell / hold advice, price
predictions and personalised advice are out of scope. An out-of-scope
question is declined before any explanation is generated: the answer mode is
`scope_declined` and the text declines and explains what the system can
answer. No redirect target is invented. A causal claim beyond the evidence is
handled by §3 (marked as a hypothesis, or blocked when it cannot be marked).

## 6. Educational notice (D5, FR-14)

The notice text is owned as the shared translatable string
`app.educationalNotice` in `packages/i18n/src/en.json` and
`packages/i18n/src/ur.json` (already present: "Educational
decision-support tool only — not regulated investment advice."), so Step 11
renders it on report and assistant screens. Every `VerifiedExplanation`
carries the key in `notice_key`. No screen is built in this step. A test
asserts the key exists with non-empty text in both locales.

## 7. Call logging (NFR-9)

Every LLM call is logged as one structured log line
(`domain/call_log.py`): model name and version, token use, response time and
estimated cost from the `LlmCallRecord`. With the fake adapter the logged
values are the fake adapter's declared values — model `fake-llm-adapter`
version `1.0.0`, tokens as the deterministic word count of prompt plus draft,
response time measured, estimated cost zero (the fake costs nothing). No cost
number is invented. Real values come with the real provider.

## 8. Public API (D6, FR-22)

`api.py` exposes `explain_finding`, `explain_report` and `verify_statements`;
the router exposes three versioned endpoints under `/api/v1/explain` (see
`docs/03-design/api.md`). The request (company id, rule id) is validated
before any input is loaded, so a load failure is never misreported as 404
(Step 6 lesson 2). Unknown company → 404, no validated statements → 422
`insufficient_data`, unknown rule or no persisted finding → 404. M7 reads
figures only through the M6/M4/M2 public APIs (`build_report`,
`list_latest_findings`, `get_company`, `list_valid_statements`).

## 9. Shared fix found by this step

Strict-mode `UtcDatetime` rejected ISO datetime strings, so a contract
carrying a timestamp could never arrive over JSON (the `POST /verify`
endpoint takes `Evidence` records). `backend/app/contracts/value_types.py`
now parses ISO strings (FastAPI validates bodies in python mode, so the
parse applies in both modes), mirroring the existing `StrictDecimal` JSON
handling. The naive-datetime rejection still applies afterwards.
