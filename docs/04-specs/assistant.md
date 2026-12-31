---
id: DOC-ASSISTANT-SPEC
title: Fundamental Analyst Assistant Specification (M8)
version: 0.1
status: draft
owner: TODO(supervisor)
last_updated: 2026-12-13
---

# Fundamental Analyst Assistant Specification (FR-12, FR-13, FR-16, FR-17, O7)

> Living specification for Step 10 (`M8`). Source spec: `specs/m8-assistant/spec.md`.
> Rule source: FR-12, FR-13, FR-16 and FR-17 in `docs/01-requirements/srs.md` — the only rule
> source. No assistant feature is implemented unless the SRS asks for it. M7 built
> the hard parts — the claim verifier (with the displayed-text guard), the
> deterministic fallback, the scope guard, and the key-blocked Gemini/Groq free
> LLM adapters (D93/D96), plus an optional local LLM adapter (any
> OpenAI-compatible server the user runs; `config/llm.yaml`, loopback-only by
> default, off by default — night run T3) behind the same M7 port — and M8
> wires them into a conversation through M7's
> `api.py` only. No new verifier, no new scope guard, and the assistant answer
> path itself is unchanged by which M7 provider is configured: M8 answers stay
> deterministic drafts verified by M7 (§2), and any local-model draft goes
> through the identical verifier/scope/fallback rules. Voice
> transcription is Groq Whisper, key-blocked (D97); see §5.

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
statements carry the template wording — the deterministic-draft rule (calculate
nothing, invent nothing). The draft is verified by M7 `verify_statements` through M7's
`api.py`; any blocked claim switches the whole answer to M7's deterministic fallback.
M7's `explain_report` / `explain_finding` are used for the scope guard only, never for
answer text: their drafts do not cite the metric, period, formula and source in the text,
so an answer built from them could not meet the M8 invariant (§8).

Every number in the displayed text carries its metric, period, formula and source — in
the text itself and in `cited_evidence`. A question with no supporting evidence is "not
available" with a reason, never a guessed number. Comparison peers: named in the request,
else the first 3 suggested by M5 (D22's `MIN_PEERS = 3`). Numbers are compared as values
at the legacy NUMERIC(20,6) comparison precision, not as strings (Step 8 decision D29; storage is NUMERIC(38,12) since RM-04). The peer
range (min to max) has no Evidence result string of its own — M5's comparison evidence
result is the peer median — so the draft builder checks the range deterministically
against the peer values before displaying it; a mismatched range makes that metric not
comparable, never a shown number.

## 3. Scope guard wiring (D3, FR-13)

M7's scope guard is applied to every assistant question (typed or spoken) before any
explanation is generated, through M7's `api.py` only (the architecture tests forbid
importing another module's domain): `ask_question` calls M7's
`check_question_scope(question)` directly — the guard is its own api function, so no
generation is produced or discarded and no LLM quota is spent on the check. A
`scope_declined` result is returned as the answer (and saved to history) without any
further load; an in-scope question continues to the targeted M8 draft path (§2). No
new guard logic in M8. The decline text is M7's (D33). The generated-text side of
FR-13 is M7's displayed-text guard (`domain/text_guard.py` in M7): advice,
prediction, personalised-advice, unverified-number and smuggled-causal wording in a
draft blocks the claim and downgrades the answer to the deterministic fallback.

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
language, and `audio_base64`, null when the adapter produced no audio). The real
implementation is built and key-blocked: `adapters/groq_speech_adapter.py`
(Groq Whisper; model/timeout/retries and clip caps in `config/providers.yaml`
`voice.*`, key `GROQ_API_KEY` in `.env` only, selected and parsed by
`adapters/speech_factory.py` — the adapter receives its config injected and never
reads settings itself). Language is pinned `en`/`ur` from the user's selection,
never auto-detected (auto-detect can misclassify Urdu). No key or malformed config
= honest bilingual `provider_unavailable` (503) with typing as the fallback, never a
fake transcript. Disclosure: recorded audio is sent to Groq for transcription;
Groq states no training on customer data, logs possible up to 30 days unless
zero-retention is enabled. Audio safety: the base64 body is length-capped by schema
before decoding (5 MB clip cap, D75; duration cap 120s is recorder-enforced),
unknown containers are rejected by magic-byte check before any provider call, and
transient provider failures get one bounded retry. `adapters/fake_speech_adapter.py`
is tests-only, injected explicitly. `POST /api/v1/assistant/transcribe` is the
transcribe-only endpoint for the edit-before-ask flow (`{audio_base64, language?}`
-> `{transcript, language}`; nothing is asked or saved), so the user edits the
transcript before asking. `ask_question_by_voice` transcribes and then calls the
same ask flow with `input_method="spoken"`, so a spoken question goes through the
same classification, evidence use, claim verification and scope guard as a typed
question. Read-aloud is browser `speechSynthesis` with honest voice detection (a
real `ur-PK`/`ur` voice for Urdu, never Hindi/Arabic; no matching voice = honest
message), so backend `speak()` returns the verified text unchanged with
`audio_base64=None`. The spoken answer is the same verified text by construction:
`speak_text` is taken from the verified answer, never from the adapter. Voice is a
method only — it changes no answer content. Mobile has no native recording yet
(D90 remainder); the backend transcribe endpoint exists and web records.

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

`api.py` exposes `ask_question`, `ask_standalone_question`, `ask_question_by_voice`,
`transcribe_audio`, `list_history` and `get_history_entry`, and the router exposes six
versioned endpoints under `/api/v1/assistant`: `POST /ask`, `POST
/companies/{company_id}/ask`, `POST /transcribe`, `POST /companies/{company_id}/voice`,
`GET /history`, `GET /history/{entry_id}`. Standard error shape and request ID (FR-24).
Auth posture: login gate (`require_current_user`) on all six endpoints per FR-19.9/FR-20.2
(contrast M7 explain, unauthenticated + per-IP rate limited). Per-user rate limits
from `config/rate_limits.yaml` (ask 30/min; voice-ask and transcribe share
10/min so the two paths cannot be alternated to double the transcription quota;
provisional numbers). Voice also fails closed with 503 `provider_unavailable`
when transcription is unconfigured or the provider fails. No other module imports M8's domain or adapters. Domain errors use
`AssistantDomainError` (code + status), registered in `main.py` like the other modules'
errors.

## 7a. Standalone (no-company) assistant (FR-12, FR-17, FR-19)

`POST /api/v1/assistant/ask` takes the company optionally in the body. With
`company_id` it is exactly the company ask; without one,
`domain/standalone.py` answers educational, methodology, and product-help
questions deterministically — no LLM runs and no company figure is ever
stated. Definitions come from the published formula catalogue
(`config/metrics.yaml` names/groups plus the M3 registry formula text,
through M3's `api.py` `list_metric_catalogue`) and the glossary wording in
`domain/templates.py`, mirrored from `packages/i18n` (`docs.formulas`
measures / `docs.riskRules` checks) because the backend image does not ship
`packages/i18n`; a unit test asserts the mirror still matches the i18n
catalogue exactly. Risk-rule meanings name the rule from
`config/risk_rules.yaml`; limit values are never quoted, only described as
project-defined screening parameters. Routing mirrors the company path:
non-stock guard, then the M7 scope guard plus Roman Urdu advice phrasing,
then methodology topics (peer median/range, evidence, missing data, risk
checks, history, selecting a company), catalogue definitions, and finally
company-specific intents, which get an honest not-available answer asking
for a company first (a value question also gets the definition after that
line). Answers carry no claims and no cited evidence, because they state
no company figure. Language: an explicit `language` wins; otherwise the
question's script decides — Urdu script answers in Urdu, Roman Urdu
(Urdu in Latin script, e.g. "net margin kya hai") answers in Roman Urdu
with stored language `ur` — then the user's preference, then English.
Login is required (FR-19 history) and the answer is saved like any ask;
standalone history rows carry a null `company_id` (migration `0015`,
whose downgrade refuses while standalone rows exist). The web assistant
screen keeps its composer enabled without a selected company, with
educational starters and a standalone placeholder.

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
