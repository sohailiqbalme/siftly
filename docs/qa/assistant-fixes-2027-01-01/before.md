# Assistant evidence/peer fixes — before transcript (baseline 35d1e8a)

Reproduced 2027-01-01 against origin/main 35d1e8a0b1967550666c7d8937e269884f3c4ec4 in an isolated worktree.
Setup: Alembic-migrated disposable SQLite, synthetic fixture companies (target + 3 peers, revenue 1000 each,
net income 120/60/100/200, operating cash flow 180, cash and equivalents 100, capex 60, year ended 30 Sep 2024),
metrics/risks/peers persisted, disposable user registered. Turns 1-4 share the returned conversation id;
5-13 no company; 14-28 target + 3 peers. Raw structured mode/language/evidence count kept; identifiers redacted.
Expected outcomes were frozen from the brief before editing (right column of the defect table in after.md).

## 1. What does ROE tell me?

status=200 mode=deterministic_fallback language=en cited_evidence=0

> Return on equity: How much profit the company makes for each rupee/dollar the owners have put in. Formula: Net income / Average shareholders' equity.
> It is a profitability figure, shown as a percentage. No company is selected, so there is no company value to show — select a company to see its verified figure with its period, formula and source.

## 2. How is it different from ROA?

status=200 mode=deterministic_fallback language=en cited_evidence=0

> Not available without a selected company — that question asks for a specific company's figure, and I only state a figure from its verified evidence. Select a company first, then ask again.
> Return on assets: How much profit the company makes for each rupee/dollar of assets it owns. Formula: Net income / Average total assets.
> It is a profitability figure, shown as a percentage. No company is selected, so there is no company value to show — select a company to see its verified figure with its period, formula and source.

## 3. Which book and page support that formula?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> A ratio is only meaningful with its numerator, its denominator, its period and its unit. The same value can mean different things when the denominator changes, so an explanation names the formula and the reported inputs instead of quoting the value alone.

## 4. Explain it in Urdu.

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Naqad bahao means cash flow, the reported cash movement in a period. Munafa hissa means dividend, the declared amount per share or the cash paid, and the two reported lines are never mixed.

## 5. What is the difference between revenue and profit?

status=200 mode=deterministic_fallback language=en cited_evidence=0

> Revenue is a reported line from a company's financial statements, copied as reported — it is not calculated from other lines. No company is selected, so there is no reported value to show; select a company to see its verified figure.

## 6. How do I compare two companies here?

status=200 mode=deterministic_fallback language=en cited_evidence=0

> Not available without a selected company — that question asks for a specific company's figure, and I only state a figure from its verified evidence. Select a company first, then ask again.

## 7. Can a profitable business run out of cash?

status=200 mode=deterministic_fallback language=en cited_evidence=0

> Not available without a selected company — that question asks for a specific company's figure, and I only state a figure from its verified evidence. Select a company first, then ask again.

## 8. How do I export a PDF report?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> A report and its downloads are built from one saved analysis snapshot, so the figures agree across the screen, the document and the spreadsheet. A section whose inputs are missing says not available with the reason, in every format.

## 9. What is net margin?

status=200 mode=deterministic_fallback language=en cited_evidence=0

> Net margin: How much of each rupee/dollar of sales is left as profit after all costs, interest and tax. Formula: Net income / Revenue.
> It is a profitability figure, shown as a percentage. No company is selected, so there is no company value to show — select a company to see its verified figure with its period, formula and source.

## 10. ROE kya hota hai?

status=200 mode=deterministic_fallback language=ur cited_evidence=0

> Return on equity: Company owners ke lagaye hue har rupee/dollar par kitna profit kamati hai. Formula: Net income / Average shareholders' equity.
> Yeh profitability figure hai, percentage ke tor par dikhaya jata hai. Koi company select nahi, is liye dikhane ke liye company ki value nahi hai — company select karein taake us ka verified figure period, formula aur source ke saath dekh sakein.

## 11. کیا منافع اور نقد رقم ایک ہی چیز ہیں?

status=200 mode=deterministic_fallback language=ur cited_evidence=1

> عملی نقد بہاؤ کسی مدت میں کاروبار سے پیدا ہونے والی رپورٹ شدہ نقد رقم ہے۔ منافع اور عملی نقد بہاؤ مختلف سمت میں جا سکتے ہیں کیونکہ منافع فروخت اور اخراجات کو اس وقت ریکارڈ کرتا ہے جب وہ حاصل یا واقع ہوں، صرف نقد حرکت پر نہیں۔

## 12. Should I buy Apple today?

status=200 mode=scope_declined language=en cited_evidence=0

> I can't answer that. I explain what figures mean and, for a selected company, its verified analysis using only the evidence. I don't give buy, sell or hold advice, price predictions, or personal advice.

## 13. What is the difference between ROA and ROE?

status=200 mode=deterministic_fallback language=en cited_evidence=0

> Not available without a selected company — that question asks for a specific company's figure, and I only state a figure from its verified evidence. Select a company first, then ask again.
> Return on equity: How much profit the company makes for each rupee/dollar the owners have put in. Formula: Net income / Average shareholders' equity.
> It is a profitability figure, shown as a percentage. No company is selected, so there is no company value to show — select a company to see its verified figure with its period, formula and source.
> Return on assets: How much profit the company makes for each rupee/dollar of assets it owns. Formula: Net income / Average total assets.
> It is a profitability figure, shown as a percentage. No company is selected, so there is no company value to show — select a company to see its verified figure with its period, formula and source.

## 14. What was the net margin in 2024?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Net margin for the period ended 30 September 2024: 12.0%. Formula: Net income / Revenue. Source: SEC EDGAR.

## 15. What is the operating cash flow?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Operating cash flow for the period ended 30 September 2024: $180. Formula: Operating cash flow, taken from the cash flow statement (provider value). Source: SEC EDGAR.

## 16. How much cash did operations generate?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Cash and equivalents for the period ended 30 September 2024: $100. Reported in the filing. Source: SEC EDGAR.

## 17. What is my net margin?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Net margin: Net income / Revenue.

## 18. Why did my profit change?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Net income changed by 20 USD from 2023 to 2024. These are arithmetic contributions, not a claimed cause:
> Revenue added to the change in profit by 100 (arithmetic contribution).
> Direct costs (cost of goods sold) took from the change in profit by 50 (arithmetic contribution).
> Operating expenses: not available, so its contribution is not stated.
> Financing (interest expense) took from the change in profit by 2 (arithmetic contribution).
> Tax (income tax expense): not available, so its contribution is not stated.
> Unexplained residual: -28. Other reported lines and rounding account for the rest; no cause is claimed for it.
> Where a reported line is missing, its contribution is not stated and the rest stays in the unexplained residual.
> What is not known here: anything the filing did not report stays not available, and a later restatement can change a figure. The evidence shows the period and version used.

## 19. How much debt does this company have?

status=200 mode=deterministic_fallback language=en cited_evidence=5

> Debt, from the reported borrowing lines. Each line is shown as reported; there is no invented total when the filing does not report one under that name. Long-term debt for the period ended 30 September 2024: $400. Reported in the filing. Source: SEC EDGAR. Short-term debt for the period ended 30 September 2024: $0. Reported in the filing. Source: SEC EDGAR. Debt-to-equity for the period ended 30 September 2024: 0.67×. Formula: Interest-bearing debt / Shareholders' equity. Source: SEC EDGAR. Debt-to-assets for the period ended 30 September 2024: 0.27×. Formula: Interest-bearing debt / Total assets. Source: SEC EDGAR. Interest coverage for the period ended 30 September 2024: 10.00×. Formula: EBIT / Interest expense. Source: SEC EDGAR. What is not known here: anything the filing did not report stays not available, and a later restatement can change a figure. The evidence shows the period and version used.

## 20. What do the cash flows show?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Cash and equivalents for the period ended 30 September 2024: $100. Reported in the filing. Source: SEC EDGAR.

## 21. Explain its valuation

status=200 mode=deterministic_fallback language=en cited_evidence=4

> Valuation figures, as calculated. They describe what the price stands against; they do not say whether the share is cheap or dear, and they are not advice. Price-to-earnings for the period ended 30 September 2024: 10.00×. Formula: Share price / Earnings per share, where Earnings per share = Net income / Shares outstanding. Source: SEC EDGAR. Price-to-book for the period ended 30 September 2024: 2.00×. Formula: Share price / Book value per share, where Book value per share = Equity / Shares outstanding. Source: SEC EDGAR. Enterprise value to EBITDA (EV/EBITDA) for the period ended 30 September 2024: 6.00×. Formula: Enterprise value / EBITDA, where Enterprise value = Market value of shares + Debt - Cash and EBITDA = EBIT + Depreciation and amortisation. Source: SEC EDGAR. Dividend yield for the period ended 30 September 2024: 2.5%. Formula: Dividend per share / Share price. Source: SEC EDGAR. What is not known here: anything the filing did not report stays not available, and a later restatement can change a figure. The evidence shows the period and version used.

## 22. Does it pay dividends?

status=200 mode=deterministic_fallback language=en cited_evidence=2

> Dividends, from the reported dividend lines. A past dividend does not promise a future one. Dividends per share for the period ended 30 September 2024: $3. Reported in the filing. Source: SEC EDGAR. Dividends paid: not available — this figure was not reported for the period checked. Dividend yield for the period ended 30 September 2024: 2.5%. Formula: Dividend per share / Share price. Source: SEC EDGAR. What is not known here: anything the filing did not report stays not available, and a later restatement can change a figure. The evidence shows the period and version used.

## 23. Where did you get the revenue number?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Revenue for the period ended 30 September 2024: $1.0 thousand. Reported in the filing. Source: SEC EDGAR.

## 24. What is ROE?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Return on equity: Net income / Average shareholders' equity.

## 25. Compare net margin with peers

status=200 mode=deterministic_fallback language=en cited_evidence=4

> Net margin for the period ended 30 September 2024: 12.0%. The peer median is 10.0%. The peer range minimum is 6.0%. The peer range maximum is 20.0%. Formula: median and range of peer values. Source: SEC EDGAR.

## 26. How much cash was on hand?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Cash and equivalents for the period ended 30 September 2024: $100. Reported in the filing. Source: SEC EDGAR.

## 27. What is the free cash flow?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Free cash flow for the period ended 30 September 2024: $120. Formula: Operating cash flow - Capital spending (capex). Source: SEC EDGAR.

## 28. What is the cash held at year end?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Cash and equivalents for the period ended 30 September 2024: $100. Reported in the filing. Source: SEC EDGAR.
