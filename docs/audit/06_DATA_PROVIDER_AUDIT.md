# 06 — External Data & Provider Audit

## Provider Inventory & Live Status
| Provider | File | Implemented? | Markets | Auth / Env Var | Rate Limit / Quota | Timeout / Retry / Cap | Cache / Fallback | Live Verified? |
|---|---|---|---|---|---|---|---|---|
| **SEC EDGAR** | `m1/adapters/sec_edgar_client.py` | **Yes** | US | `SEC_USER_AGENT` (no key) | 10 req/s ceiling (thread-safe pacing) | 10s, 2 retries, **no byte cap**, uses float `response.json()` | 24h dir cache; degraded search returns 200+notice or 503 | Not during this audit (offline-tested) |
| **Twelve Data** | `m1/adapters/twelve_data_price_source.py` | **Yes** (off by default) | Multi (configured US) | `TWELVE_DATA_API_KEY` (query param) | 8s min interval, 800/day in-memory | 10s, 1 retry, 5 MiB cap, Decimal JSON | No cache; ingest continues w/ `PRICE_PROVIDER_UNAVAILABLE` | No (fixture-only; free Basic non-display) |
| **Massive (Polygon)** | `m1/adapters/massive_price_source.py` | **Yes** (off by default) | US/USD only | `MASSIVE_API_KEY` (Bearer) | 13s min interval, 500/day in-memory, 729d clamp | 10s, 1 retry, 5 MiB cap, no `next_url` paging | Same fail-closed fallback | No (fixture-only; free Basic non-display) |
| **US Treasury** | `m1/adapters/treasury_macro_source.py` | **Yes** (default on) | US | None | 200/day in-memory | 10s, 1 retry, 5 MiB cap, XXE-guarded XML + HTML | 6h pos / 5m neg (`MacroService`) | Not during this audit |
| **BLS** | `m1/adapters/bls_macro_source.py` | **Yes** (default on) | US | Optional `BLS_API_KEY` (POST body) | **25/day in-memory (v1)** | 10s, 1 retry, 5 MiB cap | **Bug `AUD-013`:** 5m neg cache drains 25/day on stale/implausible | Not during this audit |
| **BEA** | `m1/adapters/bea_macro_source.py` | **Yes** (key-gated) | US | `BEA_API_KEY` (query param) | 200/day in-memory | 10s, 1 retry, 5 MiB cap | `not_configured` cached 6h | **No — tables `T10101`/`T20804` explicitly unverified live** (`AUD-040`) |
| **Gemini LLM** | `m7/adapters/gemini_llm_adapter.py` | **Yes** (primary) | Any | `GEMINI_API_KEY` (`x-goog-api-key`) | Shared daily quota (**bypassed by M8 `AUD-002`**) | Failover + circuit breaker | Failover to Groq → deterministic | **Hit live (503)** during accidental `run_deterministic.py` run |
| **Groq LLM** | `m7/adapters/groq_llm_adapter.py` | **Yes** (backup) | Any | `GROQ_API_KEY` (Bearer) | Same (**bypassed by M8 `AUD-002`**) | Failover + circuit breaker | Fallback to deterministic | **Hit live (200)** during accidental `run_deterministic.py` run |
| **Local LLM** | `m7/adapters/local_llm_adapter.py` | **Yes** (off by default) | Any | Optional `LOCAL_SERVER_API_KEY` | Loopback-only unless `allow_non_local: true` + HTTPS | Same failover | Fallback to deterministic | No (fake-server tested only) |
| **Groq Whisper STT** | `m8/adapters/groq_speech_adapter.py` | **Yes** (key-gated) | EN/UR | `GROQ_API_KEY` | 10/min/user | Magic-byte container check | `provider_unavailable` (503); `speak()` returns `None` | No |
| **Unavailable Price** | `m1/adapters/unavailable_price_source.py` | **Default active** | Any | None | N/A | N/A | `health_check()==False`, returns `[]` | Verified default |
| **Fake Price Source** | `m1/adapters/fake_market_data_source.py` | Test-only | Any | None | None | None | Excluded from production `composition.py` | Verified |
| **Yahoo Finance** | None | Rejected | — | — | — | — | Banned per `AGENTS.md` Rule 6 | — |
| **Tiingo** | None | Not built | — | — | — | — | Backup-only policy | — |
| **PSX / Pakistan, PDF, FX, News** | None | **Not built** | — | — | — | — | Only `XPAK` MIC alias exists (`exchange_identity.py:26-27`) | — |

## Historical AAPL Search HTTP 503 Status
**Resolved in code (`e9d661e`, `4a096db`):** Search now catches SEC EDGAR failures and returns HTTP `200` with `degraded: true`, stale-cache/local companies, and a bilingual EN/UR notice rendered on both web and mobile. HTTP `503 provider_unavailable` is returned only when zero cached/local companies match.

## Critical Provider Defects
- `AUD-013` (P1): `MacroService` (`macro_service.py:134`) treats `stale_observation` and `implausible_value` as 300s transient failures, exhausting BLS's 25/day quota in ~2h.
- `AUD-026` (P2): `SecEdgarClient` (`sec_edgar_client.py:129,194`) uses binary-float `response.json()`, lacks a byte cap, lacks per-chunk error handling, and caps archive fetches at 5 chunks (risking truncation for heavy filers like JPM/BAC).
- `AUD-027` (P2): `edgar_parser.py` ignores `10-K/A` and `10-Q/A`; falls back `filed_at` to `1970-01-01` and `period_end` to `filingDate`; `filing_events.py:155` rejects list-typed `items` entries (unverified against live SEC payload).
- `AUD-035` (P2): All provider daily quotas reset on process restart and aren't shared across workers.
- **Usage Terms Blocker (`B2`):** Per `docs/04-specs/data-sources.md:40-66`, neither Twelve Data Basic nor Massive Stocks Basic clearly authorizes multi-user public demo display of derived figures that reverse-engineer closing prices.
