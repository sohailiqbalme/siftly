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

No redesign: write a new class implementing `SpeechAdapter`, select it
in `api.py`'s `_default_speech_adapter()` (or via
`voice.stt_provider` in `config/providers.yaml`), and put its key in
the environment. Engines, contracts, verifier and UI do not change.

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
