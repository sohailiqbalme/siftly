import { normalizeLanguage } from "@siftly/i18n";

/**
 * The one number-formatting layer for every web screen.
 *
 * Backend values are stored as exact decimals (a margin as the fraction
 * 0.677933, cash flow as the full amount 12800000000). Screens never
 * render those raw: they call this layer, which rounds for reading —
 * percent to one decimal, multiples to two, money compact with its
 * scale word — and marks compact money with ≈ so rounding is never
 * silent. Exact values live only inside the evidence receipt.
 *
 * Digits stay Latin (en-US grouping) in both languages so a figure
 * reads the same in English and Urdu; scale words and currency names
 * follow the screen language. Currency always comes from the data
 * (the metric unit / price payload), never an assumed USD: with no
 * currency in the data the amount is shown plainly with no symbol.
 */

export type FigureKind =
  | "percent" // stored fraction 0.677933 -> 67.8%
  | "signedPercent" // stored fraction, sign always shown: +17.8% / −62.8%
  | "multiple" // 1.224843 -> 1.22×
  | "currency" // full amount -> ≈ $12.8 billion (currency from data)
  | "score" // 8.000000 of 9 -> 8 of 9 (label supplied by caller i18n)
  | "plain" // 2.391234 -> 2.39
  | "count"; // 1234 -> 1,234

export interface FigureFormatOptions {
  language?: string;
  /** ISO currency code from the data, e.g. "USD". Absent = no symbol. */
  currency?: string;
  /** For kind "score": the top of the scale, e.g. 9. */
  maxScore?: number;
  /** i18n wording for scores, supplied by the caller so text stays in
   * the bundles. */
  scoreLabel?: (value: string, max: string) => string;
}

const oneDecimal = new Intl.NumberFormat("en-US", {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
});
const twoDecimals = new Intl.NumberFormat("en-US", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});
const grouped = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });

/** A plain number with fixed decimals, e.g. a score of 2.39. */
export function formatNumber(value: number, decimals = 1): string {
  if (!Number.isFinite(value)) return "—";
  if (decimals === 1) return oneDecimal.format(value);
  if (decimals === 2) return twoDecimals.format(value);
  if (decimals === 0) return grouped.format(value);
  return new Intl.NumberFormat("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value);
}

/** Stored fraction as a percent: 0.677933 -> "67.8%". */
export function formatPercentFraction(value: number, signed = false): string {
  if (!Number.isFinite(value)) return "—";
  const pct = value * 100;
  // A tiny negative that rounds to zero must not read "−0.0%".
  const rounded = Math.round(pct * 10) / 10;
  const body = `${oneDecimal.format(Math.abs(rounded))}%`;
  if (rounded < 0) return `−${body}`;
  if (signed && rounded > 0) return `+${body}`;
  return body;
}

/** A ratio/multiple: 1.224843 -> "1.22×". */
export function formatMultiple(value: number): string {
  if (!Number.isFinite(value)) return "—";
  return `${twoDecimals.format(value)}×`;
}

function currencySymbol(currency: string): string {
  try {
    const parts = new Intl.NumberFormat("en-US", {
      style: "currency",
      currency,
      maximumFractionDigits: 0,
    }).formatToParts(1);
    return parts.find((part) => part.type === "currency")?.value ?? currency;
  } catch {
    return currency;
  }
}

function currencyName(currency: string, language: string | undefined): string {
  try {
    const locale = normalizeLanguage(language) === "ur" ? "ur-PK" : "en-US";
    return new Intl.DisplayNames([locale], { type: "currency" }).of(currency) ?? currency;
  } catch {
    return currency;
  }
}

// One scale system on every platform (backend/mobile words):
// thousand/million/billion/trillion, Urdu ہزار/ملین/ارب/کھرب — the
// figures.currencyScale values. Intl compact in ur-PK would switch to
// lakh/crore (15 لاکھ for 1.5 million), so the steps are manual here,
// exactly as in the backend plain formatter and mobile.
const COMPACT_STEPS: { limit: number; en: string; ur: string }[] = [
  { limit: 1e12, en: "trillion", ur: "کھرب" },
  { limit: 1e9, en: "billion", ur: "ارب" },
  { limit: 1e6, en: "million", ur: "ملین" },
  { limit: 1e3, en: "thousand", ur: "ہزار" },
];

/**
 * A full money amount in compact reading form: 12800000000 USD ->
 * "≈ $12.8 billion" in English, "≈ 12.8 ارب امریکی ڈالر" in Urdu.
 * Amounts under 10,000 keep two decimals and no ≈ (nothing material
 * is rounded away). No currency in the data -> plain compact number
 * with no symbol and no guessed currency.
 */
export function formatCompactCurrency(
  value: number,
  currency: string | undefined,
  language?: string,
): string {
  if (!Number.isFinite(value)) return "—";
  const urdu = normalizeLanguage(language) === "ur";
  const abs = Math.abs(value);
  if (abs < 10000) {
    const body = twoDecimals.format(value);
    if (!currency) return body;
    return urdu
      ? `${body} ${currencyName(currency, language)}`
      : `${currencySymbol(currency)}${body}`;
  }
  let stepIndex = COMPACT_STEPS.findIndex((step) => abs >= step.limit);
  if (stepIndex < 0) stepIndex = COMPACT_STEPS.length - 1;
  let scaled = Math.round((abs / COMPACT_STEPS[stepIndex].limit) * 10) / 10;
  if (scaled >= 1000 && stepIndex > 0) {
    stepIndex -= 1;
    scaled = Math.round((abs / COMPACT_STEPS[stepIndex].limit) * 10) / 10;
  }
  const step = COMPACT_STEPS[stepIndex];
  const amount = oneDecimal.format(scaled).replace(/\.0$/, "");
  const compact = `${amount} ${urdu ? step.ur : step.en}`;
  const sign = value < 0 ? "-" : "";
  if (!currency) return `≈ ${sign}${compact}`;
  return urdu
    ? `≈ ${sign}${compact} ${currencyName(currency, language)}`
    : `≈ ${sign}${currencySymbol(currency)}${compact}`;
}

/** Format one figure by kind. The single entry point screens should use. */
export function formatFigure(
  value: number,
  kind: FigureKind,
  options: FigureFormatOptions = {},
): string {
  switch (kind) {
    case "percent":
      return formatPercentFraction(value);
    case "signedPercent":
      return formatPercentFraction(value, true);
    case "multiple":
      return formatMultiple(value);
    case "currency":
      return formatCompactCurrency(value, options.currency, options.language);
    case "score": {
      const shown = formatNumber(value, Number.isInteger(value) ? 0 : 1);
      if (options.maxScore === undefined) return shown;
      const max = formatNumber(options.maxScore, 0);
      return options.scoreLabel ? options.scoreLabel(shown, max) : `${shown} / ${max}`;
    }
    case "count":
      return formatNumber(value, 0);
    case "plain":
      return formatNumber(value, 2);
  }
}

/**
 * A macro value that already arrives in percent units (4.25 means
 * 4.25%, not a fraction): at most two decimals, rounded never
 * truncated, so 4.250000 reads "4.3" only when it truly rounds there
 * at one decimal — two decimals are kept when they carry meaning.
 */
export function formatMacroValue(value: number): string {
  if (!Number.isFinite(value)) return "—";
  const rounded = Math.round(value * 100) / 100;
  return Number.isInteger(Math.round(rounded * 10)) &&
    Math.abs(rounded * 10 - Math.round(rounded * 10)) < 1e-9
    ? oneDecimal.format(rounded)
    : twoDecimals.format(rounded);
}
