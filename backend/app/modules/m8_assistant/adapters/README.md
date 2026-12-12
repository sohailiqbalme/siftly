# M8 speech adapters (FR-16)

Voice is an input/output channel only: the transcript is asked exactly
like a typed question, and read-aloud speaks the same verified answer
text. Every implementation sits behind the `SpeechAdapter` port in
`speech_adapter.py` (`transcribe(audio, language) -> str`,
`speak(text, language) -> SpeechOutput`, failures raise
`SpeechProviderError`).

## Current implementation (free, 2026-12-12)

- **Speech-to-text:** `GroqWhisperSpeechAdapter`
  (`groq_speech_adapter.py`) — Groq Whisper, model/timeout/base URL from
  `config/providers.yaml` (`voice.groq`), key from `GROQ_API_KEY` in the
  environment. Language is pinned `en`/`ur` from the user's selection,
  never auto-detected. No key = voice honestly unavailable
  (`provider_unavailable`, bilingual); typing remains the fallback.
  Disclosure: recorded audio is sent to Groq for transcription; Groq
  states no training on customer data, logs possible up to 30 days
  unless zero-retention is enabled on the account.
- **Text-to-speech:** browser `speechSynthesis` in the frontend
  assistant feature, with honest voice detection (a real `ur-PK`/`ur`
  voice for Urdu, `en*` for English; no matching voice = honest
  message, never a wrong-language voice). Backend `speak()` therefore
  returns the verified text unchanged with `audio_base64=None`.
- **Tests:** `FakeSpeechAdapter` — deterministic, injected explicitly
  in tests only, never the runtime default.

## Adopting another provider later (paid or local)

No redesign, but not config-only. Exact steps: (1) write a new class
implementing `SpeechAdapter` (`transcribe` / `speak`, failures raise
`SpeechProviderError`, language pinned en/ur, key only in a header);
(2) register it in `speech_factory.py` — provider selection and config
parsing live there and the adapter receives its config injected, never
self-configuring; (3) name it in `voice.stt_provider` and add its
`voice.<provider>` block (model, HTTPS base URL, timeout, retries) to
`config/providers.yaml`; (4) add the key field to `Settings` as
`SecretStr` plus `.env.example`, read via `.get_secret_value()` in the
factory; (5) fixture tests with `httpx.MockTransport` (no network):
pinned language, container rejection, transient retry, sanitized
errors, no-key fail-closed. Cache/UI notes: the factory adapter cache
(keyed by config + key digest) needs no change; update the audio
disclosure wording (UI + privacy i18n en+ur) for the new provider's
retention/training terms, and re-check the clip caps
(`voice.max_audio_bytes` / `max_duration_seconds`) and the per-user
voice rate limit against its quota. Engines, contracts, verifier and
answer UI do not change.

Urdu model trade-off: the configured `whisper-large-v3-turbo` favours
latency; full `whisper-large-v3` is generally more accurate for Urdu.
Pinned `language=ur` plus the editable transcript mitigate; switching
models is a config-only change.

Known future options (researched 2026-12-11, not implemented):

- **Piper local TTS** — offline `ur_PK` voices exist, no quota, text
  never leaves the machine. Not implemented in this phase: the engine
  is GPL-3.0 and each voice is roughly 60 MB, so licence duties and
  packaging size need a decision first. If adopted, it would fill
  `SpeechOutput.audio_base64` from `speak()`.
- **Microsoft Azure Speech (F0 free tier, then paid)** — supported
  `ur-PK-UzmaNeural` / `ur-PK-AsadNeural` voices; the supported route
  to server-side Urdu TTS if browser voices prove too inconsistent.
  Needs an Azure account and key; account/card eligibility unverified.
- **Local Whisper / Cloudflare Workers AI Whisper** — alternative STT
  behind the same port if Groq limits or terms stop fitting; keep the
  language pin and the editable transcript either way.
