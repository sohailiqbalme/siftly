# Golden Change Justification

Detail and arithmetic: `INDEPENDENT_FINANCIAL_CALCULATIONS.md` and
`../remediation/closure-golden-owner-review.md`. Money inputs $ millions as
reported, shares in millions, per fixture notes.

| Fixture | Period | Entry | Old expected | New expected | Classification / root cause |
|---|---|---|---|---|---|
| AMZN | 2022-12-31 | MET-008 ROIC | 0.0250242103 | insufficient_data | Methodology: pre-tax income −5,936 ≤ 0; 54.19% "rate" was benefit/loss artefact |
| AMZN | 2022-12-31 | MET-020 P/E | −316.0646583 | insufficient_data | Methodology: EPS −0.2657684 ≤ 0; negative P/E not meaningful |
| AMZN | 2023-12-31 | MET-002 NI growth | −12.1774431 | insufficient_data | Methodology: prior NI −2,722 ≤ 0; sign flip read improvement as −1,217.7% |
| AMZN | 2023-12-31 | MET-008, MET-020 trend | computed, trend up | same values, trend null | Consequence: prior period no longer computed |
| AMZN | 2024-12-31 | MET-002 trend | 0.9473459, trend up | same value, trend null | Consequence |
| MSFT | 2024-06-30 | MET-024 Piotroski | 5 | 6 | Methodology: signal 5 corrected to original LTD/average-assets falling (0.0923843707 < 0.1081079689); old absolute-debt test is not Piotroski's signal |
| NVDA | 2023-01-29 | MET-008 ROIC | 0.1335065 | insufficient_data | Methodology: tax rate −0.0447261 outside [0,1], never clamped; NOPAT exceeded EBIT |
| NVDA | 2024-01-28 | MET-008 trend | 0.5507149, trend | same value, trend null | Consequence |

Source filings (per fixtures): AMZN 10-K `0001018724-24-000008`,
`0001018724-25-000004`; MSFT `0000950170-23-035122`, `0000950170-24-087843`;
NVDA `0001045810-23-000017`, `0001045810-24-000029`.
Reference: Piotroski (2000) for signal 5; RM-06 conventions in
`docs/04-specs/formulas.md` for denominator/tax/growth rules.
Regression implication: benchmark formula version 1.1.0 already reflects
MSFT 5→6; accepting these fixtures keeps engine, calculator, catalogue
example (7→8) and benchmark consistent. **Recommendation: accept.**
Owner decision still required before commit.
