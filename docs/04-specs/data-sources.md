---
id: DOC-DATA-SOURCES
title: Data Sources
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# Data Sources

## SEC EDGAR (filings and fundamentals)
- Official, free, no key. data.sec.gov: filing history and XBRL financial statements
  (10-K, 10-Q, 8-K). Updated in real time. Bulk ZIP nightly.
- SEC does **not** provide market prices.
- Send a declared User-Agent with contact details. Stay within the published limit of
  10 requests per second (verify the current limit).

## Market prices (licensed provider, TBD)
- Primary provider: **TBD — no vendors yet. Do not pick one.** (ADR-0007, OPEN.)
- Backup only, never primary: Tiingo Starter free (daily prices only).
- Named backup alternative: Twelve Data free.
- Free-tier licence is internal-use only. Do not republish raw prices. Show only
  calculated metrics and reports. Confirm the licence point with the supervisor.
- Yahoo Finance: **rejected as a named provider. Do not use it.** No official API,
  terms bar automated collection, frequent throttling. Not even as a fallback.

## No other price source
No other price source is allowed in the named design.
