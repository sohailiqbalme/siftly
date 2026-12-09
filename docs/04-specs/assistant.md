---
id: DOC-ASSISTANT-SPEC
title: Fundamental Analyst Assistant Specification (M8)
version: 0.1
status: draft
owner: TODO(supervisor)
last_updated: 2026-12-09
---

# Fundamental Analyst Assistant Specification (FR-12, FR-13, FR-16, FR-17, O7)

> Living specification for Step 10 (`M8`). Source spec: `specs/m8-assistant/spec.md`.
> Rule source: FR-12, FR-13, FR-16 and FR-17 in `docs/01-requirements/srs.md` — the only rule
> source. No assistant feature is implemented unless the SRS asks for it. M7 already built
> the hard parts — the claim verifier, the deterministic fallback, the scope guard and the
> fake LLM adapter — and M8 wires them into a conversation through M7's `api.py` only. No
> new LLM, no new verifier, no new scope guard.

## 1. Question classification (D1, FR-12)

`domain/classifier.py` classifies a question deterministically (plain keyword/intent rules,
no model decides routing) into `metric`, `finding`, `comparison`, `definition`, `summary`
or `unmatched`, and identifies the relevant metric ids, rule ids and period year. Metric
names come from `config/metrics.yaml` (the registry is the single source of truth) plus a
small alias table (`roe`, `p/e`, `fcf`, ...); longer phrases match first, so "free cash
flow margin" (MET-016) wins over "free cash flow" (MET-015), and matched spans are blanked
out so shorter phrases inside a longer match cannot also match. A bare word such as
"margin" matches every metric whose name contains it. Rule ids match directly
(`RULE-001`–`RULE-008`); "risk" / "finding" / "findings" ask about all latest findings.
Comparison words ("compare", "versus", "peer", "median", ...) always mean `comparison`,
carrying any metric named. A definition word plus a metric/rule match is `definition` —
"What is the \<metric\>" asks for the value, "What is \<metric\>" asks for the meaning.
Urdu intent words are matched too ("موازنہ", "خطرہ", "خلاصہ", "کیا ہے"); metric and rule
matching uses the English names and ids, because metric names stay unchanged across
languages (FR-17). A 4-digit year selects that period; without one the latest period is
used. Anything matching nothing is `unmatched` and is answered "not available" with a
reason, never a guess.

## 2. Cited answers (D2, FR-12)

The answer shape reuses the existing shared contract `VerifiedExplanation`
(`backend/app/contracts/assistant.py`): `answer_text`, `mode`
(`llm_verified` / `deterministic_fallback` / `scope_declined`), `language`, `claims`,
`cited_evidence`, `generated_at`, plus `notice_key`. Two shapes were added to that same
file: `AssistantAnswer` (the ask response: the `VerifiedExplanation`, the `history_id`
of the saved entry, the `input_method`, the `speak_text` when speech was requested, and
`audio_base64`, null when the speech adapter produced no audio) and
`AssistantHistoryEntry` (one saved question + verified answer). No new contract file.

Evidence is loaded only through public APIs: metrics via M3 `list_latest_metrics`,
findings via M4 `list_latest_findings`, peer comparison via M5 `compare_peers` (on
demand, never persisted by M8), the report via M6 `build_report`. Every intent's answer
is a deterministic draft built by `domain/draft_builder.py` — number statements copy the
Evidence result string verbatim, evaluative statements copy a finding id + label, plain
statements carry the template wording — exactly the fake adapter's rule (calculate
nothing, invent nothing). The draft is verified by M7 `verify_statements` through M7's
`api.py`; any blocked claim switches the whole answer to M7's deterministic fallback.
M7's `explain_report` / `explain_finding` are used for the scope guard only, never for
answer text: their drafts do not cite the metric, period, formula and source in the text,
so an answer built from them could not meet the M8 invariant (§8).

Every number in the displayed text carries its metric, period, formula and source — in
the text itself and in `cited_evidence`. A question with no supporting evidence is "not
available" with a reason, never a guessed number. Comparison peers: named in the request,
else the first 3 suggested by M5 (D22's `MIN_PEERS = 3`). Numbers are compared as values
at the stored NUMERIC(20,6) precision, not as strings (Step 8 decision D29). The peer
range (min to max) has no Evidence result string of its own — M5's comparison evidence
result is the peer median — so the draft builder checks the range deterministically
against the peer values before displaying it; a mismatched range makes that metric not
comparable, never a shown number.

## 3. Scope guard wiring (D3, FR-13)

M7's scope guard is applied to every assistant question (typed or spoken) before any
explanation is generated. The guard lives inside M7's `explain_*` entries and is reached
only through M7's `api.py` (the architecture tests forbid importing another module's
domain): `ask_question` calls `explain_report(db, company_id, question=question)` first;
a `scope_declined` result is returned as the answer (and saved to history) without any
further load. For every other intent the generated text is discarded and the targeted
answer is built from the M8 draft path instead. That one discarded generation per
question is a deliberate trade-off of reusing the guard through `api.py` only (the fake
adapter is free and deterministic, and the call is logged under NFR-9); when a real
provider is chosen, M7 should expose the guard as its own api function so M8 stops
paying for it. No new guard logic in M8. The decline text is M7's (D33).

## 4. Assistant history (D4, FR-12, FR-19.9)

Questions and verified answers are persisted per logged-in user in a new table
`assistant_history` (migration `0005_m8_assistant_history`): one immutable, append-only
row per ask — id, user id (FK `users.id`, cascade on account delete), company id (FK
`companies.id`), question, input method (`typed` / `spoken`), language, `answer_json`
(the full `VerifiedExplanation`, Decimals as strings), created at. Rows are never edited
(a `before_update` guard raises on in-place update). History is readable only by its
owner: `list_history` / `get_history_entry` take the authenticated user id, and an entry
belonging to another user returns 404 (never revealing it exists). No history is ever
stored for an anonymous caller — the ask endpoints require login (M11
`require_current_user`), so there is no anonymous ask path. Retention: entries are kept
until the account is deleted (the FK cascade removes them); no expiry period is set.
`list_history` takes `limit` (default 20, max 100) and `offset` (default 0). History rows
are keyed by user, not by snapshot, so the snapshot EXISTS read-back pattern does not
apply here — but an interleave regression test proves other modules' snapshot writes
never affect the history listing. The spec justifies the table: no existing table can
hold a per-user question + verified answer (the same reason as D25).

## 5. Voice input/output (D5, FR-16)

Speech sits behind an adapter interface in `adapters/speech_adapter.py` (`SpeechAdapter`
protocol: `transcribe(audio: bytes, language: str) -> str` and `speak(text: str,
language: str) -> SpeechOutput`, where `SpeechOutput` carries the text to speak, its
language, and `audio_base64`, null when the adapter produced no audio). The only
implementation is `adapters/fake_speech_adapter.py` (`FakeSpeechAdapter`): `transcribe`
ignores the audio bytes and returns a fixed canned transcript for the test fixture,
`speak` returns the verified text unchanged, marked for speech, with no audio bytes. No
provider is chosen, no real STT/TTS SDK, no network. `ask_question_by_voice` transcribes
and then calls the same ask flow with `input_method="spoken"`, so a spoken question goes
through the same classification, evidence use, claim verification and scope guard as a
typed question. The spoken answer is the same verified text by construction: `speak_text`
is taken from the verified answer, never from the adapter — the adapter only supplies
audio bytes (none from the fake). Voice is a method only — it changes no answer content.

## 6. English and Urdu answers (D6, FR-17)

The request carries an optional `language` (`en` / `ur`); when absent it defaults to the
logged-in user's M11 `language_preference`, and then to English. Answer templates live in
`domain/templates.py` (en + ur). Numbers, tickers, formulas and source names stay
unchanged in both languages. The Urdu wording of the M7 fallback/decline texts (Step 9
decision D36, still open) is handled here: M8 drafts the Urdu decline and the
not-available/citation templates in the spec and marks each `TODO(supervisor)` for
confirmation — no supervisor wording exists yet. Dynamic reason text produced by the
analysis stays in English inside a Urdu sentence — it is system-generated content, not
template wording. The answer payload carries its `language`
(`VerifiedExplanation.language`) so Step 11 can lay Urdu out right-to-left; RTL layout
itself is Step 11 rendering work, not this step. The full UI language switch belongs to
Step 11.

## 7. Public API (D7, FR-22)

`api.py` exposes `ask_question`, `ask_question_by_voice`, `list_history` and
`get_history_entry`, and the router exposes four versioned endpoints under
`/api/v1/assistant`: `POST /companies/{company_id}/ask`, `POST
/companies/{company_id}/voice`, `GET /history`, `GET /history/{entry_id}`. Standard error
shape and request ID (FR-24). Login gate (`require_current_user`) on all four endpoints
per FR-19.9/FR-20.2. No other module imports M8's domain or adapters. Domain errors use
`AssistantDomainError` (code + status), registered in `main.py` like the other modules'
errors.

## 8. Fail closed and the M8 invariant (FR-24)

An unknown company returns 404, a company with no validated statements returns 422
`insufficient_data` with a reason, a history entry that does not exist (or belongs to
another user) returns 404, an unknown peer company returns 404, and a question with no
supporting evidence returns a "not available" answer — never a guessed answer. The
request (company id, question, peer list) is validated before any input is loaded, so a
load failure is never misreported as 404. If the history save fails, the ask fails with
the standard error rather than returning an answer with no saved record. The M8
invariant, tested un-skipped in `backend/tests/invariants/test_invariants.py`: an
assistant answer never shows a number without its metric, period, formula and source —
every decimal number in the answer text is backed by a cited Evidence result (at stored
precision), formula, or input value, and every cited record carries a formula, source
and filing reference.

## 9. Shared fix found by this step

The M6 fixture `make_peer_metric` builds its comparison Evidence with empty inputs, but
real M5 evidence carries the peer values in its inputs (`peer.{company_id}.value`) — the
invariant test builds its comparison evidence with those inputs, because the peer min/max
numbers in an answer are backed by them.
