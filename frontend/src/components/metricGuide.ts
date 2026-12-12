import { formatFigure, type FigureKind } from "./formatNumber";

/**
 * How each registered metric is read on screen: its display kind
 * (percent / multiple / money / score), the i18n slug carrying its
 * plain name, one-line meaning and how-to-read line
 * (figures.metrics.<slug> in both bundles), and its scale top where
 * one exists. Definitions follow the FR-21 formula catalogue
 * (docs/04-specs/formulas.md); this table only decides presentation.
 *
 * Metric ids are internal keys for matching backend rows. They are
 * never rendered outside the evidence receipt.
 */

interface MetricDisplay {
  slug: string;
  kind: FigureKind;
  maxScore?: number;
}

const METRIC_DISPLAY: Record<string, MetricDisplay> = {
  "MET-001": { slug: "revenueGrowth", kind: "signedPercent" },
  "MET-002": { slug: "netIncomeGrowth", kind: "signedPercent" },
  "MET-003": { slug: "grossMargin", kind: "percent" },
  "MET-004": { slug: "operatingMargin", kind: "percent" },
  "MET-005": { slug: "netMargin", kind: "percent" },
  "MET-006": { slug: "returnOnEquity", kind: "percent" },
  "MET-007": { slug: "returnOnAssets", kind: "percent" },
  "MET-008": { slug: "returnOnInvestedCapital", kind: "percent" },
  "MET-009": { slug: "currentRatio", kind: "multiple" },
  "MET-010": { slug: "quickRatio", kind: "multiple" },
  "MET-011": { slug: "debtToEquity", kind: "multiple" },
  // Catalogue example reads debt-to-assets as a percent (26.7%) even
  // though the stored unit code is "x"; the value is a fraction.
  "MET-012": { slug: "debtToAssets", kind: "percent" },
  "MET-013": { slug: "interestCoverage", kind: "multiple" },
  "MET-014": { slug: "operatingCashFlow", kind: "currency" },
  "MET-015": { slug: "freeCashFlow", kind: "currency" },
  "MET-016": { slug: "freeCashFlowMargin", kind: "percent" },
  "MET-017": { slug: "assetTurnover", kind: "multiple" },
  "MET-018": { slug: "inventoryTurnover", kind: "multiple" },
  "MET-019": { slug: "receivablesTurnover", kind: "multiple" },
  "MET-020": { slug: "priceToEarnings", kind: "multiple" },
  "MET-021": { slug: "priceToBook", kind: "multiple" },
  "MET-022": { slug: "evToEbitda", kind: "multiple" },
  "MET-023": { slug: "dividendYield", kind: "percent" },
  "MET-024": { slug: "piotroskiScore", kind: "score", maxScore: 9 },
  "MET-025": { slug: "altmanScore", kind: "plain" },
  "MET-026": { slug: "sloanAccrual", kind: "signedPercent" },
};

/** i18n slug for a metric id, or null for an unregistered id. */
export function metricSlug(metricId: string): string | null {
  return METRIC_DISPLAY[metricId]?.slug ?? null;
}

/**
 * Display kind for a metric. Registered metrics use the catalogue
 * kind; anything else falls back to its stored unit code, and an
 * unknown unit reads as a plain two-decimal number — never raw.
 */
export function metricKind(metricId: string, unit: string): FigureKind {
  const registered = METRIC_DISPLAY[metricId];
  if (registered) return registered.kind;
  if (unit === "ratio") return "percent";
  if (unit === "x") return "multiple";
  if (unit === "points") return "plain";
  if (/^[A-Z]{3}$/.test(unit)) return "currency";
  return "plain";
}

/** Currency code carried by the data (the unit), or undefined. */
export function metricCurrency(unit: string): string | undefined {
  return /^[A-Z]{3}$/.test(unit) ? unit : undefined;
}

export interface MetricFormatContext {
  language?: string;
  scoreLabel?: (value: string, max: string) => string;
}

/** Format a metric value for reading, by catalogue kind + data unit. */
export function formatMetricValue(
  metricId: string,
  value: number,
  unit: string,
  context: MetricFormatContext = {},
): string {
  return formatFigure(value, metricKind(metricId, unit), {
    language: context.language,
    currency: metricCurrency(unit),
    maxScore: METRIC_DISPLAY[metricId]?.maxScore,
    scoreLabel: context.scoreLabel,
  });
}
