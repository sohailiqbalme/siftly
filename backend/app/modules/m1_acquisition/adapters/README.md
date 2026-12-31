# M1 adapters — free providers behind universal ports

Sohail's ruling (2026-12-12): free providers and methods only, built
universal so a paid provider can be adopted later without a redesign —
but not by config alone: it takes a new adapter class, registration in
the composition root, a config block, and a key in `.env` (exact steps
below), never a redesign of engines or contracts. No sample data anywhere: real adapter data with
source + date, or fail-closed "Not available" naming the missing source/key.

## Price adapters (`MarketDataSource` port, `contracts/canonical.py`)

| Adapter | File | Free tier | Pacing (config) |
|---|---|---|---|
| Twelve Data Basic | `twelve_data_price_source.py` | 8 credits/min, 800/day, daily bars | 8s between calls |
| Massive (ex-Polygon) Stocks Basic | `massive_price_source.py` | 5 calls/min, EOD US stocks, 2y history (range clamped) | 13s between calls |
| None / missing key | `unavailable_price_source.py` | — | health False, no bars, `PRICE_PROVIDER_UNAVAILABLE` flag |
| Fake (tests only) | `fake_market_data_source.py` | synthetic bars | never wired in production selection |

Selection precedence (fixed): a non-empty `PRICE_PROVIDER` in `.env`
wins over `price.provider` in `config/providers.yaml`;
`PRICE_PROVIDER=none` explicitly disables prices even when YAML names a
provider; unset/blank env uses YAML; an unknown value, missing key, or
malformed config (bad base URL, out-of-range number, broken YAML) fails
closed to `UnavailablePriceSource` — hard-coded endpoints are never
resurrected. Composition lives in `../composition.py`; domain code never
imports concrete adapters.

Bars are explicitly unadjusted daily OHLCV as `Decimal` (Twelve Data
`adjust=none` — its default is split-adjusted — and Massive
`adjusted=false`); the adjustment basis, provider, and retrieved-at time
are stored on every bar, and provider corrections upsert in place with a
version bump. Adapters verify the returned symbol/currency/exchange
against the requested listing identity and fail closed on mismatch —
bars are never relabelled and there is no USD default (Massive covers
US/USD listings on known US MICs only). Adapters stamp placeholder ids
(`unresolved:<symbol>` / `unresolved`); `ingest_company` rewrites only
instrument/company ids before storage. Only completed sessions are
ingested (market calendar + provider delay in config), repeat ingests
fetch incrementally with a correction-overlap window, and every adapter
call is paced, daily-quota-guarded, and response-size-capped from
config. A provider failure (HTTP error, 429 after one retry-with-pause,
bad payload) raises `ProviderFetchError` with a safe message; ingest
catches it, flags `PRICE_PROVIDER_UNAVAILABLE`, and statements still
ingest. POST /ingest is per-IP rate limited; it is unauthenticated today
because the web UI triggers it without a login — an auth decision is
still needed before public deployment.

Latest price (`GET /companies/{id}/price`) returns as-of labelling only
for the latest M2-validated bar (trade date, provider, currency,
exchange, adjustment, retrieved-at, staleness label, deterministic
provider precedence from config). The raw close is never returned.

Keys: Twelve Data takes the key as its documented `apikey` query
parameter; Massive takes an `Authorization: Bearer` header. Either way the
key never appears in logs, errors, or quality flags (`provider_http.py`
never chains the httpx exception, whose text can contain the URL).

### Licence notes (prices)

- Twelve Data Basic: personal/internal, non-display use. Not licensed for
  commercial use; redistribution needs a separate agreement. Whether a
  supervisor/panel demo counts as internal or external display is
  ambiguous — calculated metrics + price-as-of date are shown, raw price
  series are not republished.
- Massive Stocks Basic: personal, non-professional use. Customer-facing
  display or redistribution needs a Business plan.
- Both: educational/internal use only for this FYP. If the project goes
  public or commercial, a licensed plan is required first.
- Yahoo Finance is rejected. Tiingo is backup-only and not implemented
  (its Starter terms ban persistent storage of raw and derived data).

### Adopting a paid price provider later

1. Add `adapters/<provider>_price_source.py` implementing
   `MarketDataSource` (`provider_name`, `licence_tier_note`,
   `fetch_daily_prices`, `health_check`). Reuse `ProviderHttpClient` for
   pacing/retry and `price_bar_builder` for placeholder-id bars.
2. Add the key field to `Settings` + `.env.example`, and a
   `price.<provider>` block (base URL, pacing) to `config/providers.yaml`.
3. Add one branch in `../composition.py`
   (`build_market_data_source` + `REAL_PRICE_PROVIDERS`), including
   identity verification and config validation for the new provider.
4. Add fixture tests with `httpx.MockTransport` (no network in tests),
   including identity-mismatch, quota, and correction cases.
5. Cache/UI notes: stored bars, ingest, metrics, and evidence need no
   change (they consume bars with provider + trade date + adjustment
   basis), but check the display licence before changing anything the
   UI shows — the raw close stays unreturned/undisplayed (D99) until a
   licence that allows display is actually in place, and the Sources
   screen wording (i18n en+ur) must name the new provider and its terms.
   Also add the provider to `price.provider_precedence` in config if it
   should win same-date conflicts, and re-check the daily-quota/pacing
   guards against the paid plan's real limits.

## Macro adapters (`MacroDataSource` port, `domain/macro_port.py`)

Endpoint: `GET /api/v1/acquisition/macro?market=US` →
`{market_code, retrieved_at, retrieved_on, attributions, indicators:
[{id, source, value (string), unit, period, observed_on, retrieved_at,
retrieved_on, derived, market_code, attribution, disclaimer}],
unavailable: [{id, source, reason_code, market_code, attribution,
disclaimer}]}`. Current sources are US sources labelled `market_code=US`;
any other market returns per-indicator `unsupported_market` (US series
are never relabelled). Unavailable reasons are stable codes for frontend
i18n, never sentences or env-var names: `not_configured`,
`source_unavailable`, `insufficient_data`, `duplicate_series`,
`invalid_observation`, `implausible_value`, `future_observation`,
`stale_observation`, `unsupported_market`.
Fetch-through with an in-process cache (TTL in `config/providers.yaml`,
default 6h; single-flight refresh, short negative-cache TTL for
partial/failed snapshots, stamped after fetch); no database storage.
Per-IP rate limit + per-source daily quota guard. Future, implausible,
stale, wrong-unit, and duplicate/conflicting observations fail closed
per-indicator; one source/series down marks only its own indicators
unavailable. Derived values (spread, YoY) are labelled.

| Source | File | Indicators | Key |
|---|---|---|---|
| US Treasury | `treasury_macro_source.py` | `treasury_2y`, `treasury_10y`, `treasury_10y_2y_spread` (derived) | none |
| BLS | `bls_macro_source.py` | `cpi_yoy`, `core_cpi_yoy` (derived from index levels), `unemployment_rate` | optional free key (v1 no-key 25/day; v2 keyed 500/day) |
| BEA | `bea_macro_source.py` | `real_gdp_growth`, `pce_yoy`, `core_pce_yoy` (YoY derived) | free UserID required |

- Treasury: daily par yield curve. The adapter parses both the XML feed
  (`NEW_DATE`/`BC_2YEAR`/`BC_10YEAR`, the shape configured in
  `config/providers.yaml`) and the HTML table view. Future-dated and
  conflicting-duplicate entries are dropped.
- BLS series (config): CPI `CUUR0000SA0`, core CPI `CUUR0000SA0L1E`
  (unadjusted index levels; YoY derived), unemployment `LNS14000000`
  (seasonally adjusted). Published gap months (`-`) are skipped.
- BEA tables (NIPA): `T10101` real GDP percent change (quarterly, annual
  rate), `T20804` PCE price indexes (monthly; YoY derived). Rows are
  matched by exact normalized `LineDescription` (never substring) with
  SeriesCode consistency, month/year validation, and duplicate-conflict
  detection; a row naming a different `TableName`, a wrong `CL_UNIT`
  kind, or a non-zero `UNIT_MULT` is rejected, and BEA missing-value
  markers (`(NA)`/`(D)`/`(NM)`/…) read as unavailable, never zero.
  Fixture parsing, per-source cache expiry and failure fallback are
  tested offline (`test_macro_adapters.py`). **Unverified against a live key** — table
  ids came from secondary sources in the research brief. Verify once a
  key exists via `GetParameterValues` for `TableName` and one live
  `GetData` call per table before citing BEA figures in the thesis.

### Attribution (macro)

- BLS: material is in the public domain. Cite the U.S. Bureau of Labor
  Statistics as the source with the retrieval date, include the BLS
  disclaimer (BLS.gov cannot vouch for data or analyses after retrieval;
  data must not be modified while citing BLS), and never use the BLS logo.
- BEA: display the BEA API notice ("This product uses the Bureau of
  Economic Analysis (BEA) Data API but is not endorsed or certified by
  BEA") wherever BEA figures are shown. No implied endorsement.
- Treasury: attribute to the U.S. Department of the Treasury, Daily
  Treasury Par Yield Curve Rates, with the observation date. An explicit
  licence for this feed was not found in research — unverified; do not
  assume the FiscalData licence covers it.
- FRED is not used anywhere (its API terms ban database storage and
  LLM-connected use).

### Adopting another macro source later

Same pattern, exact steps: (1) new adapter implementing
`MacroDataSource` (own `source_name` + `indicator_ids` + `market_code`,
return a partial `MacroSnapshot` with reason codes, per-indicator
fail-closed); (2) register it in `build_macro_service` in
`../composition.py`; (3) config block in `config/providers.yaml`
(base URL, pacing, daily quota) + key field in `Settings` (SecretStr)
and `.env.example` if it needs a key; (4) attribution/disclaimer entry
in `domain/macro_port.py`; (5) fixture tests (no network). Cache/UI
notes: the fetch-through cache and endpoint shape do not change, and
the frontend id→label / reason_code→message mappings do not change
unless new indicator ids or reason codes are added to
`contracts/macro.py` — then add the i18n labels (en+ur) and freshness /
plausible-range config entries for each new indicator.

## Keys Sohail must create (all free, no card)

Put values in `.env` only — never in git, chat, or screenshots.

1. **Twelve Data** (`TWELVE_DATA_API_KEY`): sign up at twelvedata.com →
   dashboard → API key. Then set `PRICE_PROVIDER=twelve_data`.
2. **Massive** (`MASSIVE_API_KEY`): sign up at massive.com (formerly
   polygon.io) → dashboard → API keys. Then set `PRICE_PROVIDER=massive`.
   (Only one price provider needs a key; the other can stay unset.)
3. **BEA** (`BEA_API_KEY`): register at apps.bea.gov/API/signup/ with
   name + email; the 36-character UserID arrives by email.
4. **BLS** (`BLS_API_KEY`, optional): register at
   data.bls.gov/registrationEngine for the v2 limits; without it the
   no-key v1 route is used.
5. **Treasury**: no key.

Pakistan signup availability for Twelve Data / Massive / BEA / BLS was not
stated on the official pages checked in research — test signup, do not
assume, and do not use VPN circumvention if a provider blocks the region.
