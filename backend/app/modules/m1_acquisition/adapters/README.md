# M1 adapters — free providers behind universal ports

Sohail's ruling (2026-12-12): free providers and methods only, built
universal so a paid provider can be adopted later without struggle — a new
adapter class + a config value + a key in `.env`, never a redesign of
engines, contracts, or UI. No sample data anywhere: real adapter data with
source + date, or fail-closed "Not available" naming the missing source/key.

## Price adapters (`MarketDataSource` port, `contracts/canonical.py`)

| Adapter | File | Free tier | Pacing (config) |
|---|---|---|---|
| Twelve Data Basic | `twelve_data_price_source.py` | 8 credits/min, 800/day, daily bars | 8s between calls |
| Massive (ex-Polygon) Stocks Basic | `massive_price_source.py` | 5 calls/min, EOD US stocks, 2y history (range clamped) | 13s between calls |
| None / missing key | `unavailable_price_source.py` | — | health False, no bars, `PRICE_PROVIDER_UNAVAILABLE` flag |
| Fake (tests only) | `fake_market_data_source.py` | synthetic bars | never wired in production selection |

Selection: `PRICE_PROVIDER=none|twelve_data|massive` in `.env` wins when it
names a real provider, otherwise `price.provider` in
`config/providers.yaml`. Unknown value or missing key fails closed.
Note: `settings.price_provider` defaults to `none`, so an explicit
`PRICE_PROVIDER=none` cannot override a provider set in YAML — set the YAML
value to `none` too if you want prices off.

Bars are unadjusted daily OHLCV as `Decimal`. Adapters stamp placeholder
ids (`unresolved:<symbol>` / `unresolved`); `ingest_company` rewrites
instrument/company/currency from the persisted instrument before storage.
A provider failure (HTTP error, 429 after one retry-with-pause, bad
payload) raises `ProviderFetchError` with a safe message; ingest catches
it, flags `PRICE_PROVIDER_UNAVAILABLE`, and statements still ingest.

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
3. Add one branch in `domain/provider_selection.py`
   (`build_market_data_source` + `REAL_PRICE_PROVIDERS`).
4. Add fixture tests with `httpx.MockTransport` (no network in tests).
   Nothing else changes: ingest, metrics, evidence, and UI already consume
   stored bars with provider + trade date.

## Macro adapters (`MacroDataSource` port, `domain/macro_port.py`)

Endpoint: `GET /api/v1/acquisition/macro` →
`{indicators: [{id, source, value (string), unit, period, observed_on,
retrieved_at, derived}], unavailable: [{id, source, reason}]}`.
Fetch-through with an in-process cache (TTL in `config/providers.yaml`,
default 6h); no database storage. One source down marks only its own
indicators unavailable. Derived values (spread, YoY) are labelled.

| Source | File | Indicators | Key |
|---|---|---|---|
| US Treasury | `treasury_macro_source.py` | `treasury_2y`, `treasury_10y`, `treasury_10y_2y_spread` (derived) | none |
| BLS | `bls_macro_source.py` | `cpi_yoy`, `core_cpi_yoy` (derived from index levels), `unemployment_rate` | optional free key (v1 no-key 25/day; v2 keyed 500/day) |
| BEA | `bea_macro_source.py` | `real_gdp_growth`, `pce_yoy`, `core_pce_yoy` (YoY derived) | free UserID required |

- Treasury: daily par yield curve. The adapter parses both the XML feed
  (`NEW_DATE`/`BC_2YEAR`/`BC_10YEAR`) and the HTML table view currently
  configured in `config/providers.yaml`. Recommended config change:
  point `macro.treasury.yield_curve_url` at the XML feed
  (`https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value_month={month}`).
- BLS series (config): CPI `CUUR0000SA0`, core CPI `CUUR0000SA0L1E`
  (unadjusted index levels; YoY derived), unemployment `LNS14000000`
  (seasonally adjusted). Published gap months (`-`) are skipped.
- BEA tables (NIPA): `T10101` real GDP percent change (quarterly, annual
  rate), `T20804` PCE price indexes (monthly; YoY derived). Rows are
  matched by `LineDescription` text, not line numbers, and fail closed if
  a description is not found. **Unverified against a live key** — table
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

Same pattern: new adapter implementing `MacroDataSource` (own
`source_name` + `indicator_ids`, return a partial `MacroSnapshot`), add it
to `build_macro_service` in `domain/provider_selection.py`, config block +
key env var if needed, fixture tests. The endpoint shape and frontend
id→label mapping do not change unless new indicator ids are added to
`contracts/macro.py` (`MACRO_INDICATOR_IDS`).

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
