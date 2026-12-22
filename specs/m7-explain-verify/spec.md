# Spec: Explanation and verification layer
Objective: O7   Module: M7   Status: specified 2026-12-09 (Step 9)

## Purpose
Explain validated findings in plain words from structured evidence only,
verify every numerical and evaluative statement against its supporting
Evidence before display, show a deterministic answer when verification
fails, decline out-of-scope requests, and own the FR-14 educational notice
as a shared translatable string. The LLM only explains validated results:
it never extracts, calculates or invents numbers, never sees the database
or an external source. The LLM provider is TBD (ADR-0006) and BYOK is
deferred (ADR-0009), so the LLM sits behind an adapter interface in
`adapters/` and the only implementation in this step is a deterministic
fake adapter used by the tests. The claim verifier is deterministic code,
never a model. This step does NOT build the assistant conversation
(Step 10 / M8), any screen (Step 11 / M9) or evaluation (Step 12 / M10).

## Requirements

- **M7-01 (FR-11, D1):** Explanation shape. The explanation shape is the
  existing shared contract `VerifiedExplanation` in
  `backend/app/contracts/assistant.py` (contract `1.0.0`, already defined
  in Step 1 with `answer_text`, `mode`, `language`, `claims`,
  `cited_evidence`, `generated_at`): no new contract file. This step adds
  two shapes to that same file — `ExplanationStatement` (one statement in
  a generated draft, with a `kind` of `number`, `evaluative`, `causal` or
  `plain`) and `LlmCallRecord` (NFR-9 call log: model name and version,
  token use, response time, estimated cost) — and one field to
  `VerifiedExplanation`: `notice_key`, default `"app.educationalNotice"`
  (see M7-05). The generator receives only the report or finding plus its
  Evidence (verified numbers only), never the database and never an
  external source. The LLM adapter interface lives in
  `adapters/llm_adapter.py` (`LlmAdapter` protocol: `explain(prompt)`,
  `model_name`, `model_version`); the only implementation is the
  deterministic fake adapter in `adapters/fake_llm_adapter.py`, which
  builds its draft from the Evidence it is given, copying evidence result
  strings verbatim — it calculates nothing and invents nothing. No
  provider SDK, no model name invented, no network call.
- **M7-02 (FR-11, D2):** Claim verifier. `domain/verifier.py` checks
  every statement in a draft deterministically against the Evidence (and,
  for evaluative statements, the findings) it is given, and returns one
  `ClaimCheckResult` per statement:
  - `number`: the statement carries a decimal `value` and an
    `evidence_index`. It is supported only when the index is in range and
    the value matches that Evidence record's `result` as a value at the
    stored NUMERIC(20,6) precision — both sides parsed as `Decimal` and
    compared after quantizing to 6 places (the Step 8 D29 rule: "0.12" vs
    "0.120000" match; a value further apart is a real mismatch). A
    non-decimal evidence result, an out-of-range index, or a mismatch
    blocks the claim with a reason.
  - `evaluative`: the statement carries a `finding_id` and a `label`. It
    is supported only when a finding with that id exists in the findings
    given and its label equals the claimed label. Anything else is
    blocked with a reason.
  - `causal`: the statement carries a `hypothesis` flag. It is supported
    only when the flag is true, and the displayed text is prefixed with
    "Hypothesis: " so the claim is marked clearly as a hypothesis. An
    unflagged causal claim is blocked with a reason.
  - `plain`: text with no claim; always supported.
  An unsupported claim is BLOCKED: removed from the displayed answer and
  recorded in `claims` with `supported=False` and a reason. The verifier
  is plain code, never a model. M3/M5 code is not changed (the open D29
  question stays open).
  - Amendment (displayed-text + period guard): the words that will be
    shown are checked too, not only the structured fields. Every figure
    in the text must trace to the evidence (exact or canonical plain
    form), advice/prediction and unflagged causal text blocks, and a
    reporting-period claim in the text (full date, month-year, quarter,
    or a year named as a period, English or Urdu digits) must match the
    evidence period when that period is known — from the caller's
    per-record `periods`, a `period_end`/`target_period_end` evidence
    input, or the linked finding. The right figure under the wrong
    reporting year blocks like a wrong figure (`domain/period_guard.py`).
    When a figure's period is not supplied and its Evidence carries no
    period input, its period claims stay unjudged, never guessed.
- **M7-03 (FR-11, D3):** Deterministic fallback. When any claim in a
  draft is blocked, the displayed answer is the deterministic template
  answer built from the evidence only (`domain/fallback.py`): for a
  finding, one line naming the rule, its reason and its evidence result;
  for a report, one line per computed metric ("Metric {name}
  ({metric_id}) for {period_end}: {value}") plus one line per finding.
  No unverified LLM text and no guessed number is ever shown, and the
  mode is `deterministic_fallback`. When every claim is supported the
  mode is `llm_verified` and the answer is the supported statements
  joined in order. Explanations are generated on demand, not stored: no
  new migration in this step, no new table, no M7 persistence at all —
  so the EXISTS read-back pattern does not apply (there is nothing to
  read back).
- **M7-04 (FR-13, D4):** Scope guard. `domain/scope_guard.py` classifies
  an optional user question deterministically (keyword matching, plain
  code, no model): buy / sell / hold advice, price predictions and
  personalised advice are out of scope. An out-of-scope question is
  declined before any explanation is generated: the answer mode is
  `scope_declined` and the text declines and explains what the system
  can answer ("I can explain the figures and findings in this company's
  analysis, using only the verified evidence. I don't give buy, sell or
  hold advice, price predictions, or personal advice."). No redirect
  target is invented. A causal claim beyond the evidence is handled by
  M7-02 (marked as a hypothesis, or blocked when it cannot be marked).
- **M7-05 (FR-14, D5):** Educational notice. The notice text is owned as
  the shared translatable string `app.educationalNotice` in
  `packages/i18n/src/en.json` and `packages/i18n/src/ur.json` (already
  present: "Educational decision-support tool only — not regulated
  investment advice."), so Step 11 renders it on report and assistant
  screens. Every `VerifiedExplanation` carries the key in `notice_key`.
  No screen is built in this step. A test asserts the key exists with
  non-empty text in both locales.
- **M7-06 (FR-22, D6):** Public API. `api.py` exposes `explain_finding`,
  `explain_report` and `verify_statements`, and the router exposes three
  versioned endpoints under `/api/v1/explain`: `POST
  /companies/{company_id}/findings/{rule_id}`, `POST
  /companies/{company_id}/reports`, `POST /verify`. Standard error shape
  and request ID (FR-24). No other module imports M7's domain or
  adapters. M7 reads figures only through the M6/M4/M2 public APIs
  (`build_report`, `list_latest_findings`, `get_company`,
  `list_valid_statements`).
- **M7-07 (NFR-9):** Call logging. Every LLM call is logged as one
  structured log line (`domain/call_log.py`): model name and version,
  token use, response time and estimated cost from the `LlmCallRecord`.
  With the fake adapter the logged values are the fake adapter's
  declared values — model `fake-llm-adapter` version `1.0.0`, tokens as
  the deterministic word count of prompt plus draft, response time
  measured, estimated cost zero (the fake costs nothing). No cost number
  is invented. Real values come with the real provider.
- **M7-08 (FR-24, fail closed):** An unknown company returns 404, a
  company with no validated statements returns 422 `insufficient_data`
  with a reason, an unknown rule id returns 404, and a finding with no
  persisted run returns 404 — never a guessed explanation. The request
  (company id, rule id) is validated before any input is loaded, so a
  load failure is never misreported as 404 (Step 6 lesson 2).
- **M7-09 (standing rules):** No real LLM call, no network call, no
  provider SDK, no invented provider/model/cost numbers. No Yahoo
  Finance anywhere. Test fixtures use clearly-labelled synthetic values
  ("TEST"). No hard-coded user-visible strings beyond the English
  template/decline texts in this step — their Urdu wording is a
  supervisor decision (D36).
- **M7-10 (invariant):** The M7 invariant placeholder
  `test_llm_number_without_evidence_is_blocked` in
  `backend/tests/invariants/test_invariants.py` is UN-SKIPPED and
  rewritten as a real test: a number statement with no supporting
  Evidence is blocked and the answer falls back to the deterministic
  template.

## Acceptance criteria
- GIVEN a finding with its Evidence WHEN an explanation is generated THEN
  every number in it comes from the Evidence and the generator received
  no database or external-source access.
- GIVEN a generated explanation WHEN it is verified THEN every numerical
  statement matches an Evidence result (at stored precision) and every
  evaluative statement matches a finding/label in the evidence; GIVEN a
  statement with no supporting Evidence WHEN verified THEN it is blocked
  (removed, recorded as blocked) and never displayed as verified.
- GIVEN a failed verification WHEN the answer is shown THEN it is the
  deterministic template answer built from the evidence — no unverified
  LLM text, no guessed number.
- GIVEN a request for buy/sell/hold advice, a price prediction or
  personalised advice WHEN asked THEN the system declines and explains
  what it can answer; GIVEN a causal claim beyond the evidence WHEN
  stated THEN it is marked clearly as a hypothesis.
- GIVEN the report or assistant screen WHEN rendered THEN the
  educational-not-regulated-advice notice is available as a shared
  translatable string for the screen to display (no screen is built in
  this step).
- GIVEN a company with no validated data or no report WHEN an explanation
  is requested THEN it returns `insufficient_data` / "not available"
  with a reason, never a guessed explanation.
- GIVEN the test suite WHEN inspected THEN every fixture is clearly
  synthetic ("TEST"); no test calls the internet or a real LLM; no
  provider, model or cost number is invented.
- `make check` exits 0 with zero warnings; backend pytest shows the new
  tests passing with the old 366 still green and the M7 invariant
  UN-SKIPPED and passing; `gitleaks detect` clean; no banned wording
  ("US only" etc.) anywhere new.

## Inputs and outputs
Inputs: a `CompanyReport` (M6 `build_report`) or one `RiskFinding` (M4
`list_latest_findings`) with its Evidence; an optional user question.
Outputs: a `VerifiedExplanation` (mode `llm_verified` /
`deterministic_fallback` / `scope_declined`) with its `claims` and
`cited_evidence`, or a standard domain error (404 / 422).

## Decisions (D0–D6, recorded for the end of the project)
- **D0 — Scope.** FR-11 + FR-13 + FR-14 as worded in the SRS. FR-12
  (assistant question answering) belongs to Step 10 / M8, not this step.
  (Note: the RTM maps the user-facing FR-13 behaviour to M8 and the
  FR-14 screen rendering to M9; M7 provides the scope guard and the
  notice string those modules consume.)
- **D1 — Explanation shape.** The existing shared contract
  `VerifiedExplanation` (`backend/app/contracts/assistant.py`) plus two
  new shapes in the same file (`ExplanationStatement`, `LlmCallRecord`)
  and the `notice_key` field. Generator input is report/finding +
  Evidence only.
- **D2 — Claim verification.** Number match at NUMERIC(20,6) as values
  (D29 rule); evaluative match by finding id + label; causal claims
  need the hypothesis flag and are prefixed "Hypothesis: "; unsupported
  claims are blocked (removed, recorded).
- **D3 — Deterministic fallback + persistence.** Any blocked claim
  switches the whole answer to the deterministic template; no new
  migration, explanations generated on demand, not stored.
- **D4 — Scope guard.** Deterministic keyword classification; decline
  with an explanation of what the system can answer; no redirect target
  invented; causal claims marked as hypotheses.
- **D5 — FR-14 notice.** Shared translatable string
  `app.educationalNotice` (en + ur, already present); carried on every
  explanation as `notice_key`.
- **D6 — API shape.** `explain_finding` / `explain_report` /
  `verify_statements` on `m7_explain_verify/api.py`; three endpoints
  under `/api/v1/explain`.

## Out of scope
The assistant conversation itself — question classification beyond the
scope guard, question answering, assistant history (Step 10 / M8), UI
rendering or screens (Step 11 / M9), evaluation (Step 12 / M10), a real
LLM provider or model, BYOK, price provider selection or fetching,
changing metric formulas, risk rules, peer logic or report logic,
inventing explanation figures, or real-company seed data beyond the test
fixtures.

## Open questions
- D30–D36 in `docs/06-management/pending-decisions.md` §10 and section
  D of the handover decisions list (next numbers after D29): explanation
  shape (D30), verification rule (D31), fallback + no-store (D32),
  scope-guard decline wording (D33), notice ownership (D34), API shape
  (D35), English-only template/decline text pending Urdu wording (D36).
  All `TODO(supervisor)`.
