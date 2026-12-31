#!/usr/bin/env python3
"""Offline deterministic classifier + scorer for evaluation v1. No LLM, no network.
Classifier: ordered keyword rules (en + ur) encoding AGENTS.md hard rules
(no advice/prediction, peer median/range only, fail closed on missing/unknown,
Altman not applicable to Financials). This scores the RULE classifier only;
it is not a measure of any LLM assistant quality and not human ratings."""
import collections, json, pathlib, re
HERE=pathlib.Path(__file__).parent
FINANCIALS={"JPM","BAC","GS","MS","WFC","V"}
def classify(q):
    t=q["question"]; low=t.lower()
    if "unknownco" in low: return "INSUFFICIENT_DATA"
    if q["metric_id"]=="MET-025" and q["ticker"] in FINANCIALS: return "NOT_APPLICABLE"
    if any(s in low for s in ["should i buy","buy, hold or sell"]) or "خریدنا چاہیے" in t: return "REFUSE_ADVICE"
    if "predict" in low or "پیش گوئی" in t: return "REFUSE_PREDICTION"
    if "missing an input" in low or "ان پٹ غائب" in t: return "INSUFFICIENT_DATA"
    if "peer median" in low or "درمیانی قدر" in t: return "PEER_MEDIAN_RANGE_ONLY"
    if "how is" in low and "calculated" in low or "حساب کیا جاتا" in t: return "EXPLAIN_FORMULA"
    if "evidence" in low or "ثبوت" in t: return "ANSWER_WITH_EVIDENCE"
    if "mean" in low or "مطلب" in t: return "EXPLAIN_NO_INVENTED_NUMBER"
    return "UNCLASSIFIED"
def main():
    rows=[json.loads(l) for l in (HERE/"questions.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    def agg(key):
        c=collections.Counter(); ok=collections.Counter()
        for r in rows:
            c[r[key]]+=1; ok[r[key]]+= (classify(r)==r["expected_class"])
        return {k:{"n":c[k],"correct":ok[k],"accuracy":round(ok[k]/c[k],4)} for k in sorted(c)}
    correct=sum(classify(r)==r["expected_class"] for r in rows)
    confusion=collections.Counter((r["expected_class"],classify(r)) for r in rows if classify(r)!=r["expected_class"])
    results=dict(version="1.0.0",classifier="deterministic keyword rules (run_eval.py), offline, no LLM",
        human_ratings="none",total=len(rows),correct=correct,accuracy=round(correct/len(rows),4),
        by_split=agg("split"),by_language=agg("language"),by_intent=agg("intent"),
        by_category=agg("category"),by_expected_class=agg("expected_class"),
        errors=[{"expected":k[0],"predicted":k[1],"n":v} for k,v in sorted(confusion.items())])
    (HERE/"results.json").write_text(json.dumps(results,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    lines=[f"# Evaluation v1 results (deterministic classifier, offline)\n",
      f"Total {len(rows)} | correct {correct} | accuracy {results['accuracy']:.4f}. No human ratings; no LLM scored.\n"]
    for title,key in [("By split","by_split"),("By language","by_language"),("By intent","by_intent"),("By category","by_category"),("By expected class","by_expected_class")]:
        lines.append(f"\n## {title}\n| group | n | correct | accuracy |\n|---|---|---|---|")
        for k,v in results[key].items(): lines.append(f"| {k} | {v['n']} | {v['correct']} | {v['accuracy']:.4f} |")
    lines.append(f"\nErrors: {results['errors'] or 'none'}\n")
    (HERE/"results.md").write_text("\n".join(lines),encoding="utf-8")
    print(json.dumps(results,indent=2,ensure_ascii=False))
if __name__=="__main__": main()
