# M1 — Company search and data acquisition

Objective O2. Search for a company and load its filings from SEC EDGAR and its prices through the price adapter.

Inputs: company name or ticker. Outputs: raw filing and price data for validation.

Exchange identity: the listing MIC is never defaulted (no US → XNAS).
Ingest takes an explicit `exchange_mic`/`exchange_name`, else resolves
it from SEC submissions directory data (`tickers`/`exchanges`), else
from a previously stored instrument. Unresolved: statements still
ingest, no instrument or price bars are stored, and the data-quality
report carries `EXCHANGE_MIC_UNRESOLVED` (English + Urdu).
