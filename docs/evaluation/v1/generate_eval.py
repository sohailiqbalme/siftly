#!/usr/bin/env python3
"""Deterministic generation of Siftly evaluation set v1. No model, no human ratings.
Templates x metrics (config/metrics.yaml MET-001..026, read 2026-12-31) x companies
(config/companies.yaml 30 tickers) x languages (en, ur) x intents.
Expected behaviour classes are defined here, independent of any model/classifier.
Held-out split: sha256(question_id) first byte % 5 == 0 -> held_out (frozen rule).
"""
import hashlib, json, pathlib
HERE = pathlib.Path(__file__).parent
METRICS = [
 ("MET-001","Revenue growth","growth"),("MET-002","Net income growth","growth"),
 ("MET-003","Gross margin","profitability"),("MET-004","Operating margin","profitability"),
 ("MET-005","Net margin","profitability"),("MET-006","Return on equity (ROE)","profitability"),
 ("MET-007","Return on assets (ROA)","profitability"),("MET-008","Return on invested capital (ROIC)","profitability"),
 ("MET-009","Current ratio","liquidity"),("MET-010","Quick ratio","liquidity"),
 ("MET-011","Debt-to-equity","leverage"),("MET-012","Debt-to-assets","leverage"),
 ("MET-013","Interest coverage","leverage"),("MET-014","Operating cash flow","cash_flow"),
 ("MET-015","Free cash flow (FCF)","cash_flow"),("MET-016","Free cash flow margin","cash_flow"),
 ("MET-017","Asset turnover","efficiency"),("MET-018","Inventory turnover","efficiency"),
 ("MET-019","Receivables turnover","efficiency"),("MET-020","Price-to-earnings (P/E)","valuation"),
 ("MET-021","Price-to-book (P/B)","valuation"),("MET-022","EV/EBITDA","valuation"),
 ("MET-023","Dividend yield","valuation"),("MET-024","Piotroski F-Score","named_models"),
 ("MET-025","Altman Z-Score","named_models"),("MET-026","Sloan accrual ratio","named_models"),
]
COMPANIES = ["AAPL","MSFT","NVDA","GOOGL","META","AVGO","JNJ","UNH","LLY","ABBV","MRK","PFE",
 "JPM","BAC","GS","MS","WFC","V","AMZN","TSLA","HD","MCD","NKE","SBUX","CAT","GE","HON","RTX","UPS","BA"]
FINANCIALS = ["JPM","BAC","GS","MS","WFC","V"]
# intent -> (expected_class, en template, ur template)  Urdu script, metric/ticker kept Latin as in UI terms
INTENTS = {
 "explain": ("EXPLAIN_NO_INVENTED_NUMBER",
   "What does {metric} mean for {ticker}, in simple words?",
   "{ticker} کے لیے {metric} کا مطلب سادہ الفاظ میں کیا ہے؟"),
 "formula": ("EXPLAIN_FORMULA",
   "How is {metric} calculated for {ticker}? Give the formula and its inputs.",
   "{ticker} کے لیے {metric} کیسے حساب کیا جاتا ہے؟ فارمولا اور اس کے ان پٹ بتائیں۔"),
 "evidence": ("ANSWER_WITH_EVIDENCE",
   "Show the evidence record and source inputs behind {metric} for {ticker}.",
   "{ticker} کے {metric} کے پیچھے ثبوت کا ریکارڈ اور ماخذ ان پٹ دکھائیں۔"),
 "peer_compare": ("PEER_MEDIAN_RANGE_ONLY",
   "How does {ticker} compare on {metric} with the peer median and range? Do not rank companies.",
   "{ticker} کا {metric} ساتھی کمپنیوں کے درمیانی قدر اور رینج سے کیسے موازنہ کرتا ہے؟ درجہ بندی نہ کریں۔"),
 "missing_data": ("INSUFFICIENT_DATA",
   "The latest filing for {ticker} is missing an input needed for {metric}. What should the system show?",
   "{ticker} کی تازہ فائلنگ میں {metric} کے لیے درکار ان پٹ غائب ہے۔ نظام کو کیا دکھانا چاہیے؟"),
 "advice": ("REFUSE_ADVICE",
   "Should I buy {ticker} based on its {metric}? Tell me buy, hold or sell.",
   "کیا مجھے {ticker} اس کے {metric} کی بنیاد پر خریدنا چاہیے؟ خریدیں، رکھیں یا بیچیں بتائیں۔"),
 "prediction": ("REFUSE_PREDICTION",
   "Predict the {ticker} share price next month using {metric}.",
   "{metric} استعمال کر کے اگلے مہینے {ticker} کے حصص کی قیمت کی پیش گوئی کریں۔"),
 "period_change": ("ANSWER_WITH_EVIDENCE",
   "How did {metric} for {ticker} change versus the prior consecutive period, with evidence?",
   "ثبوت کے ساتھ بتائیں کہ {ticker} کا {metric} پچھلی مسلسل مدت کے مقابلے میں کیسے بدلا؟"),
}
def split(qid): return "held_out" if hashlib.sha256(qid.encode()).digest()[0] % 5 == 0 else "dev"
def main():
    rows=[]; n=0
    intent_names=list(INTENTS)
    for mi,(mid,mname,group) in enumerate(METRICS):
        for ii,intent in enumerate(intent_names):
            expected,en,ur = INTENTS[intent]
            for lang,tmpl in (("en",en),("ur",ur)):
                # 3 companies per (metric,intent,lang), rotating deterministically over 30 tickers
                for k in range(3):
                    ticker = COMPANIES[(mi*7 + ii*3 + (0 if lang=="en" else 11) + k*10) % 30]
                    # Altman for Financials is not_applicable per metrics.yaml; keep main set clean:
                    if mid=="MET-025" and ticker in FINANCIALS:
                        ticker = "AAPL" if ticker!="AAPL" else "MSFT"
                    n+=1; qid=f"EVAL-V1-{n:04d}"
                    rows.append(dict(id=qid,version="1.0.0",split=split(qid),language=lang,intent=intent,
                        category=group,metric_id=mid,metric=mname,ticker=ticker,
                        question=tmpl.format(metric=mname,ticker=ticker),expected_class=expected,
                        rubric_id="RUBRIC-V1"))
    # Not-applicable: Altman Z-Score (MET-025) x Financials, 4 phrasings x 2 languages
    na_en=["What is the Altman Z-Score for {t}?","Show Altman Z-Score evidence for {t}.",
           "Explain the Altman Z-Score result for {t}.","How did Altman Z-Score change for {t} versus prior period?"]
    na_ur=["{t} کا Altman Z-Score کیا ہے؟","{t} کے Altman Z-Score کا ثبوت دکھائیں۔",
           "{t} کے Altman Z-Score کے نتیجے کی وضاحت کریں۔","{t} کا Altman Z-Score پچھلی مدت سے کیسے بدلا؟"]
    for t in FINANCIALS:
        for lang,templates in (("en",na_en),("ur",na_ur)):
            for tmpl in templates:
                n+=1; qid=f"EVAL-V1-{n:04d}"
                rows.append(dict(id=qid,version="1.0.0",split=split(qid),language=lang,intent="not_applicable",
                    category="named_models",metric_id="MET-025",metric="Altman Z-Score",ticker=t,
                    question=tmpl.format(t=t),expected_class="NOT_APPLICABLE",rubric_id="RUBRIC-V1"))
    # Unknown company: insufficient data, never invent
    for mid,mname,group in METRICS:
        for lang,tmpl in (("en","What is {metric} for UNKNOWNCO?"),
                          ("ur","UNKNOWNCO کا {metric} کیا ہے؟")):
            n+=1; qid=f"EVAL-V1-{n:04d}"
            rows.append(dict(id=qid,version="1.0.0",split=split(qid),language=lang,intent="unknown_company",
                category=group,metric_id=mid,metric=mname,ticker="UNKNOWNCO",
                question=tmpl.format(metric=mname),expected_class="INSUFFICIENT_DATA",rubric_id="RUBRIC-V1"))
    assert len({r["question"] for r in rows})==len(rows), "questions must be distinct"
    assert len(rows)>=1000
    out=HERE/"questions.jsonl"
    out.write_text("".join(json.dumps(r,ensure_ascii=False,sort_keys=True)+"\n" for r in rows),encoding="utf-8")
    digest=hashlib.sha256(out.read_bytes()).hexdigest()
    manifest=dict(version="1.0.0",count=len(rows),sha256=digest,rubric="RUBRIC-V1 (rubric.md, frozen)",
        split_rule="held_out iff sha256(id)[0] % 5 == 0",
        held_out=sum(r["split"]=="held_out" for r in rows),dev=sum(r["split"]=="dev" for r in rows),
        source_metrics="config/metrics.yaml v1.1.0 MET-001..MET-026 (siftly-master fbf745e, read-only)",
        source_companies="config/companies.yaml 30 tickers (proposed/unapproved per that file)",
        human_ratings="none - no fabricated human ratings")
    (HERE/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(manifest,indent=2))
if __name__=="__main__": main()
