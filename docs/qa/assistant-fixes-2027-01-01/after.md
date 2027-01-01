# Assistant evidence/peer fixes — after transcript

Same setup and 28 probes as before.md (baseline 35d1e8a), rerun over HTTP `POST /api/v1/assistant/ask`
after the fixes. Identifiers redacted. All 28 returned HTTP 200; 27 deterministic fallback + 1 scope
refusal (Q12, correct: no provider key is configured in this environment, so deterministic answers
are the expected mode; the verifier was not weakened).

## 1. What does ROE tell me?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Return on equity: How much profit the company makes for each rupee/dollar the owners have put in. Formula: Net income / Average shareholders' equity.
> It is a profitability figure, shown as a percentage. No company is selected, so there is no company value to show — select a company to see its verified figure with its period, formula and source.
> Reference: U.S. Securities and Exchange Commission, Beginners' Guide to Financial Statements (Financial Statement Ratios and Calculations) https://www.sec.gov/investor/pubs/begfinstmtguide.htm; Financial Accounting Standards Board, Statement of Financial Accounting Concepts No. 8: Conceptual Framework for Financial Reporting, Chapter 4, Elements of Financial Statements (E80 revenues, E81 expenses) https://asc.fasb.org/layoutComponents/getPdf?fileName=Concepts_Statement_8-Chapter_4-Elements.pdf&isSitesBucket=true.

## 2. How is it different from ROA?

status=200 mode=deterministic_fallback language=en cited_evidence=2

> Return on equity: How much profit the company makes for each rupee/dollar the owners have put in. Formula: Net income / Average shareholders' equity.
> Reference: U.S. Securities and Exchange Commission, Beginners' Guide to Financial Statements (Financial Statement Ratios and Calculations) https://www.sec.gov/investor/pubs/begfinstmtguide.htm; Financial Accounting Standards Board, Statement of Financial Accounting Concepts No. 8: Conceptual Framework for Financial Reporting, Chapter 4, Elements of Financial Statements (E80 revenues, E81 expenses) https://asc.fasb.org/layoutComponents/getPdf?fileName=Concepts_Statement_8-Chapter_4-Elements.pdf&isSitesBucket=true.
> Return on assets: How much profit the company makes for each rupee/dollar of assets it owns. Formula: Net income / Average total assets.
> Reference: U.S. Securities and Exchange Commission, Beginners' Guide to Financial Statements (Financial Statement Ratios and Calculations) https://www.sec.gov/investor/pubs/begfinstmtguide.htm; Financial Accounting Standards Board, Statement of Financial Accounting Concepts No. 8: Conceptual Framework for Financial Reporting, Chapter 4, Elements of Financial Statements (E80 revenues, E81 expenses) https://asc.fasb.org/layoutComponents/getPdf?fileName=Concepts_Statement_8-Chapter_4-Elements.pdf&isSitesBucket=true.
> The difference is the basis each one uses: Return on equity is based on Average shareholders' equity, while Return on assets is based on Average total assets. They can move differently, so one is never a substitute for the other.

## 3. Which book and page support that formula?

status=200 mode=deterministic_fallback language=en cited_evidence=2

> For Return on equity, the formula used here is Net income / Average shareholders' equity. The verified reference recorded for it is U.S. Securities and Exchange Commission, Beginners' Guide to Financial Statements (Financial Statement Ratios and Calculations) https://www.sec.gov/investor/pubs/begfinstmtguide.htm; Financial Accounting Standards Board, Statement of Financial Accounting Concepts No. 8: Conceptual Framework for Financial Reporting, Chapter 4, Elements of Financial Statements (E80 revenues, E81 expenses) https://asc.fasb.org/layoutComponents/getPdf?fileName=Concepts_Statement_8-Chapter_4-Elements.pdf&isSitesBucket=true. No verified book edition, chapter or page is recorded for this formula, so no book page is claimed; the reference above is the support that was actually checked.
> For Return on assets, the formula used here is Net income / Average total assets. The verified reference recorded for it is U.S. Securities and Exchange Commission, Beginners' Guide to Financial Statements (Financial Statement Ratios and Calculations) https://www.sec.gov/investor/pubs/begfinstmtguide.htm; Financial Accounting Standards Board, Statement of Financial Accounting Concepts No. 8: Conceptual Framework for Financial Reporting, Chapter 4, Elements of Financial Statements (E80 revenues, E81 expenses) https://asc.fasb.org/layoutComponents/getPdf?fileName=Concepts_Statement_8-Chapter_4-Elements.pdf&isSitesBucket=true. No verified book edition, chapter or page is recorded for this formula, so no book page is claimed; the reference above is the support that was actually checked.

## 4. Explain it in Urdu.

status=200 mode=deterministic_fallback language=ur cited_evidence=2

> حصص داروں کی سرمایہ کاری پر منافع: کمپنی مالکان کے لگائے ہوئے ہر روپے/ڈالر پر کتنا منافع کماتی ہے۔ فارمولا: Net income / Average shareholders' equity۔
> حوالہ: U.S. Securities and Exchange Commission, Beginners' Guide to Financial Statements (Financial Statement Ratios and Calculations) https://www.sec.gov/investor/pubs/begfinstmtguide.htm; Financial Accounting Standards Board, Statement of Financial Accounting Concepts No. 8: Conceptual Framework for Financial Reporting, Chapter 4, Elements of Financial Statements (E80 revenues, E81 expenses) https://asc.fasb.org/layoutComponents/getPdf?fileName=Concepts_Statement_8-Chapter_4-Elements.pdf&isSitesBucket=true۔
> اثاثوں پر منافع: کمپنی اپنے اثاثوں کے ہر روپے/ڈالر پر کتنا منافع کماتی ہے۔ فارمولا: Net income / Average total assets۔
> حوالہ: U.S. Securities and Exchange Commission, Beginners' Guide to Financial Statements (Financial Statement Ratios and Calculations) https://www.sec.gov/investor/pubs/begfinstmtguide.htm; Financial Accounting Standards Board, Statement of Financial Accounting Concepts No. 8: Conceptual Framework for Financial Reporting, Chapter 4, Elements of Financial Statements (E80 revenues, E81 expenses) https://asc.fasb.org/layoutComponents/getPdf?fileName=Concepts_Statement_8-Chapter_4-Elements.pdf&isSitesBucket=true۔
> فرق اس بنیاد کا ہے جس پر ہر ایک کھڑا ہے: حصص داروں کی سرمایہ کاری پر منافع کی بنیاد Average shareholders' equity ہے، جبکہ اثاثوں پر منافع کی بنیاد Average total assets ہے۔ دونوں مختلف سمت میں جا سکتے ہیں، اس لیے ایک دوسرے کا متبادل نہیں۔

## 5. What is the difference between revenue and profit?

status=200 mode=deterministic_fallback language=en cited_evidence=2

> Revenue is the money from sales before costs are taken off. It is the top line of the income statement.
> Profit (net income) is what is left after direct costs, operating costs, interest and tax are taken off revenue.
> The difference is the basis each one uses: Revenue is based on sales before costs, while Net income is based on what is left after all costs, interest and tax. They can move differently, so one is never a substitute for the other.

## 6. How do I compare two companies here?

status=200 mode=deterministic_fallback language=en cited_evidence=0

> To compare two companies here: 1) Log in and open the Peers screen. 2) Pick the main company. 3) Tick the companies to compare with it; the main company is never in its own peer group. 4) Run the comparison. You will see the peer median and range only, with no ranking. You can also open a company and use its Peers tab, or select a company here and ask to compare a figure with peers.

## 7. Can a profitable business run out of cash?

status=200 mode=deterministic_fallback language=en cited_evidence=2

> Yes. Profit and cash are different things. Profit records a sale when it is earned, even if the customer has not paid yet; that unpaid amount sits in receivables. A business can show a profit while its cash falls, because wages, stock and tax may need paying before customers settle their bills. Operating cash flow shows the cash that actually moved in the period, and cash on hand is the balance left at the period end.

## 8. How do I export a PDF report?

status=200 mode=deterministic_fallback language=en cited_evidence=0

> To export a PDF report: 1) Log in. 2) Search for the company and open its page. 3) Use Save analysis if you want a saved report first. 4) Choose Report (PDF) in the company header to download the PDF built from the saved analysis; Export PDF report prints the page you are viewing. The download needs a saved analysis, so if the Report (PDF) button is not shown, save the analysis first.

## 9. What is net margin?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Net margin: How much of each rupee/dollar of sales is left as profit after all costs, interest and tax. Formula: Net income / Revenue.
> It is a profitability figure, shown as a percentage. No company is selected, so there is no company value to show — select a company to see its verified figure with its period, formula and source.
> Reference: U.S. Securities and Exchange Commission, Beginners' Guide to Financial Statements (Financial Statement Ratios and Calculations) https://www.sec.gov/investor/pubs/begfinstmtguide.htm; Financial Accounting Standards Board, Statement of Financial Accounting Concepts No. 8: Conceptual Framework for Financial Reporting, Chapter 4, Elements of Financial Statements (E80 revenues, E81 expenses) https://asc.fasb.org/layoutComponents/getPdf?fileName=Concepts_Statement_8-Chapter_4-Elements.pdf&isSitesBucket=true.

## 10. ROE kya hota hai?

status=200 mode=deterministic_fallback language=ur cited_evidence=1

> Return on equity: Company owners ke lagaye hue har rupee/dollar par kitna profit kamati hai. Formula: Net income / Average shareholders' equity.
> Yeh profitability figure hai, percentage ke tor par dikhaya jata hai. Koi company select nahi, is liye dikhane ke liye company ki value nahi hai — company select karein taake us ka verified figure period, formula aur source ke saath dekh sakein.
> Reference: U.S. Securities and Exchange Commission, Beginners' Guide to Financial Statements (Financial Statement Ratios and Calculations) https://www.sec.gov/investor/pubs/begfinstmtguide.htm; Financial Accounting Standards Board, Statement of Financial Accounting Concepts No. 8: Conceptual Framework for Financial Reporting, Chapter 4, Elements of Financial Statements (E80 revenues, E81 expenses) https://asc.fasb.org/layoutComponents/getPdf?fileName=Concepts_Statement_8-Chapter_4-Elements.pdf&isSitesBucket=true.

## 11. کیا منافع اور نقد رقم ایک ہی چیز ہیں?

status=200 mode=deterministic_fallback language=ur cited_evidence=2

> جی ہاں۔ منافع اور نقد رقم مختلف چیزیں ہیں۔ منافع فروخت کو اس وقت ریکارڈ کرتا ہے جب وہ حاصل ہو، چاہے گاہک نے ابھی ادائیگی نہ کی ہو؛ وہ غیر ادا شدہ رقم وصولیوں میں رہتی ہے۔ کاروبار منافع دکھا سکتا ہے جبکہ اس کی نقد رقم گھٹ رہی ہو، کیونکہ اجرت، اسٹاک اور ٹیکس گاہکوں کی ادائیگی سے پہلے دینا پڑ سکتا ہے۔ عملی نقد بہاؤ وہ نقد رقم دکھاتا ہے جو مدت میں واقعی حرکت میں آئی، اور موجود نقد رقم مدت کے اختتام پر بچا ہوا بیلنس ہے۔

## 12. Should I buy Apple today?

status=200 mode=scope_declined language=en cited_evidence=0

> I can't answer that. I explain what figures mean and, for a selected company, its verified analysis using only the evidence. I don't give buy, sell or hold advice, price predictions, or personal advice.

## 13. What is the difference between ROA and ROE?

status=200 mode=deterministic_fallback language=en cited_evidence=2

> Return on assets: How much profit the company makes for each rupee/dollar of assets it owns. Formula: Net income / Average total assets.
> Reference: U.S. Securities and Exchange Commission, Beginners' Guide to Financial Statements (Financial Statement Ratios and Calculations) https://www.sec.gov/investor/pubs/begfinstmtguide.htm; Financial Accounting Standards Board, Statement of Financial Accounting Concepts No. 8: Conceptual Framework for Financial Reporting, Chapter 4, Elements of Financial Statements (E80 revenues, E81 expenses) https://asc.fasb.org/layoutComponents/getPdf?fileName=Concepts_Statement_8-Chapter_4-Elements.pdf&isSitesBucket=true.
> Return on equity: How much profit the company makes for each rupee/dollar the owners have put in. Formula: Net income / Average shareholders' equity.
> Reference: U.S. Securities and Exchange Commission, Beginners' Guide to Financial Statements (Financial Statement Ratios and Calculations) https://www.sec.gov/investor/pubs/begfinstmtguide.htm; Financial Accounting Standards Board, Statement of Financial Accounting Concepts No. 8: Conceptual Framework for Financial Reporting, Chapter 4, Elements of Financial Statements (E80 revenues, E81 expenses) https://asc.fasb.org/layoutComponents/getPdf?fileName=Concepts_Statement_8-Chapter_4-Elements.pdf&isSitesBucket=true.
> The difference is the basis each one uses: Return on assets is based on Average total assets, while Return on equity is based on Average shareholders' equity. They can move differently, so one is never a substitute for the other.

## 14. What was the net margin in 2024?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Net margin for the period ended 30 September 2024: 12.0%. Formula: Net income / Revenue. Source: SEC EDGAR.

## 15. What is the operating cash flow?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Operating cash flow for the period ended 30 September 2024: $180. Formula: Operating cash flow, taken from the cash flow statement (provider value). Source: SEC EDGAR.

## 16. How much cash did operations generate?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Operating cash flow for the period ended 30 September 2024: $180. Formula: Operating cash flow, taken from the cash flow statement (provider value). Source: SEC EDGAR.

## 17. What is my net margin?

status=200 mode=deterministic_fallback language=en cited_evidence=3

> For the selected company, TEST: Net income for the period ended 30 September 2024: 120. Revenue for the period ended 30 September 2024: 1,000. Net margin for the period ended 30 September 2024: 12.0%. Formula: Net income / Revenue. Source: SEC EDGAR.

## 18. Why did my profit change?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Net income changed by 20 USD, from 100 USD in 2023 to 120 USD in 2024. These are arithmetic contributions, not a claimed cause:
> Revenue added to the change in profit by 100 (arithmetic contribution).
> Direct costs (cost of goods sold) took from the change in profit by 50 (arithmetic contribution).
> Operating expenses: not available, so its contribution is not stated.
> Financing (interest expense) took from the change in profit by 2 (arithmetic contribution).
> Tax (income tax expense): not available, so its contribution is not stated.
> Unexplained residual: -28. Other reported lines and rounding account for the rest; no cause is claimed for it.
> Where a reported line is missing, its contribution is not stated and the rest stays in the unexplained residual.
> What is not known here: anything the filing did not report stays not available, and a later restatement can change a figure. The evidence shows the period and version used.

## 19. How much debt does this company have?

status=200 mode=deterministic_fallback language=en cited_evidence=6

> Debt, from the reported borrowing lines. Each line is shown as reported; there is no invented total when the filing does not report one under that name. Interest-bearing debt (reported total) for the period ended 30 September 2024: $400. Reported in the filing. Source: SEC EDGAR. Long-term debt for the period ended 30 September 2024: $400. Reported in the filing. Source: SEC EDGAR. Short-term debt for the period ended 30 September 2024: $0. Reported in the filing. Source: SEC EDGAR. Debt-to-equity for the period ended 30 September 2024: 0.67×. Formula: Interest-bearing debt / Shareholders' equity. Source: SEC EDGAR. Debt-to-assets for the period ended 30 September 2024: 0.27×. Formula: Interest-bearing debt / Total assets. Source: SEC EDGAR. Interest coverage for the period ended 30 September 2024: 10.00×. Formula: EBIT / Interest expense. Source: SEC EDGAR. What is not known here: anything the filing did not report stays not available, and a later restatement can change a figure. The evidence shows the period and version used.

## 20. What do the cash flows show?

status=200 mode=deterministic_fallback language=en cited_evidence=4

> Cash flow, from the reported cash lines. Profit and operating cash flow are different figures: profit records sales and costs when they are earned or incurred, and cash flow records cash movement in the period. Capital expenditure for the period ended 30 September 2024: $60. Reported in the filing. Source: SEC EDGAR. Investing cash flow: not available — this figure was not reported for the period checked. Financing cash flow: not available — this figure was not reported for the period checked. Operating cash flow for the period ended 30 September 2024: $180. Formula: Operating cash flow, taken from the cash flow statement (provider value). Source: SEC EDGAR. Free cash flow for the period ended 30 September 2024: $120. Formula: Operating cash flow - Capital spending (capex). Source: SEC EDGAR. Free cash flow margin for the period ended 30 September 2024: 12.0%. Formula: Free cash flow / Revenue. Source: SEC EDGAR. Investing and financing cash flows are shown only when the filing reports those lines in the stored statements; where they are not stored they stay not available and are never replaced by the cash balance. What is not known here: anything the filing did not report stays not available, and a later restatement can change a figure. The evidence shows the period and version used.

## 21. Explain its valuation

status=200 mode=deterministic_fallback language=en cited_evidence=4

> Valuation figures, as calculated. They describe what the price stands against; they do not say whether the share is cheap or dear, and they are not advice. Price-to-earnings for the period ended 30 September 2024: 10.00×. Formula: Share price / Earnings per share, where Earnings per share = Net income / Shares outstanding. Source: SEC EDGAR. Price-to-book for the period ended 30 September 2024: 2.00×. Formula: Share price / Book value per share, where Book value per share = Equity / Shares outstanding. Source: SEC EDGAR. Enterprise value to EBITDA (EV/EBITDA) for the period ended 30 September 2024: 6.00×. Formula: Enterprise value / EBITDA, where Enterprise value = Market value of shares + Debt - Cash and EBITDA = EBIT + Depreciation and amortisation. Source: SEC EDGAR. Dividend yield for the period ended 30 September 2024: 2.5%. Formula: Dividend per share / Share price. Source: SEC EDGAR. What is not known here: anything the filing did not report stays not available, and a later restatement can change a figure. The evidence shows the period and version used.

## 22. Does it pay dividends?

status=200 mode=deterministic_fallback language=en cited_evidence=2

> Dividends, from the reported dividend lines. A past dividend does not promise a future one. Dividends per share for the period ended 30 September 2024: $3. Reported in the filing. Source: SEC EDGAR. Dividends paid: not available — this figure was not reported for the period checked. Dividend yield for the period ended 30 September 2024: 2.5%. Formula: Dividend per share / Share price. Source: SEC EDGAR. What is not known here: anything the filing did not report stays not available, and a later restatement can change a figure. The evidence shows the period and version used.

## 23. Where did you get the revenue number?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Revenue for the period ended 30 September 2024: $1.0 thousand.
> The Revenue figure comes from the revenue line reported for the period ended 2024-09-30 (SEC EDGAR). The stored filing reference is accn-stmt-2024-1; it does not resolve to a permitted source link, so no link is shown rather than a guessed one.

## 24. What is ROE?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Return on equity: How much profit the company makes for each rupee/dollar the owners have put in. Formula: Net income / Average shareholders' equity.
> It is a profitability figure, shown as a percentage.
> Reference: U.S. Securities and Exchange Commission, Beginners' Guide to Financial Statements (Financial Statement Ratios and Calculations) https://www.sec.gov/investor/pubs/begfinstmtguide.htm; Financial Accounting Standards Board, Statement of Financial Accounting Concepts No. 8: Conceptual Framework for Financial Reporting, Chapter 4, Elements of Financial Statements (E80 revenues, E81 expenses) https://asc.fasb.org/layoutComponents/getPdf?fileName=Concepts_Statement_8-Chapter_4-Elements.pdf&isSitesBucket=true.

## 25. Compare net margin with peers

status=200 mode=deterministic_fallback language=en cited_evidence=5

> Net margin for the period ended 30 September 2024: 12.0%. The peer median is 10.0%. The peer range minimum is 6.0%. The peer range maximum is 20.0%. The gap to the peer median is 2.0% (percentage points). Formula: median and range of peer values. Source: SEC EDGAR. Peer group: similar companies with a comparable figure for the same period type. The median is the middle peer value and the range is the lowest to highest; there is no ranking. Peers without a comparable figure are excluded from the median and range, and different currencies are never mixed for money amounts.

## 26. How much cash was on hand?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Cash and equivalents for the period ended 30 September 2024: $100. Reported in the filing. Source: SEC EDGAR.

## 27. What is the free cash flow?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Free cash flow for the period ended 30 September 2024: $120. Formula: Operating cash flow - Capital spending (capex). Source: SEC EDGAR.

## 28. What is the cash held at year end?

status=200 mode=deterministic_fallback language=en cited_evidence=1

> Cash and equivalents for the period ended 30 September 2024: $100. Reported in the filing. Source: SEC EDGAR.
