# M8 — Fundamental Analyst Assistant

Objective O7. Answer natural-language questions with cited, verified answers.

Inputs: a user question and validated results. Outputs: a cited answer, or a refusal outside scope.

## What Step 10 built

- **Classifier** (`domain/classifier.py`): deterministic question classification into
  `metric`, `finding`, `comparison`, `definition`, `summary` or `unmatched`. Metric names
  from `config/metrics.yaml` + an alias table, longest phrase first; Urdu intent words;
  a 4-digit year selects the period, otherwise the latest period. No model decides routing.
- **Cited-answer drafts** (`domain/draft_builder.py`): deterministic drafts — number
  statements copy the Evidence result string verbatim — verified by M7
  `verify_statements` through M7's `api.py` only. M7's `explain_report` /
  `explain_finding` are used for the scope guard only, never for answer text (their
  drafts do not cite metric, period, formula and source in the text). The peer range is
  checked deterministically against the peer values before display.
- **Templates** (`domain/templates.py`): en + ur answer templates. Numbers, tickers,
  formulas and source names stay unchanged in both languages. Drafted Urdu wording is
  marked `TODO(supervisor)`.
- **History** (`models.py`, `repository.py`, `domain/history.py`): one immutable,
  append-only `assistant_history` row per ask (migration `0005_m8_assistant_history`),
  readable only by its owner, login required. Rows are keyed by user, not by snapshot.
- **Voice** (`adapters/speech_adapter.py`, `adapters/groq_speech_adapter.py`,
  `adapters/README.md`): speech behind an adapter interface. Transcription is Groq
  Whisper (model/timeout in `config/providers.yaml`, key in `GROQ_API_KEY`, language
  pinned en/ur); no key = honest bilingual `provider_unavailable`, never a fake
  transcript. Read-aloud is browser `speechSynthesis` with honest voice detection
  (Urdu only with a real Urdu voice), so backend `speak()` returns the verified text
  unchanged with no audio bytes. The fake adapter is tests-only, injected explicitly.
  The spoken answer is the verified answer by construction.
- **API** (`api.py`, `router.py`, `schemas.py`): `ask_question`,
  `ask_question_by_voice`, `list_history`, `get_history_entry`; four endpoints under
  `/api/v1/assistant` (ask, voice, history list, history entry), login gate on all four.

## Rules

- Every number in an answer carries its metric, period, formula and source — in the
  text and in `cited_evidence`. No supporting evidence means "not available", never a
  guess.
- M8 reuses M7's verifier, fallback, scope guard and fake adapter through M7's `api.py`
  only. No new LLM, no new verifier, no new scope guard, no real speech service.
- The scope guard runs on every question before any other load; the generated text is
  discarded and the targeted answer is built from the M8 draft path. One discarded
  generation per question is the accepted cost (see D40).
- If the history save fails, the ask fails — an answer is never returned without a
  saved record.
- Comparison peers: named in the request, else the first 3 suggested by M5.
