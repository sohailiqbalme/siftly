---
id: DOC-EXPLANATION-SPEC
title: Explanation and Verification Specification (M7)
version: 0.1
status: draft
owner: TODO(supervisor)
last_updated: 2026-12-13
---

# Explanation and Verification Specification (FR-11, FR-13, FR-14, O7)

> Living specification for Step 9 (`M7`). Source spec: `specs/m7-explain-verify/spec.md`.
> Rule source: FR-11, FR-13 and FR-14 in `docs/01-requirements/srs.md` — the only rule
> source. No explanation feature is implemented unless the SRS asks for it. Free
> LLM adapters are built and key-blocked (Gemini free primary + Groq free backup,
> D93/D96; ADR-0006 annotated superseded in part), plus an optional local
> adapter (OpenAI-compatible server the user runs; `config/llm.yaml`,
> loopback-only by default, off by default — night run T3), and BYOK is
> deferred (ADR-0009). Without an available provider the deterministic
> fallback answers; the fake adapter is tests-only.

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
subject, an optional question, the Evidence and the findings). Real
implementations are built and key-blocked: `adapters/gemini_llm_adapter.py`
(Gemini free, primary) and `adapters/groq_llm_adapter.py` (Groq free,
backup) behind `adapters/failover_llm_adapter.py` (failover + circuit
breaker inside the config total budget), selected by
`adapters/adapter_factory.py` from `config/providers.yaml` (models,
timeouts, shadow prices) + `GEMINI_API_KEY` / `GROQ_API_KEY` in `.env`
only. The optional `adapters/local_llm_adapter.py` (any
OpenAI-compatible local server) may be named primary/backup in
`config/providers.yaml`; its URL, model, timeouts, and token limit live
in `config/llm.yaml` (`local` section), loopback-only unless
`allow_non_local: true` is set explicitly (then HTTPS is required),
needs no key (optional `LOCAL_SERVER_API_KEY` in `.env`), and its total
budget widens the shared failover budget when named. Naming `local`
while it is disabled in `config/llm.yaml` is a config error. One
provider available = that provider alone; none available, malformed
config, or all providers down = the deterministic fallback (§4), never
a fake draft pretending to be an LLM. The verifier, scope guard, and
fallback are identical for every provider. Disclosure: Gemini's free tier uses submitted
content to improve Google products with possible human review, so only
verified public figures and the question are sent — never personal data.
`adapters/fake_llm_adapter.py` is tests-only (explicit injection; a test
may pass a `draft_override` to feed the verifier a chosen draft, for
example a tampered number). Adopting a paid provider later = new adapter
class + registration in `adapter_factory.py` + config block + key (exact
steps in `backend/app/modules/m7_explain_verify/adapters/README.md`);
the verifier does not change.

## 3. Claim verifier (D2, FR-11)

`domain/verifier.py` checks every statement deterministically, one
`ClaimCheckResult` per statement, in order:

- `number`: supported only when `evidence_index` is in range and the value
  matches that Evidence record's `result` as a value at the stored
  legacy NUMERIC(20,6) comparison precision — both sides parsed as
  `Decimal` and compared after quantizing to 6 places
  (`domain/number_match.py`, the Step 8 D29 rule, retained as a tolerance
  for pre-0013 rows; storage is NUMERIC(38,12) since RM-04 and new
  evidence results match stored figures exactly). A non-decimal evidence result, an out-of-range index, or a
  mismatch blocks the claim with a reason.
- `evaluative`: supported only when a finding with the claimed `finding_id`
  exists in the findings given and its label equals the claimed label.
- `causal`: supported only when the `hypothesis` flag is true, and the
  displayed text is prefixed with "Hypothesis: " so the claim is marked
  clearly as a hypothesis. An unflagged causal claim is blocked.
- `plain`: text with no claim; always supported.

The displayed text itself is also guarded (`domain/text_guard.py`,
deterministic scans, never a model): every standalone numeric token in
the text must be the verified value or evidence-linked (dates and
identifier tokens such as `MET-005` / `10-K` are references, not
quantities; Urdu/Arabic-Indic digits are normalized before scanning);
advice / price-prediction / personalised-advice wording is blocked in
the generated text (English, Urdu script, common Roman Urdu), not only
in the question; and a statement that is not a flagged causal
hypothesis may not smuggle a causal claim with "because" / "due to" /
"led to" (or Urdu equivalents). Residual limit, stated honestly:
deterministic patterns cannot prove free-text semantics (a mislabelled
figure, a spelled-out number) — anything the guards block downgrades
the whole answer to the fallback.

An unsupported claim is BLOCKED: removed from the displayed answer and
recorded in `claims` with `supported=False` and a reason. The verifier is
plain code, never a model. M3/M5 code is not changed (the open D29 question
stays open).

## 4. Deterministic fallback (D3, FR-11)

When any claim in a draft is blocked — or no provider key is
configured, the provider config is malformed, every provider attempt
fails, or the daily LLM quota (config `llm.daily_call_quota`,
provisional) is reached — the displayed answer is the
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

Every LLM attempt is logged as one structured log line
(`domain/call_log.py`): provider, model name and version, token use,
response time, estimated cost 0 on the free tiers, plus shadow cost —
what the same tokens would cost on paid tiers, from the dated estimate
table in `config/providers.yaml` (recheck published pricing before
relying on a shadow figure). Failed attempts are recorded with a
sanitized reason category only; no prompt, response body, or key is
logged. With the test fake the logged values are the fake adapter's
declared values — model `fake-llm-adapter` version `1.0.0`, cost zero.
No cost number is invented.

## 8. Public API (D6, FR-22)

`api.py` exposes `explain_finding`, `explain_report`, `verify_statements`
and `check_question_scope` (the scope guard as its own function, so M8
never pays for a discarded generation); the router exposes three
versioned endpoints under `/api/v1/explain` (see `docs/03-design/api.md`).
Auth posture: the explain endpoints are unauthenticated (no login gate —
they explain already-computed analysis and verify caller-supplied
drafts) and per-IP rate limited from `config/rate_limits.yaml` (explain
30/min, verify 60/min, provisional); real LLM generations additionally
sit behind the daily quota guard. Whether they should require login is
an open decision (contrast M8, where every endpoint requires login). The request (company id, rule id) is validated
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
