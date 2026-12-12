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
  `adapters/speech_factory.py`, `adapters/README.md`): speech behind an adapter
  interface. Transcription is Groq Whisper (model/timeout in
  `config/providers.yaml`, key in `GROQ_API_KEY`, language pinned en/ur);
  provider selection and config parsing live in `speech_factory.py` and the
  adapter receives its config injected (never self-configuring); malformed
  config or no key = honest bilingual `provider_unavailable`, never a fake
  transcript. The built adapter is cached so its HTTP client is reused.
  Model trade-off: the configured `whisper-large-v3-turbo` is the faster
  distilled model; the full `whisper-large-v3` is generally more accurate
  for Urdu at higher latency — pinned language plus the editable transcript
  mitigate the gap, and switching is a config-only change. Audio safety:
  `audio_base64` is length-capped by schema before decoding (5 MB clip cap,
  D75), unknown containers are rejected by magic-byte check, transient
  provider failures get one bounded retry, and a per-user transcription
  rate limit is shared by voice-ask and transcribe. Read-aloud is browser
  `speechSynthesis` with honest voice detection (Urdu only with a real Urdu
  voice), so backend `speak()` returns the verified text unchanged with no
  audio bytes. The fake adapter is tests-only, injected explicitly. The
  spoken answer is the verified answer by construction.
- **API** (`api.py`, `router.py`, `schemas.py`): `ask_question`,
  `ask_question_by_voice`, `transcribe_audio`, `list_history`,
  `get_history_entry`; five endpoints under `/api/v1/assistant` (ask,
  transcribe, voice, history list, history entry), login gate on all five,
  per-user rate limits on ask (30/min) and voice/transcribe (10/min,
  provisional). Transcribe-only contract for the edit-before-ask flow:
  `POST /api/v1/assistant/transcribe` with `{audio_base64, language?}` ->
  `{transcript, language}`; nothing is asked or saved.

## Rules

- Every number in an answer carries its metric, period, formula and source — in the
  text and in `cited_evidence`. Drafts emit one number statement per figure
  (its text contains exactly the verified value) plus a separate plain
  citation statement, so M7's displayed-text guard passes deterministic
  answers; peer range ends get derived Evidence records. No supporting
  evidence means "not available", never a guess.
- M8 reuses M7's verifier (with displayed-text guard), fallback, scope guard
  (`check_question_scope`) and key-blocked Gemini/Groq adapters through M7's
  `api.py` only. No new LLM, no new verifier, no new scope guard. Speech is
  Groq Whisper behind the adapter port (key-blocked, D97); fakes are tests-only.
- The scope guard runs on every question before any other load; the generated text is
  discarded and the targeted answer is built from the M8 draft path. One discarded
  generation per question is the accepted cost (see D40).
- If the history save fails, the ask fails — an answer is never returned without a
  saved record.
- Comparison peers: named in the request, else the first 3 suggested by M5.
