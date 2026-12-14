/**
 * Documented product counts shown on the landing page: 30 candidate
 * companies, 8 risk rules, and 0 advice (the product gives no
 * buy/sell advice). The formula count is deliberately not stored
 * here: the landing page derives it from the i18n `docs.formulas`
 * catalogue (`formulas.length`, 26 entries in both English and
 * Urdu) so the displayed count cannot drift from the published
 * formulas.
 *
 * The target values below are evaluation targets, not measured
 * results; the UI labels them as such (`landing.targetLabel`).
 */
export const CANDIDATE_COMPANY_COUNT = 30;
export const RISK_RULE_COUNT = 8;
export const ADVICE_COUNT = 0;

export const TARGET_QUESTION_COUNT = 50;
export const TARGET_VERIFIER_PERCENT = 95;
export const TARGET_EVIDENCE_PERCENT = 90;
