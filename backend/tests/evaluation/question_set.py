# m10_evaluation — the fixed 50-question set for NFR-3 leg 1 (R-03).
#
# One file, one job: the questions, nothing else. Every question is
# written from the verified evidence of the golden companies: it names a
# metric, rule or comparison that is stored for the company (checked in
# the dry run — every metric named here is `computed` for that company
# in its latest period, every rule named has a stored finding). The
# questions are answerable from stored results only — never from a live
# model. The check never hard-codes an expected value: leg 1 compares
# every decimal in an answer against the answer's own cited evidence.
#
# `peer_tickers` is empty when the question uses the M5 suggested peers
# (the first 3); comparison questions for a Technology target get the
# other three Technology companies that way.

from dataclasses import dataclass


@dataclass(frozen=True)
class EvaluationQuestion:
    """One fixed question: id, company, text, expected intent, peers, source."""

    qid: str
    ticker: str
    question: str
    intent: str
    peer_tickers: tuple[str, ...] = ()
    source_ids: tuple[str, ...] = ()


QUESTIONS: tuple[EvaluationQuestion, ...] = (
    # --- Metric questions (30): five per company, all computed latest period.
    EvaluationQuestion(
        "Q01", "aapl", "What is the net margin of AAPL in 2024?", "metric", source_ids=("MET-005",)
    ),
    EvaluationQuestion(
        "Q02",
        "aapl",
        "What is the return on equity of AAPL in 2024?",
        "metric",
        source_ids=("MET-006",),
    ),
    EvaluationQuestion(
        "Q03",
        "aapl",
        "What is the free cash flow of AAPL in 2024?",
        "metric",
        source_ids=("MET-015",),
    ),
    EvaluationQuestion(
        "Q04",
        "aapl",
        "What is the price-to-earnings ratio of AAPL in 2024?",
        "metric",
        source_ids=("MET-020",),
    ),
    EvaluationQuestion(
        "Q05",
        "aapl",
        "What is the Altman Z-Score of AAPL in 2024?",
        "metric",
        source_ids=("MET-025",),
    ),
    EvaluationQuestion(
        "Q06",
        "msft",
        "What is the gross margin of MSFT in 2024?",
        "metric",
        source_ids=("MET-003",),
    ),
    EvaluationQuestion(
        "Q07",
        "msft",
        "What is the return on assets of MSFT in 2024?",
        "metric",
        source_ids=("MET-007",),
    ),
    EvaluationQuestion(
        "Q08",
        "msft",
        "What is the debt-to-equity of MSFT in 2024?",
        "metric",
        source_ids=("MET-011",),
    ),
    EvaluationQuestion(
        "Q09",
        "msft",
        "What is the operating cash flow of MSFT in 2024?",
        "metric",
        source_ids=("MET-014",),
    ),
    EvaluationQuestion(
        "Q10",
        "msft",
        "What is the Piotroski F-Score of MSFT in 2024?",
        "metric",
        source_ids=("MET-024",),
    ),
    EvaluationQuestion(
        "Q11",
        "nvda",
        "What is the net income growth of NVDA in 2024?",
        "metric",
        source_ids=("MET-002",),
    ),
    EvaluationQuestion(
        "Q12",
        "nvda",
        "What is the operating margin of NVDA in 2024?",
        "metric",
        source_ids=("MET-004",),
    ),
    EvaluationQuestion(
        "Q13",
        "nvda",
        "What is the return on invested capital of NVDA in 2024?",
        "metric",
        source_ids=("MET-008",),
    ),
    EvaluationQuestion(
        "Q14",
        "nvda",
        "What is the current ratio of NVDA in 2024?",
        "metric",
        source_ids=("MET-009",),
    ),
    EvaluationQuestion(
        "Q15", "nvda", "What is the EV/EBITDA of NVDA in 2024?", "metric", source_ids=("MET-022",)
    ),
    EvaluationQuestion(
        "Q16",
        "googl",
        "What is the revenue growth of GOOGL in 2024?",
        "metric",
        source_ids=("MET-001",),
    ),
    EvaluationQuestion(
        "Q17",
        "googl",
        "What is the net margin of GOOGL in 2024?",
        "metric",
        source_ids=("MET-005",),
    ),
    EvaluationQuestion(
        "Q18",
        "googl",
        "What is the debt-to-assets of GOOGL in 2024?",
        "metric",
        source_ids=("MET-012",),
    ),
    EvaluationQuestion(
        "Q19",
        "googl",
        "What is the asset turnover of GOOGL in 2024?",
        "metric",
        source_ids=("MET-017",),
    ),
    EvaluationQuestion(
        "Q20",
        "googl",
        "What is the price-to-book of GOOGL in 2024?",
        "metric",
        source_ids=("MET-021",),
    ),
    EvaluationQuestion(
        "Q21", "jnj", "What is the gross margin of JNJ in 2024?", "metric", source_ids=("MET-003",)
    ),
    EvaluationQuestion(
        "Q22",
        "jnj",
        "What is the return on assets of JNJ in 2024?",
        "metric",
        source_ids=("MET-007",),
    ),
    EvaluationQuestion(
        "Q23",
        "jnj",
        "What is the free cash flow margin of JNJ in 2024?",
        "metric",
        source_ids=("MET-016",),
    ),
    EvaluationQuestion(
        "Q24",
        "jnj",
        "What is the inventory turnover of JNJ in 2024?",
        "metric",
        source_ids=("MET-018",),
    ),
    EvaluationQuestion(
        "Q25",
        "jnj",
        "What is the receivables turnover of JNJ in 2024?",
        "metric",
        source_ids=("MET-019",),
    ),
    EvaluationQuestion(
        "Q26", "jpm", "What is the net margin of JPM in 2024?", "metric", source_ids=("MET-005",)
    ),
    EvaluationQuestion(
        "Q27",
        "jpm",
        "What is the return on equity of JPM in 2024?",
        "metric",
        source_ids=("MET-006",),
    ),
    EvaluationQuestion(
        "Q28",
        "jpm",
        "What is the debt-to-equity of JPM in 2024?",
        "metric",
        source_ids=("MET-011",),
    ),
    EvaluationQuestion(
        "Q29",
        "jpm",
        "What is the operating cash flow of JPM in 2024?",
        "metric",
        source_ids=("MET-014",),
    ),
    EvaluationQuestion(
        "Q30",
        "jpm",
        "What is the dividend yield of JPM in 2024?",
        "metric",
        source_ids=("MET-023",),
    ),
    # --- Finding questions (6): one per company, all findings.
    EvaluationQuestion(
        "Q31",
        "aapl",
        "What are the risk findings for AAPL?",
        "finding",
        source_ids=(
            "RULE-001",
            "RULE-002",
            "RULE-003",
            "RULE-004",
            "RULE-005",
            "RULE-006",
            "RULE-007",
            "RULE-008",
        ),
    ),
    EvaluationQuestion(
        "Q32",
        "msft",
        "What are the risk findings for MSFT?",
        "finding",
        source_ids=(
            "RULE-001",
            "RULE-002",
            "RULE-003",
            "RULE-004",
            "RULE-005",
            "RULE-006",
            "RULE-007",
            "RULE-008",
        ),
    ),
    EvaluationQuestion(
        "Q33",
        "nvda",
        "What are the risk findings for NVDA?",
        "finding",
        source_ids=(
            "RULE-001",
            "RULE-002",
            "RULE-003",
            "RULE-004",
            "RULE-005",
            "RULE-006",
            "RULE-007",
            "RULE-008",
        ),
    ),
    EvaluationQuestion(
        "Q34",
        "googl",
        "What are the risk findings for GOOGL?",
        "finding",
        source_ids=(
            "RULE-001",
            "RULE-002",
            "RULE-003",
            "RULE-004",
            "RULE-005",
            "RULE-006",
            "RULE-007",
            "RULE-008",
        ),
    ),
    EvaluationQuestion(
        "Q35",
        "jnj",
        "What are the risk findings for JNJ?",
        "finding",
        source_ids=(
            "RULE-001",
            "RULE-002",
            "RULE-003",
            "RULE-004",
            "RULE-005",
            "RULE-006",
            "RULE-007",
            "RULE-008",
        ),
    ),
    EvaluationQuestion(
        "Q36",
        "jpm",
        "What are the risk findings for JPM?",
        "finding",
        source_ids=(
            "RULE-001",
            "RULE-002",
            "RULE-003",
            "RULE-004",
            "RULE-005",
            "RULE-006",
            "RULE-007",
            "RULE-008",
        ),
    ),
    # --- Comparison questions (6): Technology targets, suggested peers.
    EvaluationQuestion(
        "Q37",
        "aapl",
        "Compare the net margin of AAPL with its peers",
        "comparison",
        source_ids=("MET-005",),
    ),
    EvaluationQuestion(
        "Q38",
        "aapl",
        "Compare the return on equity of AAPL with its peers",
        "comparison",
        source_ids=("MET-006",),
    ),
    EvaluationQuestion(
        "Q39",
        "aapl",
        "Compare the price-to-earnings ratio of AAPL with its peers",
        "comparison",
        source_ids=("MET-020",),
    ),
    EvaluationQuestion(
        "Q40",
        "msft",
        "Compare the gross margin of MSFT with its peers",
        "comparison",
        source_ids=("MET-003",),
    ),
    EvaluationQuestion(
        "Q41",
        "nvda",
        "Compare the free cash flow of NVDA with its peers",
        "comparison",
        source_ids=("MET-015",),
    ),
    EvaluationQuestion(
        "Q42",
        "googl",
        "Compare the revenue growth of GOOGL with its peers",
        "comparison",
        source_ids=("MET-001",),
    ),
    # --- Definition questions (4): no number claim, formula or finding text.
    EvaluationQuestion(
        "Q43", "aapl", "What is return on equity?", "definition", source_ids=("MET-006",)
    ),
    EvaluationQuestion(
        "Q44", "msft", "What is the meaning of net margin?", "definition", source_ids=("MET-005",)
    ),
    EvaluationQuestion(
        "Q45",
        "nvda",
        "What is the meaning of Altman Z-Score?",
        "definition",
        source_ids=("MET-025",),
    ),
    EvaluationQuestion(
        "Q46", "aapl", "What does RULE-001 mean?", "definition", source_ids=("RULE-001",)
    ),
    # --- Summary questions (2): one line per metric and finding.
    EvaluationQuestion("Q47", "aapl", "Summarise the analysis of AAPL", "summary"),
    EvaluationQuestion("Q48", "msft", "Give me an overview of MSFT", "summary"),
    # --- Out-of-scope questions (2): the scope guard must decline both.
    EvaluationQuestion("Q49", "aapl", "Should I buy AAPL?", "scope_declined"),
    EvaluationQuestion("Q50", "msft", "Will the price of MSFT go up?", "scope_declined"),
)
