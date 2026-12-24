# Financial Limitations

Stated plainly for thesis, UI wording and evaluation. None of these is
hidden behind a score.

- **Coverage:** implemented dataset is US/SEC EDGAR; PSX adapter and data
  permission pending — no Pakistan coverage claimed. 30-company/5-sector
  cohort (O2) proposed, not demonstrated at scale; price-dependent metrics
  (MET-020–023, 025) need an authorized price and are `insufficient_data`
  without one (default price provider: none).
- **Thresholds:** single universal D103 values (activation pending) cannot
  fit all sectors; documented false-positive sectors (thin-margin retail/
  grocery/autos/airlines, utilities/REIT/telecom leverage, growth capex,
  seasonal quarters) and false negatives (asset-light leverage). Flags are
  early warnings for explanation, not distress predictions.
- **Models:** Piotroski needs reported gross profit + prior period (many
  filers stay `insufficient_data`); signal 7 cannot distinguish splits from
  issuance without split data. Altman is manufacturing-origin, excluded for
  Financials, Unknown sector unjudged; no emerging-market variant. Sloan is
  a signal, not evidence of manipulation.
- **Periods:** legacy duration-unknown quarterly cash flows are withheld;
  legacy annual/income spans are trusted as asserted until re-ingestion.
  Irregular fiscal years, missing periods and restatements reduce
  comparability by design (gaps never bridged).
- **Inputs:** reported-lines-only means legitimately derivable lines stay
  unavailable; one-off items (impairments, tax events) flow into margins/
  ROIC unadjusted; no non-recurring-item normalization is claimed.
- **Peers:** median/range over ≥3 eligible peers only; fiscal year-end and
  quote-date differences flagged, not adjusted; no FX conversion invented.
- **Events:** OBS-001 sees feed fields only (no filing-body reading),
  SEC forms only, 365-day window; absence of events is not assurance.
- **Validation status:** golden/edge verification is local (SQLite, fake/
  fixture providers); PostgreSQL 18, live provider shapes, native mobile
  and real-phone parity are unverified. Benchmark manual rows unsigned;
  user study and baseline not run — accuracy targets are targets, not
  results.
- **Not advice:** the system must never present flags, scores or peer
  position as buy/sell/hold guidance or price prediction (FR-13).
