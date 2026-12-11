/** The 14-lesson path structure (brief 8.6). Lesson words live in i18n
 * (learn.lessons, EN + UR); this file only says which already-published
 * catalogue entries each lesson teaches, so a lesson can never drift
 * from the formula catalogue or the risk rules it is built from. */
export type LessonStructure = {
  id: string;
  /** Formula ids from docs.formulas, in catalogue order. */
  formulaIds: string[];
  /** Risk rule ids from docs.riskRules. */
  riskRuleIds: string[];
  /** Special body: the five pipeline steps, or the standing limits. */
  body?: "pipeline" | "limits";
};

export const LESSON_STRUCTURE: LessonStructure[] = [
  { id: "how-it-works", formulaIds: [], riskRuleIds: [], body: "pipeline" },
  { id: "growth", formulaIds: ["revenue_growth", "net_income_growth"], riskRuleIds: [] },
  {
    id: "margins",
    formulaIds: ["gross_margin", "operating_margin", "net_margin"],
    riskRuleIds: ["RULE-002", "RULE-005"],
  },
  {
    id: "returns",
    formulaIds: ["return_on_equity", "return_on_assets", "return_on_invested_capital"],
    riskRuleIds: [],
  },
  { id: "liquidity", formulaIds: ["current_ratio", "quick_ratio"], riskRuleIds: ["RULE-001"] },
  {
    id: "leverage",
    formulaIds: ["debt_to_equity", "debt_to_assets", "interest_coverage"],
    riskRuleIds: ["RULE-003"],
  },
  {
    id: "cash-flow",
    formulaIds: ["operating_cash_flow", "free_cash_flow", "free_cash_flow_margin"],
    riskRuleIds: ["RULE-004"],
  },
  {
    id: "efficiency",
    formulaIds: ["asset_turnover", "inventory_turnover", "receivables_turnover"],
    riskRuleIds: [],
  },
  {
    id: "valuation",
    formulaIds: ["price_to_earnings", "price_to_book", "ev_ebitda", "dividend_yield"],
    riskRuleIds: [],
  },
  { id: "piotroski", formulaIds: ["piotroski_f_score"], riskRuleIds: [] },
  { id: "altman", formulaIds: ["altman_z_score"], riskRuleIds: [] },
  {
    id: "sloan",
    formulaIds: ["sloan_accrual_ratio"],
    riskRuleIds: ["RULE-006", "RULE-007"],
  },
  {
    id: "risk-rules",
    formulaIds: [],
    riskRuleIds: [
      "RULE-001",
      "RULE-002",
      "RULE-003",
      "RULE-004",
      "RULE-005",
      "RULE-006",
      "RULE-007",
      "RULE-008",
    ],
  },
  { id: "limits", formulaIds: [], riskRuleIds: ["RULE-008"], body: "limits" },
];
