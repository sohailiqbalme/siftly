# Free providers behind universal adapters — spec

Sohail's ruling (2026-12-12): no budget for paid things; free providers
and methods only; build universal so a paid provider can be adopted
later without struggle (new adapter + registration + config + key, not config-only, never a redesign
of engines, contracts, or UI).

## Rules that do not change
- No sample data. Real adapter data with source + date, or fail-closed
  "Not available" naming the missing source/key.
- No FYP identity in product UI. EN + Urdu i18n; no key removed/renamed.
- LLM explains verified figures only; claim verifier always applied;
  deterministic fallback when providers are down or unconfigured.
- No personal data to any provider. Keys in env only, never in git,
  logs, or URLs. Tests never call real providers or the internet.
- Yahoo rejected. Tiingo backup-only, not implemented. No FRED anywhere.
- FinBERT / PSX pilot: not in this phase (decide later).

## 1. Prices (M1, existing MarketDataSource port)
- Two concrete free EOD adapters behind the port: Twelve Data Basic
  and Massive (Polygon) Stocks Basic. Daily bars, explicitly unadjusted
  (Twelve Data `adjust=none`, Massive `adjusted=false`; the basis is
  stored on every bar with provider + retrieved-at + correction version).
- Selection precedence (fixed): a non-empty env `PRICE_PROVIDER` wins
  over `price.provider` in config/providers.yaml; `PRICE_PROVIDER=none`
  explicitly disables prices; unset/blank env uses YAML; an unknown
  value fails closed and never falls back. Missing key or malformed
  config = same fail-closed (PRICE_PROVIDER_UNAVAILABLE, no bars, price
  metrics stay Not available). Hard-coded endpoints are never resurrected
  from a broken config.
- Identity: the port carries the expected market/currency/exchange; the
  adapter verifies the provider-returned symbol/currency/exchange and
  fails closed on mismatch or a missing field. Bars are never relabelled
  (no USD default, no exchange default — US ingest never assumes
  XNAS/NASDAQ; the MIC is explicit, from SEC submissions directory
  data, or from a stored instrument, else price ingest fails closed
  with EXCHANGE_MIC_UNRESOLVED while statements still ingest). Massive
  covers US/USD listings on known US MICs only, requires that
  explicit/resolved MIC (its aggregates carry no exchange field), and
  fails closed for any other identity before calling.
- Completed sessions only: ingest caps at the latest session that has
  closed plus the provider delay (market calendar in config); an
  incomplete current-session bar is excluded. Repeat ingests fetch
  incrementally (latest stored bar minus a correction overlap), and
  provider corrections upsert in place with a version bump and
  retrieved-at provenance; a corrected bar loses its validation status
  until M2 revalidates it.
- Pacing/timeout/retry, daily call quota, and response-size caps per
  provider free limits (config/providers.yaml). Per-IP rate limit on
  POST /acquisition/ingest. Ingest is unauthenticated today because the
  web UI triggers it without a login — **decision needed** before public
  deployment: require auth or keep rate-limit-only.
- Latest price: GET /acquisition/companies/{id}/price returns as-of
  labelling only (trade date, provider, currency, exchange, adjustment,
  retrieved-at, staleness label) for the latest *validated* bar — the
  raw close is never publicly displayed (non-display licences).
  Deterministic provider precedence is in config.
- Price metrics resolve the latest close inside a freshness window
  before period end, require price/statement currency compatibility,
  resolve same-date providers by precedence (conflicting closes with no
  winner fail closed), and record provider/trade-date/currency/
  adjustment/retrieved-at in the metric Evidence inputs.
- Paid adoption: new adapter class implementing MarketDataSource +
  PRICE_PROVIDER value + key env var. Documented in adapters README.

## 2. Macro (M1, MacroDataSource port)
- Treasury daily par yield curve (no key), BLS (no-key v1 route;
  optional free key), BEA (free UserID via env; missing = unavailable).
  These are United States sources, labelled `market_code=US` in every
  response; `GET /api/v1/acquisition/macro?market=PK` (any non-US
  market) returns per-indicator `unsupported_market` — US series are
  never relabelled. Another market = new adapters behind the port.
- Fetch-through with in-process cache (TTL in config); no DB storage.
  Single-flight refresh (lock never held across a fetch), short
  negative-cache TTL for partial/failed snapshots, cache stamped after
  the fetch completes. Per-IP rate limit on the endpoint; daily call
  quota guard per source.
- Endpoint: GET /api/v1/acquisition/macro
  Response: { market_code, retrieved_at, retrieved_on, attributions:
  [{source, attribution, disclaimer}], indicators: [{id, source, value
  (string), unit, period, observed_on, retrieved_at, retrieved_on,
  derived, market_code, attribution, disclaimer}], unavailable: [{id,
  source, reason_code, market_code, attribution, disclaimer}] }.
  Frontend maps id -> i18n label and reason_code -> i18n message.
  Reason codes are stable machine codes, never sentences or env-var
  names: not_configured, source_unavailable, insufficient_data,
  duplicate_series, invalid_observation, implausible_value,
  future_observation, stale_observation, unsupported_market.
- Validation: future, implausible (config ranges), stale (config
  freshness windows), wrong-unit, and duplicate/conflicting series fail
  closed per-indicator; one bad series never kills its source. BEA rows
  match by exact series description (never substring) with month/year
  validation. Values are strings (Decimal-safe). Derived values
  (spread, YoY) labelled derived.
- Series ids: treasury_2y, treasury_10y, treasury_10y_2y_spread,
  cpi_yoy, core_cpi_yoy, unemployment_rate, real_gdp_growth, pce_yoy,
  core_pce_yoy. Unverifiable series fail closed per-indicator.
- Paid adoption: same port, new adapter + registration in the composition root/factory + config + key (not config-only; exact steps in each adapters README).

## 3. LLM (M7, existing LlmAdapter port)
- Gemini free primary, Groq free backup, failover adapter.
  Models/timeouts/shadow prices in config/providers.yaml. Keys travel
  in headers only (Gemini `x-goog-api-key`, Groq Bearer), never in a
  URL, log, or cache key (cache identity holds key digests only).
  Malformed config (empty model, non-HTTPS base URL, non-positive
  timeout/budget, unknown provider) fails closed to the fallback.
- Structured JSON statements, strict bounded schema (unknown fields
  forbidden, at most 8 statements, capped text length);
  schema-invalid = provider failure, with reported token usage still
  recorded. Invalid token counts (negative/float/non-numeric) are
  provider failures too. Every adapter failure is sanitized to a
  reason category so the backup is always tried.
- Fact pack: each evidence line carries metric name, period, unit,
  currency, source, filing/field, formula, result and as-of date
  ("not available" when the caller cannot supply a field, never
  guessed); finding reasons are stripped of numbers not linked to the
  finding's evidence. Answer language is the caller's explicit
  selection when given, never inferred from script alone.
- Verifier checks the displayed text, not only structured fields: a
  number statement's text contains the exact verified value and no
  other numeric token; plain/evaluative/causal text carries no
  unverified number, no causal claim outside a flagged hypothesis,
  and no advice/prediction/personal advice (EN + Urdu patterns). Any
  blocked claim -> deterministic fallback. `cited_evidence` in
  verified mode is the supporting checks' evidence only; in fallback
  mode it is exactly the evidence the fallback text was built from.
- Timeouts: Gemini 7s, Groq 4s inside 12s LLM budget (config). Each
  attempt receives the remaining budget as its deadline. 429/5xx/
  timeout/schema failure -> fail over; circuit breaker per provider
  (locked, single half-open trial); small per-provider concurrency
  cap; daily LLM call quota guard (past it, fallback answers).
  Explain endpoints are per-IP rate limited; they are currently
  unauthenticated (see M7 README auth posture). Both down or no keys
  -> deterministic fallback (existing).
- NFR-9 log per attempt: provider, model, tokens, latency, cost 0 +
  shadow cost. Shadow prices are dated estimates (config version
  string, e.g. `2026-12-12-estimate`): recheck published paid pricing
  and bump the version before relying on a shadow figure. No
  keys/personal data in logs; provider-controlled strings are
  sanitized before logging.
- Gemini free-tier content-use disclosure in docs + config comments.
- Paid adoption: new LlmAdapter + config; verifier unchanged.

## 4. Voice (M8, existing SpeechAdapter port)
- STT: Groq Whisper (model in config), language pinned en/ur from the
  user's selection, never auto-detect. Missing key or malformed
  config -> honest unavailable error; typing fallback unchanged.
  Provider selection/config parsing lives in
  `adapters/speech_factory.py`; the adapter receives its config
  injected and never reads config/settings itself. The built adapter
  is cached so its HTTP client is reused, not leaked per request.
- Model trade-off: `whisper-large-v3-turbo` (config) is the faster
  distilled model; full `whisper-large-v3` is generally more accurate
  for Urdu at higher latency. Pinned language + editable transcript
  mitigate; switching is config-only.
- Audio safety: `audio_base64` length is capped by schema before
  decoding (5 MB clip cap, D75; config may override the byte cap via
  `voice.max_audio_bytes`); unknown audio containers are rejected by
  magic-byte check, never forwarded under a guessed filename.
  Transient provider failures (timeout/network/429/5xx) get one
  bounded retry. Per-user transcription rate limit shared by the
  voice-ask and transcribe endpoints. All M8 endpoints require login.
- Transcribe is usable separately from ask:
  `POST /api/v1/assistant/transcribe` `{audio_base64, language}` ->
  `{transcript, language}` for the transcribe -> edit -> ask flow;
  nothing is asked or saved by that endpoint.
- TTS: browser speechSynthesis with honest voice detection — match
  ur-PK/ur for Urdu, en for English; no matching voice = honest
  message, never Hindi/Arabic voice for Urdu. Backend speak() returns
  verified text unchanged.
- Audio disclosure in docs. Paid adoption: new SpeechAdapter + config.

## 5. UI wiring
- Market macro section renders real indicators (source + date +
  derived label) or per-indicator Not available. Other market
  sections stay Not available (licensed index/sector feed).
- Price metrics light up automatically once bars exist (existing M3);
  company header/range show real latest close + as-of date only when
  a real bar exists in the report data, else Not available.
- Sources page cards updated truthfully (free providers, limits).

## Keys Sohail must create (all free, no card)
TWELVE_DATA_API_KEY and/or MASSIVE_API_KEY; GEMINI_API_KEY;
GROQ_API_KEY (LLM backup + Whisper STT); optional BLS_API_KEY;
BEA_API_KEY (free UserID). Treasury needs none.
