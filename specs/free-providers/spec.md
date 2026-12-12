# Free providers behind universal adapters — spec

Sohail's ruling (2026-12-12): no budget for paid things; free providers
and methods only; build universal so a paid provider can be adopted
later without struggle (new adapter + config change, never a redesign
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
  and Massive (Polygon) Stocks Basic. Daily bars, unadjusted close.
- Selection by config: `PRICE_PROVIDER=none|twelve_data|massive`
  (default `none` = fail closed, PRICE_PROVIDER_UNAVAILABLE flag, no
  bars, price metrics stay Not available). Missing key = same.
- Pacing/timeout/retry per provider free limits (config/providers.yaml).
- Every bar carries `provider`; licence note states personal/internal
  educational use, no redistribution of raw prices. Storage: bars are
  stored in price_bars as the architecture requires; terms checked in
  research brief (personal/internal use; Tiingo excluded for its
  storage ban). Display shows calculated metrics + price-as-of date.
- Paid adoption: new adapter class implementing MarketDataSource +
  PRICE_PROVIDER value + key env var. Documented in adapters README.

## 2. Macro (M1, new MacroDataSource port)
- Treasury daily par yield curve (no key), BLS (no-key v1 route;
  optional free key), BEA (free UserID via env; missing = unavailable).
- Fetch-through with in-process cache (TTL in config); no DB storage.
- Endpoint: GET /api/v1/acquisition/macro
  Response: { indicators: [{id, source, value (string), unit, period,
  observed_on, retrieved_at, derived}], unavailable: [{id, source,
  reason}] }. Frontend maps id -> i18n label. Values are strings
  (Decimal-safe). Derived values (spread, YoY) labelled derived.
- Series ids: treasury_2y, treasury_10y, treasury_10y_2y_spread,
  cpi_yoy, core_cpi_yoy, unemployment_rate, real_gdp_growth, pce_yoy,
  core_pce_yoy. Unverifiable series fail closed per-indicator.
- Paid adoption: same port, new adapter + config.

## 3. LLM (M7, existing LlmAdapter port)
- Gemini free primary, Groq free backup, failover adapter.
  Models/timeouts/shadow prices in config/providers.yaml.
- Structured JSON statements; schema-invalid = provider failure.
- Timeouts: Gemini 7s, Groq 4s inside 12s LLM budget (config).
  429/5xx/timeout/schema failure -> fail over; circuit breaker per
  provider. Both down or no keys -> deterministic fallback (existing).
- NFR-9 log per attempt: provider, model, tokens, latency, cost 0 +
  shadow cost. No keys/personal data in logs.
- Gemini free-tier content-use disclosure in docs + config comments.
- Paid adoption: new LlmAdapter + config; verifier unchanged.

## 4. Voice (M8, existing SpeechAdapter port)
- STT: Groq Whisper (model in config), language pinned en/ur from the
  user's selection, never auto-detect. Missing key -> honest
  unavailable error; typing fallback unchanged. Transcript editable
  before send (existing UI).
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
