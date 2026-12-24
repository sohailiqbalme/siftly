# Independent Financial Calculations

From `../remediation/closure-golden-owner-review.md` (scratch Decimal
calculator, no production imports; shipped calculator `--check` 10/10).
Values rounded for reading; stored precision matches recalculation.

## AMZN (10-K 0001018724-24-000008; 0001018724-25-000004)

- 2022 ROIC old: tax rate −3,217/−5,936 = 0.5419474394; NOPAT =
  12,248×(1−0.5419474394) = 5,610.2278; invested capital =
  146,043+(67,150+10,999) = 224,192; 5,610.2278/224,192 = 0.0250242103
  (old expected). New: pre-tax ≤ 0 ⇒ insufficient_data.
- 2022 P/E old: EPS = −2,722/10,242 = −0.2657684046; 84.00/−0.2657684046 =
  −316.0646583 (old). New: EPS ≤ 0 ⇒ insufficient_data.
- 2023 NI growth old: (30,425−(−2,722))/−2,722 = −12.1774431 (old).
  New: prior NI ≤ 0 ⇒ insufficient_data.
- Unchanged values re-verified: 2023 ROIC 0.1110949405
  (tax 7,120/37,557 = 0.1895785073; NOPAT 29,865.6528; capital 268,830);
  2023 P/E 51.8518658998 (EPS 30,425/10,383 = 2.9302706347; 151.94/EPS);
  2024 NI growth 0.9473459326 (28,823/30,425). Trends removed only.

## MSFT (10-K 0000950170-23-035122; 0000950170-24-087843) — Piotroski 5→6

Leverage 2024 = 42,688/((512,163+411,976)/2) = 42,688/462,069.5 =
0.0923843707; leverage 2023 = 41,990/((411,976+364,840)/2) =
41,990/388,408 = 0.1081079689; falling ⇒ signal 5 passes (old absolute test
42,688 < 41,990 failed). All signals: 1 ROA 88,136/462,069.5 = 0.1907418689
pass; 2 OCF 118,548 pass; 3 ROA rising vs 72,361/388,408 = 0.1863015180
pass; 4 OCF > NI pass; 5 pass (corrected); 6 current ratio 1.2749549032 vs
1.7691672508 fail; 7 shares 7,434 > 7,432 fail; 8 gross margin
0.6976444383 vs 0.6892008588 pass; 9 asset turnover 0.5304872968 vs
0.5455989578 fail. Total 6.

## NVDA (10-K 0001045810-23-000017; 0001045810-24-000029)

- 2023 ROIC old: tax rate −187/4,181 = −0.0447261421; NOPAT =
  4,224×(1.0447261421) = 4,412.9232; capital = 22,101+(9,703+1,250) =
  33,054; ratio = 0.1335064810 (old). New: rate outside [0,1], unclamped
  ⇒ insufficient_data.
- Unchanged: 2024 ROIC 0.5507149012 (tax 4,058/33,818 = 0.1199952688;
  NOPAT 29,015.5160; capital 52,687). Trend removed only.

Verdict: all nine changed entries justified; no expected value altered
merely to pass a test.
