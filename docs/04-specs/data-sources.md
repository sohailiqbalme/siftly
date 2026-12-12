---
id: DOC-DATA-SOURCES
title: Data Sources
version: 0.4
status: draft
owner: team
last_updated: 2026-12-13
---

# Data Sources

## SEC EDGAR (filings and fundamentals — M1 `SecEdgarClient`)
- Official, free, no API key (`https://data.sec.gov`, directory at `https://www.sec.gov/files/company_tickers.json`).
- Provides filing history and XBRL financial statements (`10-K`, `10-Q`, `8-K`).
- SEC does **not** provide market prices.
- **Verified rate limit & User-Agent (2026-12-06, `sec.gov`):** Automated access is limited to **10 requests per second** per IP, and every request must carry a declared `User-Agent` header (`AppName ContactEmail@domain.com`, configured via `SEC_USER_AGENT` and `config/rate_limits.yaml`). Exceeding the limit results in temporary IP throttling/blocking.
- M1 adapter (`backend/app/modules/m1_acquisition/adapters/sec_edgar_client.py`) paces requests ≤10 req/s, uses explicit timeouts + bounded retries, and fails closed on errors.
- **Filing-event evidence (OBS-001, night run T5, supervisor approval pending D102):** the same submissions feed already fetched for ingestion is checked for NT 10-K/NT 10-Q notices and 8-K Item 4.01/4.02 tokens — feed fields only (`form`, `filingDate`, `reportDate`, `accessionNumber`, `items`, `primaryDocument`), no filing body read, no extra SEC request. Dated events + SEC Archives links are stored append-only (`filing_event_checks`/`filing_events`, migration `0008_filing_event_evidence`) with the checked date range; "none found" always names that range and a malformed feed fails closed as not available. Observation only: no score, no advice. See `docs/04-specs/risk-rules.md` OBS-001.

## Market prices (free providers — `MarketDataSource` port)
- Sohail's ruling (2026-12-12): free providers only, built universal so a paid/licensed provider can be adopted later behind the same port. Two adapters: **Twelve Data Basic** and **Massive (ex-Polygon) Stocks Basic**, daily end-of-day bars, explicitly unadjusted (`adjust=none` / `adjusted=false`; basis stored per bar).
- Selection precedence: non-empty env `PRICE_PROVIDER` wins over `price.provider` in `config/providers.yaml`; `PRICE_PROVIDER=none` disables prices; unset env uses YAML; unknown value, missing key, or malformed config fails closed (no bars, price metrics Not available, never sample data).
- Identity is verified, never assumed: the adapter checks the provider-returned symbol/currency/exchange against the requested listing and fails closed on mismatch. No USD default and no exchange default (US ingest never assumes XNAS/NASDAQ): the MIC is stated explicitly, resolved from SEC submissions directory data, or resolved from a stored instrument; unresolved fails closed for prices (statements still ingest, `EXCHANGE_MIC_UNRESOLVED` flag). Massive covers US/USD listings only and, since its aggregates carry no exchange field, requires that explicit/resolved MIC before any call — it never stamps an unstated venue. Completed sessions only (market calendar + provider delay in config); repeat ingests fetch incrementally and provider corrections upsert with version + retrieved-at provenance.
- Free-tier licences are personal/internal, non-display. **Raw prices are never publicly displayed or redistributed**: the latest-price endpoint returns as-of labelling only (date/provider/currency/staleness, validated bars only), and the UI shows calculated metrics with source + price-as-of date (D99, Sohail-approved 2026-12-12; supervisor confirmation at the end-of-project session). A public/commercial deployment needs a licensed plan first.
- `FakeMarketDataSource` is test-only and never wired into production selection; fake bars are excluded from latest-price and price metrics.
- Yahoo Finance: **rejected. Do not use it.** Tiingo: backup-only, not implemented (its terms ban persistent storage).

## Macro indicators (free official US sources — `MacroDataSource` port)
- **US Treasury** daily par yield curve (no key), **BLS** CPI/core CPI/unemployment (optional free key), **BEA** real GDP growth + PCE/core PCE (free UserID). All series are United States series and are labelled `market_code=US`; another market fails closed `unsupported_market` until adapters for it exist.
- Fetch-through with in-process cache (single-flight, short negative-cache TTL), per-IP rate limit, daily call-quota guards, and per-indicator validation (future/implausible/stale/duplicate fail closed with stable reason codes the frontend translates).
- Attribution/disclaimer text required by each agency travels in the response contract with the retrieval date. See `backend/app/modules/m1_acquisition/adapters/README.md` for the exact notices.
- Verification state (D98): every price/macro adapter is fixture-tested only — no captured live payload is kept in the repo. Treasury/BLS need no key and are re-verified live on Sohail's machine; keyed providers (Twelve Data, Massive, BEA; BLS key optional) are verified on first key use, before any thesis claim.
- Ingest auth (D100): `POST /api/v1/acquisition/ingest` is unauthenticated and per-IP rate limited only, because the web UI triggers it without a login; the auth decision is still needed before public deployment.
- Paid adoption later is not config-only: new adapter class + registration in `composition.py` + config block + key + cache/UI notes where the shape differs (exact steps in the M1 adapters README).

## No other price/macro source
No other price or macro source is allowed in the named design without a recorded decision. In particular, no source whose terms ban database storage or LLM-connected use may be added.

## Free price-provider terms re-check (night run T4, checked 2026-12-13 PKT)

Official provider pages were fetched in this session on 2026-12-13 PKT
(2026-12-12 UTC). "Our use" below means: store daily bars in the database,
compute derived price metrics, show those calculated figures (never the raw
close, D99) to users other than the key holder in an educational demo, and
let the assistant explain the verified calculated figures. A provider whose
terms forbid or do not clearly allow that use is **not built** (the
FRED/Tiingo standard). B2 (licensed provider) stays open; nothing below is
default-enabled (`price.provider: none` in `config/providers.yaml`).

| Provider | Free limits (official page) | Storage allowed? | Derived-metric / LLM use allowed? | Signup | Terms URL fetched | Verdict |
|---|---|---|---|---|---|---|
| Alpha Vantage | 25 API requests/day; unlimited only for verified open-source/educational projects | Not stated — unclear | Not stated; licence is personal, non-commercial, and letting other people access the information directly or indirectly is "commercial use" needing written agreement | Free key by email claim form; legitimate email recommended | https://www.alphavantage.co/terms_of_service/ and https://www.alphavantage.co/support/#support | **Do not build.** 25/day cannot refresh 30 companies in a day, and storage/derived/LLM rights for a multi-user demo are not clearly granted. The verified-educational route would need Alpha Vantage's written confirmation first. |
| Finnhub | Stock candles (OHLCV) are Premium; 30 calls/second cap on top of plan limits | No — all data must be deleted when the subscription to that data ends | No — redistributing or sharing access to data **or derived results** with anyone needs written approval; plans are strictly personal use | Account + API key (dashboard) | https://finnhub.io/terms-of-service and https://www.finnhub.io/docs/api | **Do not build.** No free historical candle series, derived sharing banned, deletion-on-end conflicts with immutable snapshots. |
| Stooq | No published quota or documented API in the terms fetched | Not stated — unclear | Not stated; redistribution of website data is not allowed without Stooq's consent | Account optional for personalised/paid services; download access requirements unclear from terms | https://stooq.com/terms.html | **Do not build.** Redistribution banned without consent, storage/derived rights unclear, and programmatic CSV access is not a documented API (no scraping). |
| Alpaca Basic | Free; 200 historical API calls/min; history since 2016; real-time equities IEX-only, full-market historical data limited for the latest 15 minutes | Not clearly stated on the pages fetched — unclear | Not clearly granted; official support answer: "you cannot redistribute Alpaca API data" | Paper or live trading account + key/secret pair in dashboard | https://docs.alpaca.markets/us/v1.1/docs/about-market-data-api and https://alpaca.markets/support/redistribute-alpaca-api | **Do not build.** Generous limits, but storage + derived display to other users + LLM explanation are not clearly allowed on the fetched pages, and signup is a brokerage account. Revisit only with written clarification. |
| Twelve Data Basic (**already implemented**, comparison) | 8 API credits/min, 800/day | Yes, solely for Internal Use; store/cache beyond documented timeframes banned | Derived data allowed only if it cannot be reverse-engineered to the original data, with attribution when displayed publicly; support page: individual plans cover educational projects, Basic is not licensed for commercial use (businesses: evaluation only), and public/customer-facing AI products are a separate licence class | Account + API key | https://twelvedata.com/terms (last updated 2026-11-28), https://support.twelvedata.com/en/articles/5332349-commercial-and-personal-usage , https://support.twelvedata.com/en/articles/5194820-api-credits-limits | **Keep existing adapter, keep it off by default.** Warning: some price metrics can reverse-engineer the close (for example P/E x EPS, market cap / shares), so showing them to other users, or explaining them via a public assistant, is not clearly inside the free licence. Supervisor/B2 must confirm the demo scope, or written permission must be obtained, before enabling beyond Sohail's own internal use. |
| Massive Stocks Basic (**already implemented**, comparison) | $0, end-of-day, 2 years history, 5 API calls/min; free tier, no credit card | Yes — licence expressly includes download and store, solely for own personal, non-business, non-commercial use; delete within 30 days when the licence ends | Own analyses may be kept only if they do not contain the data and cannot reasonably recreate it; sharing data, or an app other people use (including testers/demo, derived figures included), needs a Business plan; AI/ML training banned unless expressly permitted | Account + API key in dashboard; non-professional registration questions | https://massive.com/legal/market-data-terms-of-service (last updated 2026-11-03), https://massive.com/knowledge-base/article/which-plan-do-i-need-to-show-massive-data-in-my-app , https://massive.com/landing/free-historical-stock-data-api | **Keep existing adapter, keep it off by default.** Same warning: a panel/demo where other people see derived price figures is, on Massive's own guidance, Business-plan territory, not free Basic. Confirm scope with supervisor/B2 or get written permission before enabling for anyone but Sohail himself. |

Conclusion (T4): **no new price adapter was built**, because no additional
free provider clearly allows storage plus our derived/LLM use. The two
implemented adapters remain extra fallbacks behind the port, never
default-enabled. Live smoke is **not done** for any keyed provider until
Sohail adds his own key (see `docs/07-delivery/provider-setup.md`); all
price adapters remain fixture-tested only (D98). Pakistan signup
availability was not stated on the pages fetched and remains unverified —
test signup, never use VPN circumvention if a provider blocks the region.
