# Financial Assumptions

Each assumption is labelled by class (§6): accounting requirement (AR),
established definition (ED), published empirical finding (PE), industry
convention (IC), project screening parameter (PP), engineering choice (EC),
experimental assumption (XA — none in production methodology).

| # | Assumption | Class | Consequence if wrong |
|---|---|---|---|
| A1 | Reported statement lines are taken as filed; same-line alternate tags are equivalent | EC/AR | Tag mismatch would misstate inputs — mitigated by exact unit/period + tag disclosure |
| A2 | Average balance = (current+prior consecutive)/2 approximates intra-period balance | ED/EC | Seasonal/irregular filers: ROE/ROA/turnover approximate |
| A3 | Effective tax rate (tax/pre-tax) in [0,1] is meaningful for NOPAT; outside ⇒ no ROIC | PP/EC | One-off tax items distort or block ROIC (accepted, fail-closed) |
| A4 | Invested capital = ending equity + interest-bearing debt | ED (adaptation) | ROIC differs from average-capital variants; documented |
| A5 | Interest-bearing debt (ST+LT) is "debt" for D/E, debt/assets, EV | ED | Narrower than total-liabilities benchmarks; thresholds calibrated to this definition |
| A6 | D103 values are screening flags, not health grades or standards | PP | False positives/negatives by sector — documented per rule |
| A7 | Piotroski/Altman/Sloan signals transfer to current listed non-financial firms | PE | Original populations differ; scores are signals, not verdicts |
| A8 | Altman total liabilities = assets−equity (equity may include NCI) | EC (adaptation) | X4 slightly misstated where NCI material; tag disclosed |
| A9 | Share-count rise = issuance unless split factor reported | EC | Unreported split data ⇒ signal 7 can fail spuriously (documented) |
| A10 | Consecutive-period windows (annual 300–430d, quarterly 60–120d) define comparability | PP/EC | Irregular fiscal years may gap out to insufficient_data |
| A11 | 365-day OBS-001 window captures the relevant annual cycle | PP | Older events invisible by design; empty ≠ "no problems" |
| A12 | ≥3 eligible peers make a meaningful median | PP | Small peer sets still noisy; range shown, no ranking |
| A13 | Legacy annual rows / quarterly income lines carry the span their period_type asserts | EC | Undetectable legacy mislabelling until re-ingestion |
| A14 | Free-provider prices (when keyed) are authorized for display within licence | F (external) | Licence breach risk — fail-closed without key/permission; raw close display restricted per provider terms |
| A15 | PSX statements will map to the canonical model via adapter + sector mapping | EC (future) | Unverified until permission + adapter; nothing claimed |
