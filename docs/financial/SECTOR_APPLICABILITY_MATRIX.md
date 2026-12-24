# Sector Applicability Matrix

Canonical sectors today (`config/sic_sectors.yaml` v1.1.0): Technology,
Health Care, Financials, Consumer Discretionary, Industrials, Unknown.
Unmapped/ambiguous classifications are explicit `Unknown`, never a raw
description. The PSX sector block is intentionally empty until the adapter
and its source list exist — Pakistani sector labels (banking, cement,
energy, fertilizer, textile, etc.) must be mapped from the authorized PSX
list at that time, not invented here.

## Rules

| Area | Financials (banks/insurance/financial services) | Other canonical sectors | Unknown |
|---|---|---|---|
| MET-025 Altman | `not_applicable` (config-enforced) | Computed (annual, price needed) | `insufficient_data` (applicability unproven) |
| MET-024 Piotroski | Computed if inputs exist; interpret with caution (leverage/liquidity signals are industrial in origin) — documented limitation, no silent exclusion | Computed | Computed if inputs exist |
| Liquidity ratios MET-009/010 | Computed but not meaningful as industrial liquidity; RULE-001 threshold legs excluded (D103 decision, activation pending) | Computed; retail/grocery naturally low — finding wording must carry sector caveat | Computed; threshold legs evaluate, caveat shown |
| Leverage MET-011/012/013 | Leverage is the business model; RULE-003 threshold legs excluded; capital-adequacy measures are future work, not invented here | Computed; utilities/REIT/telecom-type leverage caveat (within Industrials/Consumer today) | As other sectors |
| FCF MET-015/016 | FCF margin not a meaningful construct; RULE-004 threshold leg excluded | Computed; utilities/growth-capex caveat | As other sectors |
| Margins/growth/turnover/valuation/Sloan | Computed where reported lines exist (e.g. no gross profit ⇒ MET-003/024 insufficient) | Computed | Computed |
| RULE-002/005/006/007/008 | Evaluate (profitability, margin trend, divergence, data quality remain meaningful) | Evaluate | Evaluate |
| Peers | Same-sector eligible peers only; Unknown-sector peer ineligible (`require_known_sector`) | Same-sector; ≥3 eligible | Subject company: peer suggestion unavailable until classified |

## Sector caveats carried into findings/thesis

Retail/grocery liquidity near 1.0 current / far below 0.8 quick can be
sound; software deferred revenue depresses liquidity ratios; thin-margin
sectors (grocery, autos, airlines) live near the 0.02 net-margin flag;
utilities/real-estate/telecom leverage 1.5–3+ can be structural;
asset-light technology rarely flags on D/E (accepted false negative);
seasonal/cyclical businesses make quarterly RULE-004/005 flags noisy —
annual periods are the meaningful read. No sector-specific threshold table
exists yet; creating one is a future config+evidence change, not a value
tweak. Ordinary industrial ratios must not be presented as bank-health
measures; where excluded, the UI shows `not_applicable` with the reason.
