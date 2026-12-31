/**
 * Display guard for prose that arrives from the backend (summary
 * reasons, explanations, assistant answers). The backend wording is
 * being made plain at the source; this is defence in depth so an
 * internal code or a raw stored decimal can never reach a screen
 * outside the evidence trace, whatever payload arrives.
 *
 * - Metric/rule codes (MET-001, RULE-003) and internal table/field
 *   names are removed.
 * - A decimal with more than two places is rounded to two — the
 *   exact value stays in the evidence trace.
 * - A bare ISO date is left for the caller, which formats dates
 *   through formatIsoDate; dates inside prose keep their digits.
 */
export function plainDisplayText(text: string): string {
  if (!text) return text;
  return text
    .replace(/\b(?:MET|RULE|VAL|FR|RM|AUD|OBS|DERIVED)-\d+(?:\.\d+)?\b/g, "")
    .replace(/\b(?:FYP|IIUI)\b/g, "")
    .replace(/\bfinal[- ]year project\b/gi, "")
    .replace(/\bdecision D\d+\b/gi, "")
    .replace(/\bprice_bars\b/g, "price data")
    .replace(/\bmissing input\b/gi, "missing figure")
    .replace(/\bTODO(?:\([^)]*\))?/g, "")
    .replace(/-?\d+\.\d{3,}/g, (match) => {
      const value = Number(match);
      return Number.isFinite(value) ? value.toFixed(2) : match;
    })
    .replace(/\(\s*\)/g, "")
    .replace(/[^\S\n]{2,}/g, " ")
    .replace(/[^\S\n]+([.,;:])/g, "$1")
    .trim();
}
