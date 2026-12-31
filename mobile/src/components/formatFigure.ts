import type { TFunction } from "i18next";
import { normalizeLanguage } from "@siftly/i18n";
import { formatIsoDate } from "@siftly/shared";

/**
 * Non-expert figure formatting for mobile (mirrors the web standard).
 *
 * The backend stores exact decimal strings (e.g. "0.677933",
 * "19335000000"); those belong only in the evidence/detail view.
 * Everywhere else a figure reads the way a person would say it:
 * a fraction becomes a percent ("67.8%"), a multiple becomes "1.22×",
 * a money amount becomes compact ("$19.3 billion"), the Piotroski
 * score becomes "8 of 9", and growth keeps its sign ("+115.9%").
 *
 * Currency always comes from the data (`unit`): a currency code in
 * the payload is used as-is, and when the payload carries no
 * currency the amount is shown with no currency at all — USD is
 * never silently assumed. Unknown metrics fail safe to a rounded
 * plain number, never the raw stored decimal.
 */

export type FigureKind = "percent" | "times" | "currency" | "score9" | "score" | "number";

interface CatalogueEntry {
  slug: string;
  kind: FigureKind;
  /** Growth figures always carry a sign, so direction is unmissable. */
  signed?: boolean;
}

/**
 * The 26 published formulas (config/metrics.yaml order) and how each
 * one reads. `ratio` units in the payload are fractions of one, so
 * they read as percents; `x` units read as multiples.
 */
const CATALOGUE: Record<string, CatalogueEntry> = {
  "MET-001": { slug: "revenue_growth", kind: "percent", signed: true },
  "MET-002": { slug: "net_income_growth", kind: "percent", signed: true },
  "MET-003": { slug: "gross_margin", kind: "percent" },
  "MET-004": { slug: "operating_margin", kind: "percent" },
  "MET-005": { slug: "net_margin", kind: "percent" },
  "MET-006": { slug: "return_on_equity", kind: "percent" },
  "MET-007": { slug: "return_on_assets", kind: "percent" },
  "MET-008": { slug: "return_on_invested_capital", kind: "percent" },
  "MET-009": { slug: "current_ratio", kind: "times" },
  "MET-010": { slug: "quick_ratio", kind: "times" },
  "MET-011": { slug: "debt_to_equity", kind: "times" },
  "MET-012": { slug: "debt_to_assets", kind: "percent" },
  "MET-013": { slug: "interest_coverage", kind: "times" },
  "MET-014": { slug: "operating_cash_flow", kind: "currency" },
  "MET-015": { slug: "free_cash_flow", kind: "currency" },
  "MET-016": { slug: "free_cash_flow_margin", kind: "percent" },
  "MET-017": { slug: "asset_turnover", kind: "times" },
  "MET-018": { slug: "inventory_turnover", kind: "times" },
  "MET-019": { slug: "receivables_turnover", kind: "times" },
  "MET-020": { slug: "price_to_earnings", kind: "times" },
  "MET-021": { slug: "price_to_book", kind: "times" },
  "MET-022": { slug: "ev_ebitda", kind: "times" },
  "MET-023": { slug: "dividend_yield", kind: "percent" },
  "MET-024": { slug: "piotroski_f_score", kind: "score9" },
  "MET-025": { slug: "altman_z_score", kind: "score" },
  "MET-026": { slug: "sloan_accrual_ratio", kind: "percent" },
};

const BY_SLUG: Record<string, CatalogueEntry> = Object.fromEntries(
  Object.values(CATALOGUE).map((entry) => [entry.slug, entry]),
);

/** Plain catalogue names, for turning MET/RULE codes in backend text
 * into words a reader recognises. Names match config/metrics.yaml. */
export const METRIC_NAMES: Record<string, string> = {
  "MET-001": "Revenue growth",
  "MET-002": "Net income growth",
  "MET-003": "Gross margin",
  "MET-004": "Operating margin",
  "MET-005": "Net margin",
  "MET-006": "Return on equity (ROE)",
  "MET-007": "Return on assets (ROA)",
  "MET-008": "Return on invested capital (ROIC)",
  "MET-009": "Current ratio",
  "MET-010": "Quick ratio",
  "MET-011": "Debt-to-equity",
  "MET-012": "Debt-to-assets",
  "MET-013": "Interest coverage",
  "MET-014": "Operating cash flow",
  "MET-015": "Free cash flow (FCF)",
  "MET-016": "Free cash flow margin",
  "MET-017": "Asset turnover",
  "MET-018": "Inventory turnover",
  "MET-019": "Receivables turnover",
  "MET-020": "Price-to-earnings (P/E)",
  "MET-021": "Price-to-book (P/B)",
  "MET-022": "EV/EBITDA",
  "MET-023": "Dividend yield",
  "MET-024": "Piotroski F-Score",
  "MET-025": "Altman Z-Score",
  "MET-026": "Sloan accrual ratio",
};

export const RULE_NAMES: Record<string, string> = {
  "RULE-001": "Liquidity risk",
  "RULE-002": "Profitability risk",
  "RULE-003": "Leverage risk",
  "RULE-004": "Free cash flow risk",
  "RULE-005": "Margin pressure",
  "RULE-006": "Divergence — profit up, cash down",
  "RULE-007": "Divergence — sales up, cash down",
  "RULE-008": "Data quality",
};

/** Catalogue slug for a metric id ("MET-003" or "gross_margin"), used
 * to look up the plain-words meaning in the i18n formula catalogue. */
export function metricSlug(metricId: string | null | undefined): string | null {
  if (!metricId) return null;
  return CATALOGUE[metricId]?.slug ?? (BY_SLUG[metricId] ? metricId : null);
}

function parseValue(value: string | number | null | undefined): number | null {
  if (value === null || value === undefined || value === "") return null;
  const parsed = typeof value === "number" ? value : Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function localeFor(language: string | undefined): string {
  return normalizeLanguage(language) === "ur" ? "ur-PK" : "en-US";
}

/** Wrap a Latin figure run in bidi isolates inside Urdu text so the
 * sign, digits and unit stay in reading order (RTL correctness). */
function isolate(text: string, language: string | undefined): string {
  return normalizeLanguage(language) === "ur" ? `\u2066${text}\u2069` : text;
}

function trimZeros(text: string): string {
  return text.includes(".") ? text.replace(/\.?0+$/, "") : text;
}

function formatPercent(value: number, signed: boolean, language: string | undefined): string {
  const percent = value * 100;
  // One decimal place normally; two for very small percents so a real
  // figure never rounds away to "0.0%".
  const digits = percent !== 0 && Math.abs(percent) < 1 ? 2 : 1;
  const body = new Intl.NumberFormat(localeFor(language), {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(Math.abs(percent));
  const sign = percent < 0 ? "-" : signed && percent > 0 ? "+" : "";
  return isolate(`${sign}${body}%`, language);
}

function formatTimes(value: number, language: string | undefined): string {
  const body = trimZeros(
    new Intl.NumberFormat(localeFor(language), {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(value),
  );
  return isolate(`${body}×`, language);
}

/** Scale-word key under figures.currencyScale in the i18n bundles. */
export type CurrencyScale = "thousand" | "million" | "billion" | "trillion";

const COMPACT_STEPS: { limit: number; scale: CurrencyScale }[] = [
  { limit: 1e12, scale: "trillion" },
  { limit: 1e9, scale: "billion" },
  { limit: 1e6, scale: "million" },
  { limit: 1e3, scale: "thousand" },
];

function currencySymbol(currency: string, language: string | undefined): string | null {
  if (!/^[A-Za-z]{3}$/.test(currency)) return null;
  try {
    const parts = new Intl.NumberFormat(localeFor(language), {
      style: "currency",
      currency: currency.toUpperCase(),
    }).formatToParts(0);
    return parts.find((part) => part.type === "currency")?.value ?? currency.toUpperCase();
  } catch {
    return currency.toUpperCase();
  }
}

// Urdu scale words, the figures.currencyScale values — one scale
// system on every platform. Intl compact in ur-PK would switch to
// lakh/crore (15 لاکھ for 1.5 million), so Urdu never goes through
// Intl compact here; the manual steps below are the only road.
const URDU_SCALE_WORDS: Record<CurrencyScale, string> = {
  thousand: "ہزار",
  million: "ملین",
  billion: "ارب",
  trillion: "کھرب",
};

/**
 * Compact money: 19335000000 with unit "USD" reads "≈ $19.3 billion";
 * with no currency in the data it reads "≈ 19.3 billion" — the
 * currency is never guessed. Urdu reads the same steps with
 * ہزار/ملین/ارب/کھرب, matching backend and web.
 */
export function formatCompactCurrency(
  value: string | number | null | undefined,
  currency: string | null | undefined,
  language?: string,
  /** Localised scale word (figures.currencyScale.*); defaults to the
   * figures.currencyScale word for the language. */
  scaleWord?: (scale: CurrencyScale) => string,
): string | null {
  const parsed = parseValue(value);
  if (parsed === null) return null;
  const sign = parsed < 0 ? "-" : "";
  const abs = Math.abs(parsed);
  const symbol = currency ? currencySymbol(currency, language) : null;

  const wordFor = (scale: CurrencyScale): string =>
    scaleWord
      ? scaleWord(scale)
      : normalizeLanguage(language) === "ur"
        ? URDU_SCALE_WORDS[scale]
        : scale;

  let stepIndex = COMPACT_STEPS.findIndex((candidate) => abs >= candidate.limit);
  const step = stepIndex >= 0 ? COMPACT_STEPS[stepIndex] : undefined;
  if (!step) {
    const body = new Intl.NumberFormat(localeFor(language), {
      minimumFractionDigits: abs % 1 === 0 ? 0 : 2,
      maximumFractionDigits: 2,
    }).format(abs);
    return isolate(`${sign}${symbol ?? ""}${body}`, language);
  }
  let scaledValue = Math.round((abs / step.limit) * 10) / 10;
  if (scaledValue >= 1000 && stepIndex > 0) {
    stepIndex -= 1;
    scaledValue = Math.round((abs / COMPACT_STEPS[stepIndex].limit) * 10) / 10;
  }
  const scaled = trimZeros(
    new Intl.NumberFormat("en-US", {
      minimumFractionDigits: 1,
      maximumFractionDigits: 1,
    }).format(scaledValue),
  );
  return isolate(
    `${abs >= 10_000 ? "≈ " : ""}${sign}${symbol ?? ""}${scaled} ${wordFor(COMPACT_STEPS[stepIndex].scale)}`,
    language,
  );
}

function kindFor(metricId: string, unit: string): CatalogueEntry {
  const known = CATALOGUE[metricId] ?? BY_SLUG[metricId];
  if (known) return known;
  const normalized = unit.trim().toLowerCase();
  if (normalized === "ratio" || normalized === "percent" || normalized === "%") {
    return { slug: metricId, kind: "percent" };
  }
  if (normalized === "x" || normalized === "times") return { slug: metricId, kind: "times" };
  if (normalized === "points") return { slug: metricId, kind: "score" };
  if (/^[a-z]{3}$/.test(normalized)) return { slug: metricId, kind: "currency" };
  return { slug: metricId, kind: "number" };
}

export interface FigureInput {
  metricId: string;
  value: string | number | null | undefined;
  /** Unit/currency exactly as the payload carries it (may be ""). */
  unit?: string | null;
  language?: string;
  /** Localised "8 of 9" wording (figures.scoreOf); falls back to "8 / 9". */
  scoreOf?: (value: number, max: number) => string;
  /** Localised scale word (figures.currencyScale.*) for compact money. */
  scaleWord?: (scale: CurrencyScale) => string;
}

/**
 * Format one metric value for a non-expert reader. Returns null when
 * there is no usable value, so callers show "Not available" instead
 * of a guessed or raw figure.
 */
export function formatMetricValue({
  metricId,
  value,
  unit,
  language,
  scoreOf,
  scaleWord,
}: FigureInput): string | null {
  const parsed = parseValue(value);
  if (parsed === null) return null;
  const entry = kindFor(metricId, unit ?? "");
  switch (entry.kind) {
    case "percent":
      // A payload unit of "percent" already carries percent points
      // (4.32 means 4.32%); a "ratio" unit carries a fraction.
      return (unit ?? "").trim().toLowerCase() === "percent" && !CATALOGUE[metricId]
        ? formatPercent(parsed / 100, Boolean(entry.signed), language)
        : formatPercent(parsed, Boolean(entry.signed), language);
    case "times":
      return formatTimes(parsed, language);
    case "currency":
      return formatCompactCurrency(parsed, unit ?? "", language, scaleWord);
    case "score9": {
      const score = Math.round(parsed);
      return isolate(scoreOf ? scoreOf(score, 9) : `${score} / 9`, language);
    }
    case "score":
      return isolate(
        trimZeros(
          new Intl.NumberFormat(localeFor(language), {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2,
          }).format(parsed),
        ),
        language,
      );
    default:
      return isolate(
        new Intl.NumberFormat(localeFor(language), { maximumFractionDigits: 2 }).format(parsed),
        language,
      );
  }
}

/**
 * Macro indicators arrive already in percent points ("4.321" with
 * unit "percent" means 4.321%). Reads "4.32%"; the caller appends
 * the translated unit only when this returns `appendUnit: true`
 * (percentage points / percent a year carry their own words).
 */
export function formatMacroValue(
  value: string | number | null | undefined,
  unit: string,
  language?: string,
): { text: string; appendUnit: boolean } | null {
  const parsed = parseValue(value);
  if (parsed === null) return null;
  const normalized =
    unit === "%" ? "percent" : unit === "pp" ? "percentage_points" : unit.trim().toLowerCase();
  const body = new Intl.NumberFormat(localeFor(language), {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(parsed);
  if (normalized === "percent") {
    return { text: isolate(`${body}%`, language), appendUnit: false };
  }
  return { text: isolate(body, language), appendUnit: true };
}

/** Grouped exact number for the evidence/detail view only. */
export function formatExactNumber(
  value: string | number | null | undefined,
  language?: string,
): string | null {
  if (value === null || value === undefined || value === "") return null;
  const parsed = parseValue(value);
  if (parsed === null) return String(value);
  const text = String(value).trim();
  const decimals = text.includes(".")
    ? (text.split(".")[1]?.replace(/[^0-9]/g, "").length ?? 0)
    : 0;
  return isolate(
    new Intl.NumberFormat(localeFor(language), {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    }).format(parsed),
    language,
  );
}

/**
 * Localised replacement wording for plainBackendText, from the
 * figures.plainText.* i18n keys (see plainTextLabels). Every field is
 * optional; an omitted field keeps the English wording (the
 * figures.plainText EN values). Metric/rule names substituted for
 * codes are still the English catalogue names — that remainder is
 * recorded in D90.
 */
/** Build the labels from the figures.plainText i18n keys. Call sites
 * pass `plainTextLabels(t)` so replacement wording follows the screen
 * language instead of staying English inside Urdu prose. */
export function plainTextLabels(
  // i18next 27's TFunction is no longer assignable to a plain
  // (key, options?) => string signature, so accept it by name; the
  // plain signature stays for simple stubs in tests.
  t: TFunction | ((key: string, options?: Record<string, string>) => string),
): PlainTextLabels {
  return {
    priceData: t("figures.plainText.priceData"),
    missingFigure: t("figures.plainText.missingFigure"),
    missingFigureField: (field) => t("figures.plainText.missingFigureField", { field }),
    thisFigure: t("figures.plainText.thisFigure"),
    thisCheck: t("figures.plainText.thisCheck"),
    sharePrice: t("figures.plainText.sharePrice"),
  };
}

export interface PlainTextLabels {
  priceData?: string;
  missingFigure?: string;
  /** Receives the spaced field name, e.g. "missing figure (share price)". */
  missingFigureField?: (field: string) => string;
  thisFigure?: string;
  thisCheck?: string;
  sharePrice?: string;
}

/**
 * Make backend free text (reasons, summary lines, explanations) safe
 * to show a non-expert: MET/RULE codes become plain names, TODO and
 * supervisor asides are dropped, snake_case internals become spaced
 * words, and stored decimals are rounded to two places. Plain
 * sentences pass through unchanged. This is defence in depth — the
 * backend wording is being rewritten separately — so mobile never
 * re-dumps a raw metric wall even from an older payload.
 */
export function plainBackendText(
  text: string | null | undefined,
  labels?: PlainTextLabels,
): string {
  if (!text) return "";
  let out = text;
  // Drop TODO asides: "(TODO(supervisor))", "TODO(supervisor): ..." clauses.
  out = out.replace(/\(\s*TODO[^)]*\)/gi, "");
  out = out.replace(/\bTODO(?:\([^)]*\))?\s*:[^.;]*/gi, "");
  out = out.replace(/\bTODO(?:\([^)]*\))?\b/gi, "");
  // "missing input 'inventory' for MET-010" -> "missing figure for Quick ratio"
  out = out.replace(/missing input\s+'([^']+)'/gi, (_match, field: string) => {
    const spaced = field.replace(/_/g, " ");
    return labels?.missingFigureField
      ? labels.missingFigureField(spaced)
      : `missing figure (${spaced})`;
  });
  // Codes become plain names; an unknown code is dropped, not shown.
  out = out.replace(
    /\bMET-\d{3}\b/g,
    (code) => METRIC_NAMES[code] ?? labels?.thisFigure ?? "this figure",
  );
  out = out.replace(
    /\bRULE-\d{3}\b/g,
    (code) => RULE_NAMES[code] ?? labels?.thisCheck ?? "this check",
  );
  out = out.replace(/\b(?:FR|RM|AUD|VAL|OBS|DERIVED)-\d+(?:\.\d+)?\b/g, "");
  out = out.replace(/\b(?:FYP|IIUI)\b/g, "");
  out = out.replace(/\bfinal[- ]year project\b/gi, "");
  // Internal decision references ("(decision D69)") are not reader text.
  out = out.replace(/\(\s*decision\s+D\d+\s*\)/gi, "");
  out = out.replace(/\bdecision\s+D\d+\b/gi, "");
  const internalPhrases: [RegExp, string][] = [
    [/\bprice_bars?\b/gi, labels?.priceData ?? "price data"],
    [/\bmissing input\b/gi, labels?.missingFigure ?? "missing figure"],
    [/\bshare_price\b/gi, labels?.sharePrice ?? "share price"],
  ];
  for (const [pattern, replacement] of internalPhrases) {
    out = out.replace(pattern, replacement);
  }
  // Remaining snake_case internals read as spaced words.
  out = out.replace(/\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b/g, (token) => token.replace(/_/g, " "));
  // Stored decimals (more than two places) round to two; large whole
  // numbers gain grouping. Percent context is not guessed here.
  out = out.replace(/-?\d+\.\d{3,}/g, (raw) => {
    const parsed = Number(raw);
    return Number.isFinite(parsed) ? trimZeros(parsed.toFixed(2)) : raw;
  });
  out = out.replace(/\b\d{7,}\b/g, (raw) => new Intl.NumberFormat("en-US").format(Number(raw)));
  // Tidy punctuation left behind by dropped asides.
  out = out
    .replace(/^[,.;:]\s*/, "")
    .replace(/\s+([,.;:])/g, "$1")
    .replace(/\(\s*\)/g, "")
    .replace(/\s{2,}/g, " ")
    .trim();
  return out;
}

/** Plain label for an evidence input name ("gross_profit" -> "Gross profit",
 * "threshold:min_current_ratio" -> "Threshold: min current ratio"). */
export function plainFieldName(name: string): string {
  const spaced = name
    .replace(/_/g, " ")
    .replace(/\s*:\s*/g, ": ")
    .trim();
  return spaced.charAt(0).toUpperCase() + spaced.slice(1);
}

const PROVIDER_NAMES: Record<string, string> = {
  twelve_data: "Twelve Data",
  massive: "Massive",
  polygon: "Massive",
  tiingo: "Tiingo",
  sec_edgar: "SEC EDGAR",
  edgar: "SEC EDGAR",
};

/** Plain display for an evidence input value: known provider ids get
 * their public name, numbers keep their exact value with grouping. */
export function plainFieldValue(value: string, language?: string): string {
  const provider = PROVIDER_NAMES[value.trim().toLowerCase()];
  if (provider) return provider;
  return formatExactNumber(value, language) ?? value;
}

/**
 * Plain display for an internal figure id ("metric:MET-001:2025-12-31"
 * -> "Revenue growth · 31 Dec 2025", "finding:RULE-001" -> "Liquidity
 * risk"). The id itself stays in API calls only, never on screen.
 */
export function plainFigureId(
  figureId: string,
  language?: string,
  labels?: PlainTextLabels,
): string {
  const parts = figureId.split(":");
  if (parts[0] === "metric" && parts[1]) {
    const name = METRIC_NAMES[parts[1]] ?? plainFieldName(parts[1]);
    return parts[2] ? `${name} · ${formatIsoDate(parts[2], language)}` : name;
  }
  if (parts[0] === "finding" && parts[1]) {
    return RULE_NAMES[parts[1]] ?? plainFieldName(parts[1]);
  }
  return plainBackendText(figureId.replace(/:/g, " "), labels);
}

const GUIDE_KEYS: Record<string, string> = {
  revenue_growth: "revenueGrowth",
  net_income_growth: "netIncomeGrowth",
  gross_margin: "grossMargin",
  operating_margin: "operatingMargin",
  net_margin: "netMargin",
  return_on_equity: "returnOnEquity",
  return_on_assets: "returnOnAssets",
  return_on_invested_capital: "returnOnInvestedCapital",
  current_ratio: "currentRatio",
  quick_ratio: "quickRatio",
  debt_to_equity: "debtToEquity",
  debt_to_assets: "debtToAssets",
  interest_coverage: "interestCoverage",
  operating_cash_flow: "operatingCashFlow",
  free_cash_flow: "freeCashFlow",
  free_cash_flow_margin: "freeCashFlowMargin",
  asset_turnover: "assetTurnover",
  inventory_turnover: "inventoryTurnover",
  receivables_turnover: "receivablesTurnover",
  price_to_earnings: "priceToEarnings",
  price_to_book: "priceToBook",
  ev_ebitda: "evToEbitda",
  dividend_yield: "dividendYield",
  piotroski_f_score: "piotroskiScore",
  altman_z_score: "altmanScore",
  sloan_accrual_ratio: "sloanAccrual",
};

/** i18n key under figures.metrics for a metric id, or null outside
 * the catalogue. The guide carries plain name, meaning and
 * how-to-read in English and Urdu. */
export function metricGuideKey(metricId: string | null | undefined): string | null {
  const slug = metricSlug(metricId);
  return slug ? (GUIDE_KEYS[slug] ?? null) : null;
}
