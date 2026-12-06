---
id: DOC-DATA-SOURCES
title: Data Sources
version: 0.2
status: draft
owner: team
last_updated: 2026-12-06
---

# Data Sources

## SEC EDGAR (filings and fundamentals — M1 `SecEdgarClient`)
- Official, free, no API key (`https://data.sec.gov`, directory at `https://www.sec.gov/files/company_tickers.json`).
- Provides filing history and XBRL financial statements (`10-K`, `10-Q`, `8-K`).
- SEC does **not** provide market prices.
- **Verified rate limit & User-Agent (2026-12-06, `sec.gov`):** Automated access is limited to **10 requests per second** per IP, and every request must carry a declared `User-Agent` header (`AppName ContactEmail@domain.com`, configured via `SEC_USER_AGENT` and `config/rate_limits.yaml`). Exceeding the limit results in temporary IP throttling/blocking.
- M1 adapter (`backend/app/modules/m1_acquisition/adapters/sec_edgar_client.py`) paces requests ≤10 req/s, uses explicit timeouts + bounded retries, and fails closed on errors.

## Market prices (licensed provider, TBD — `MarketDataSource` port)
- Primary provider: **TBD — no vendors yet. Do not pick one.** (`ADR-0007`, OPEN.)
- Current M1 implementation: **`FakeMarketDataSource`** (`backend/app/modules/m1_acquisition/adapters/fake_market_data_source.py`) behind the finalized `MarketDataSource` Protocol so tests and local workflows run with zero unapproved external calls.
- Backup only, never primary: Tiingo Starter free (daily prices only).
- Named backup alternative: Twelve Data free.
- Free-tier licence is internal-use only. Do not republish raw prices. Show only calculated metrics and reports. Confirm the licence point with the supervisor.
- Yahoo Finance: **rejected as a named provider. Do not use it.** No official API terms, bar automated collection, frequent throttling. Not even as a fallback or test source.

## No other price source
No other price source is allowed in the named design.
