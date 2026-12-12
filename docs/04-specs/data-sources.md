---
id: DOC-DATA-SOURCES
title: Data Sources
version: 0.3
status: draft
owner: team
last_updated: 2026-12-12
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
