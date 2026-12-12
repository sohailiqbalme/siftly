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
    riskRuleIds: ["profitability-risk", "margin-pressure"],
  },
  {
    id: "returns",
    formulaIds: ["return_on_equity", "return_on_assets", "return_on_invested_capital"],
    riskRuleIds: [],
  },
  {
    id: "liquidity",
    formulaIds: ["current_ratio", "quick_ratio"],
    riskRuleIds: ["liquidity-risk"],
  },
  {
    id: "leverage",
    formulaIds: ["debt_to_equity", "debt_to_assets", "interest_coverage"],
    riskRuleIds: ["leverage-risk"],
  },
  {
    id: "cash-flow",
    formulaIds: ["operating_cash_flow", "free_cash_flow", "free_cash_flow_margin"],
    riskRuleIds: ["free-cash-flow-risk"],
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
    riskRuleIds: ["profit-up-cash-down", "sales-up-cash-down"],
  },
  {
    id: "risk-rules",
    formulaIds: [],
    riskRuleIds: [
      "liquidity-risk",
      "profitability-risk",
      "leverage-risk",
      "free-cash-flow-risk",
      "margin-pressure",
      "profit-up-cash-down",
      "sales-up-cash-down",
      "data-quality",
    ],
  },
  { id: "limits", formulaIds: [], riskRuleIds: ["data-quality"], body: "limits" },
];
