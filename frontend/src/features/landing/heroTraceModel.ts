import type { PublicCompanyTrace, PublicStatementItem, PublicTraceMetric } from "../../api/client";
import type { EvidenceTraceDetail } from "../../components/EvidenceDrawer";

export interface StatementTableRow {
  id: string;
  labelKey: string;
  fallbackLabel: string;
  priorRaw: string | null;
  currentRaw: string | null;
  priorNum: number | null;
  currentNum: number | null;
  highlighted: boolean;
}

export interface QualifiedTraceOption {
  metric: PublicTraceMetric;
  highlightRowIds: string[];
  signedResult: string;
  movementSign: "positive" | "negative" | "neutral";
  absChangeText: string | null;
  comparisonNote: string | null;
  substitution: string | null;
  withheldReason: string | null;
  statusKind: "verified" | "reported_only";
}

export interface HeroTraceScene {
  kind: "verified" | "reported_only" | "educational";
  ticker: string | null;
  companyName: string | null;
  marketCode: string | null;
  filingType: string | null;
  fiscalYear: string | null;
  periodEnd: string | null;
  priorPeriodEnd: string | null;
  currency: string | null;
  scaleDivisor: 1 | 1_000_000;
  sourceName: string;
  sourceUrl: string | null;
  filingReference: string | null;
  restatedNote: boolean;
  rows: StatementTableRow[];
  options: QualifiedTraceOption[];
}

const METRIC_PRIORITY = [
  "MET-001",
  "MET-002",
  "MET-003",
  "MET-004",
  "MET-005",
  "MET-011",
  "MET-008",
];

const STATEMENT_ROW_ORDER: {
  key: string;
  aliases: string[];
  labelKey: string;
  fallback: string;
}[] = [
  {
    key: "revenue",
    aliases: ["revenue", "net_sales", "sales"],
    labelKey: "cover.fe06ConceptRows.revenue",
    fallback: "Net sales",
  },
  {
    key: "cost_of_revenue",
    aliases: ["cost_of_revenue", "cost_of_sales", "cogs"],
    labelKey: "cover.fe06ConceptRows.costOfRevenue",
    fallback: "Cost of sales",
  },
  {
    key: "gross_profit",
    aliases: ["gross_profit"],
    labelKey: "cover.fe06ConceptRows.grossProfit",
    fallback: "Gross profit",
  },
  {
    key: "operating_income",
    aliases: ["operating_income", "ebit"],
    labelKey: "cover.fe06ConceptRows.operatingIncome",
    fallback: "Operating income",
  },
  {
    key: "net_income",
    aliases: ["net_income"],
    labelKey: "cover.fe06ConceptRows.netIncome",
    fallback: "Net income",
  },
  {
    key: "total_debt",
    aliases: ["total_debt"],
    labelKey: "cover.fe06ConceptRows.totalDebt",
    fallback: "Total debt",
  },
  {
    key: "shareholders_equity",
    aliases: ["shareholders_equity", "equity"],
    labelKey: "cover.fe06ConceptRows.equity",
    fallback: "Shareholders’ equity",
  },
];

const AUTHORIZED_HOSTS = ["sec.gov", "psx.com.pk", "treasury.gov", "bls.gov", "bea.gov"];

export function authorizedSourceUrl(raw: string | null | undefined): string | null {
  if (!raw) return null;
  try {
    const parsed = new URL(raw.trim());
    if (parsed.protocol !== "https:" && parsed.protocol !== "http:") return null;
    const host = parsed.hostname.toLowerCase();
    const ok = AUTHORIZED_HOSTS.some((domain) => host === domain || host.endsWith(`.${domain}`));
    return ok ? parsed.toString() : null;
  } catch {
    return null;
  }
}

function parseFinite(raw: string | number | null | undefined): number | null {
  if (raw === null || raw === undefined || raw === "") return null;
  const n = typeof raw === "number" ? raw : Number(String(raw).replaceAll(",", ""));
  return Number.isFinite(n) ? n : null;
}

function lookupStmtValue(items: Record<string, string>, aliases: string[]): string | null {
  for (const alias of aliases) {
    const val = items[alias];
    if (val !== undefined && val !== null && val !== "") return String(val);
  }
  return null;
}

function rowIdsForMetric(metric: PublicTraceMetric): string[] {
  const id = metric.metricId;
  if (id === "MET-001") return ["revenue"];
  if (id === "MET-002") return ["net_income"];
  if (id === "MET-003") return ["revenue", "gross_profit"];
  if (id === "MET-004") return ["revenue", "operating_income"];
  if (id === "MET-005") return ["revenue", "net_income"];
  if (id === "MET-011") return ["total_debt", "shareholders_equity"];
  const inputKeys = Object.keys(metric.evidence.inputs).map((k) => k.toLowerCase());
  const matched = STATEMENT_ROW_ORDER.filter((spec) =>
    spec.aliases.some((alias) => inputKeys.some((k) => k.includes(alias))),
  ).map((spec) => spec.key);
  return matched.length > 0 ? matched : ["revenue"];
}

function formatSignedMetric(
  metric: PublicTraceMetric,
  locale: string,
): {
  signed: string;
  movement: "positive" | "negative" | "neutral";
} {
  if (metric.value === null) return { signed: "—", movement: "neutral" };
  const isPercentRatio =
    metric.unit === "ratio" &&
    [
      "MET-001",
      "MET-002",
      "MET-003",
      "MET-004",
      "MET-005",
      "MET-006",
      "MET-007",
      "MET-008",
    ].includes(metric.metricId);
  const isSignedMetric = ["MET-001", "MET-002"].includes(metric.metricId);
  const nf = new Intl.NumberFormat(locale === "ur" ? "ur-PK" : "en-US", {
    minimumFractionDigits: isPercentRatio ? 1 : 2,
    maximumFractionDigits: isPercentRatio ? 1 : 2,
  });

  if (isPercentRatio) {
    const pct = metric.value * 100;
    const prefix = pct > 0 && isSignedMetric ? "+" : pct < 0 ? "−" : "";
    const movement = pct > 0 ? "positive" : pct < 0 ? "negative" : "neutral";
    return { signed: `${prefix}${nf.format(Math.abs(pct))}%`, movement };
  }
  const prefix = metric.value > 0 && isSignedMetric ? "+" : metric.value < 0 ? "−" : "";
  const unitSuffix = metric.unit === "percent" ? "%" : metric.unit === "ratio" ? "×" : "";
  const movement =
    metric.direction === "up"
      ? "positive"
      : metric.direction === "down"
        ? "negative"
        : metric.value < 0
          ? "negative"
          : "neutral";
  return { signed: `${prefix}${nf.format(Math.abs(metric.value))}${unitSuffix}`, movement };
}

function detectZeroDenominator(metric: PublicTraceMetric): boolean {
  const inputs = metric.evidence.inputs;
  const priorRaw =
    inputs.revenue_prior ??
    inputs.rev_t1 ??
    inputs.prior ??
    inputs.net_income_prior ??
    inputs.equity;
  const priorVal = parseFinite(priorRaw);
  return priorVal !== null && priorVal === 0;
}

function buildSubstitution(metric: PublicTraceMetric, signedResult: string): string | null {
  const entries = Object.entries(metric.evidence.inputs).filter(
    ([key]) => key !== "share_price" && !key.endsWith(".share_price"),
  );
  if (entries.length === 0 || !metric.evidence.formula) return null;
  const paired = entries.map(([k, v]) => `${k.replaceAll("_", " ")} = ${v}`).join("; ");
  return `${paired}  ->  ${signedResult}`;
}

export function formatStatementCell(
  rawNum: number | null,
  rawStr: string | null,
  divisor: 1 | 1_000_000,
  locale: string,
): string {
  if (rawNum === null) return rawStr ?? "—";
  const scaled = rawNum / divisor;
  const nf = new Intl.NumberFormat(locale === "ur" ? "ur-PK" : "en-US", {
    minimumFractionDigits: divisor === 1_000_000 ? 1 : Number.isInteger(scaled) ? 0 : 2,
    maximumFractionDigits: divisor === 1_000_000 ? 1 : 2,
  });
  const sign = scaled < 0 ? "−" : "";
  return `${sign}${nf.format(Math.abs(scaled))}`;
}

function selectRowsFromStatements(
  priorStmt: PublicStatementItem | null,
  currStmt: PublicStatementItem,
  activeRowIds: string[],
): StatementTableRow[] {
  const rows: StatementTableRow[] = [];
  for (const spec of STATEMENT_ROW_ORDER) {
    const currRaw = lookupStmtValue(currStmt.items, spec.aliases);
    const priorRaw = priorStmt ? lookupStmtValue(priorStmt.items, spec.aliases) : null;
    if (currRaw === null && priorRaw === null) continue;
    rows.push({
      id: spec.key,
      labelKey: spec.labelKey,
      fallbackLabel: spec.fallback,
      priorRaw,
      currentRaw: currRaw,
      priorNum: parseFinite(priorRaw),
      currentNum: parseFinite(currRaw),
      highlighted: activeRowIds.includes(spec.key),
    });
    if (rows.length >= 5) break;
  }
  return rows;
}

function selectRowsFromReport(
  metrics: PublicTraceMetric[],
  chartSeries: PublicCompanyTrace["chartSeries"],
  activeMetric: PublicTraceMetric,
  activeRowIds: string[],
): { rows: StatementTableRow[]; priorPeriodEnd: string | null } {
  const rows: StatementTableRow[] = [];
  let priorPeriodEnd: string | null = null;
  const inputs = activeMetric.evidence.inputs;

  // Build rows strictly from verified report inputs & metrics (no invented numbers)
  const revCurr = parseFinite(inputs.revenue_current ?? inputs.rev_t);
  const revPrior = parseFinite(inputs.revenue_prior ?? inputs.rev_t1);
  if (revCurr !== null || revPrior !== null) {
    rows.push({
      id: "revenue",
      labelKey: "cover.fe06ConceptRows.revenue",
      fallbackLabel: "Net sales",
      priorRaw: inputs.revenue_prior ?? inputs.rev_t1 ?? null,
      currentRaw: inputs.revenue_current ?? inputs.rev_t ?? null,
      priorNum: revPrior,
      currentNum: revCurr,
      highlighted: activeRowIds.includes("revenue"),
    });
  }

  const debtCurr = parseFinite(inputs.total_debt ?? inputs.debt);
  const eqCurr = parseFinite(inputs.shareholders_equity ?? inputs.equity);
  if (debtCurr !== null) {
    rows.push({
      id: "total_debt",
      labelKey: "cover.fe06ConceptRows.totalDebt",
      fallbackLabel: "Total debt",
      priorRaw: null,
      currentRaw: inputs.total_debt ?? inputs.debt ?? null,
      priorNum: null,
      currentNum: debtCurr,
      highlighted: activeRowIds.includes("total_debt"),
    });
  }
  if (eqCurr !== null) {
    rows.push({
      id: "shareholders_equity",
      labelKey: "cover.fe06ConceptRows.equity",
      fallbackLabel: "Shareholders’ equity",
      priorRaw: null,
      currentRaw: inputs.shareholders_equity ?? inputs.equity ?? null,
      priorNum: null,
      currentNum: eqCurr,
      highlighted: activeRowIds.includes("shareholders_equity"),
    });
  }

  // Fill remaining excerpt rows up to 4 from real computed metrics or chart series
  for (const m of metrics) {
    if (rows.length >= 4) break;
    if (m.status !== "computed" || m.value === null) continue;
    if (rows.some((r) => r.id === m.metricId)) continue;
    const series = chartSeries.find((s) => s.metricId === m.metricId);
    const prevVal =
      m.previousValue ??
      (series && series.values.length >= 2 ? series.values[series.values.length - 2] : null);
    if (!priorPeriodEnd && series && series.periods.length >= 2) {
      priorPeriodEnd = series.periods[series.periods.length - 2] ?? null;
    }
    const rowId = rowIdsForMetric(m)[0];
    if (rows.some((r) => r.id === rowId || r.id === m.metricId)) continue;
    rows.push({
      id: m.metricId,
      labelKey: "",
      fallbackLabel: m.name,
      priorRaw: prevVal !== null ? String(prevVal) : null,
      currentRaw: String(m.value),
      priorNum: prevVal,
      currentNum: m.value,
      highlighted: activeMetric.metricId === m.metricId,
    });
  }

  return { rows, priorPeriodEnd };
}

export function buildHeroTraceScene(
  trace: PublicCompanyTrace | null,
  selectedMetricId: string | null,
  locale: string,
): HeroTraceScene {
  if (!trace || (trace.metrics.length === 0 && trace.statements.length === 0)) {
    return {
      kind: "educational",
      ticker: trace?.ticker ?? null,
      companyName: trace?.companyName ?? null,
      marketCode: trace?.marketCode ?? null,
      filingType: null,
      fiscalYear: null,
      periodEnd: null,
      priorPeriodEnd: null,
      currency: null,
      scaleDivisor: 1,
      sourceName: "SEC EDGAR",
      sourceUrl: null,
      filingReference: null,
      restatedNote: false,
      rows: [
        {
          id: "revenue",
          labelKey: "cover.fe06ConceptNetSales",
          fallbackLabel: "Net sales",
          priorRaw: null,
          currentRaw: null,
          priorNum: null,
          currentNum: null,
          highlighted: true,
        },
        {
          id: "operating_income",
          labelKey: "cover.fe06ConceptOperatingIncome",
          fallbackLabel: "Operating income",
          priorRaw: null,
          currentRaw: null,
          priorNum: null,
          currentNum: null,
          highlighted: false,
        },
        {
          id: "net_income",
          labelKey: "cover.fe06ConceptNetIncome",
          fallbackLabel: "Net income",
          priorRaw: null,
          currentRaw: null,
          priorNum: null,
          currentNum: null,
          highlighted: false,
        },
        {
          id: "source",
          labelKey: "cover.fe06ConceptSourceRow",
          fallbackLabel: "Source",
          priorRaw: null,
          currentRaw: null,
          priorNum: null,
          currentNum: null,
          highlighted: false,
        },
      ],
      options: [],
    };
  }

  const sortedStatements = [...trace.statements].sort((a, b) =>
    b.periodEnd.localeCompare(a.periodEnd),
  );
  const currStmt = sortedStatements[0] ?? null;
  const comparablePrior = currStmt
    ? (sortedStatements.find(
        (s, idx) =>
          idx > 0 && s.periodType === currStmt.periodType && s.currency === currStmt.currency,
      ) ?? null)
    : null;
  const mismatchedPrior =
    currStmt && !comparablePrior && sortedStatements.length > 1 ? sortedStatements[1] : null;

  // Bind metrics strictly to the same issuer/period as primary report/statement
  const anchorPeriod =
    currStmt?.periodEnd ?? trace.metrics.find((m) => m.status === "computed")?.periodEnd ?? null;
  const orderedMetrics = [...trace.metrics]
    .filter(
      (m) =>
        !anchorPeriod ||
        m.periodEnd === anchorPeriod ||
        trace.metrics.every((x) => x.periodEnd !== anchorPeriod),
    )
    .sort((a, b) => {
      const ia = METRIC_PRIORITY.indexOf(a.metricId);
      const ib = METRIC_PRIORITY.indexOf(b.metricId);
      return (ia === -1 ? 999 : ia) - (ib === -1 ? 999 : ib);
    });

  const options: QualifiedTraceOption[] = orderedMetrics.map((metric) => {
    const zeroDenom = detectZeroDenominator(metric);
    const { signed, movement } = formatSignedMetric(metric, locale);
    const withheld = zeroDenom
      ? "Zero denominator prevents percentage calculation."
      : metric.status !== "computed" || metric.value === null
        ? metric.reason || "Comparison withheld: insufficient comparable periods."
        : mismatchedPrior
          ? `Period types or currencies differ (${currStmt?.periodType}/${currStmt?.currency} vs ${mismatchedPrior.periodType}/${mismatchedPrior.currency}).`
          : null;
    const absDelta =
      metric.change !== null && Math.abs(metric.change) >= 1
        ? formatStatementCell(
            metric.change,
            null,
            Math.abs(metric.change) >= 1_000_000 ? 1_000_000 : 1,
            locale,
          )
        : null;
    return {
      metric,
      highlightRowIds: rowIdsForMetric(metric),
      signedResult: withheld ? "—" : signed,
      movementSign: withheld ? "neutral" : movement,
      absChangeText: withheld ? null : absDelta,
      comparisonNote: comparablePrior
        ? `${comparablePrior.periodEnd.slice(0, 4)} vs ${currStmt?.periodEnd.slice(0, 4)}`
        : null,
      substitution: withheld ? null : buildSubstitution(metric, signed),
      withheldReason: withheld,
      statusKind: withheld ? "reported_only" : "verified",
    };
  });

  const computedOptions = options.filter((opt) => opt.statusKind === "verified");
  const pool = computedOptions.length > 0 ? computedOptions : options;
  const activeOption =
    pool.find((opt) => opt.metric.metricId === selectedMetricId) ?? pool[0] ?? null;

  const activeHighlightIds = activeOption
    ? [...activeOption.highlightRowIds, activeOption.metric.metricId]
    : ["revenue"];

  let rows: StatementTableRow[] = [];
  let priorPeriodEnd: string | null = comparablePrior?.periodEnd ?? null;

  if (currStmt) {
    rows = selectRowsFromStatements(comparablePrior, currStmt, activeHighlightIds);
  }
  if (rows.length === 0 && activeOption) {
    const built = selectRowsFromReport(
      orderedMetrics,
      trace.chartSeries,
      activeOption.metric,
      activeHighlightIds,
    );
    rows = built.rows;
    priorPeriodEnd = built.priorPeriodEnd;
  }

  // Fallback educational rows if filing metadata existed with zero line items
  const allNums = rows
    .flatMap((r) => [r.priorNum, r.currentNum])
    .filter((n): n is number => n !== null);
  const scaleDivisor: 1 | 1_000_000 =
    allNums.length > 0 && allNums.every((n) => n === 0 || Math.abs(n) >= 1_000_000) ? 1_000_000 : 1;

  const filingType = currStmt?.filingType ?? activeOption?.metric.evidence.filingOrField ?? null;
  const periodEnd = currStmt?.periodEnd ?? activeOption?.metric.periodEnd ?? null;
  const fiscalYear = periodEnd ? periodEnd.slice(0, 4) : null;
  const sourceName = currStmt?.provider || activeOption?.metric.evidence.source || "SEC EDGAR";
  const sourceUrl = authorizedSourceUrl(currStmt?.filingReference);

  return {
    kind: computedOptions.length > 0 ? "verified" : "reported_only",
    ticker: trace.ticker,
    companyName: trace.companyName,
    marketCode: trace.marketCode,
    filingType,
    fiscalYear,
    periodEnd,
    priorPeriodEnd,
    currency: currStmt?.currency ?? null,
    scaleDivisor,
    sourceName,
    sourceUrl,
    filingReference: currStmt?.filingReference ?? null,
    restatedNote: Boolean(currStmt?.supersedesStatementId),
    rows,
    options:
      computedOptions.length > 1 ? computedOptions.slice(0, 3) : activeOption ? [activeOption] : [],
  };
}

export function buildInspectorDetail(
  scene: HeroTraceScene,
  activeOption: QualifiedTraceOption | null,
  focusCalculation: boolean,
  t: (key: string, vars?: Record<string, string>) => string,
): EvidenceTraceDetail {
  if (scene.kind === "educational" || !activeOption) {
    return {
      title: t("cover.fe06ConceptEducationalTitle"),
      statusLabel: t("cover.fe06ConceptEducationalBadge"),
      source: scene.sourceName,
      filingOrField: t("cover.fe06Checklist1"),
      formula: "inputs -> validated reporting period -> deterministic metric -> evidence",
      inputs: {
        reporting_period: t("cover.fe06ConceptReportingPeriod"),
        statement_line: t("cover.fe06ConceptNetSales"),
        units_and_basis: t("cover.fe06Checklist3"),
      },
      limitation: t("cover.fe06ConceptEducationalBody"),
    };
  }

  const m = activeOption.metric;
  const inputs: Record<string, string> = { ...m.evidence.inputs };
  if (scene.ticker) inputs.issuer = `${scene.companyName ?? scene.ticker} (${scene.ticker})`;
  if (scene.currency && scene.scaleDivisor === 1_000_000) {
    inputs.reported_units = `${scene.currency} (exact filing amounts; excerpt shown in millions)`;
  }

  return {
    title: `${scene.companyName ?? scene.ticker ?? ""} (${scene.ticker ?? ""}) · ${m.name}`,
    valueText: activeOption.withheldReason ? undefined : activeOption.signedResult,
    unitText: activeOption.withheldReason ? undefined : m.unit || undefined,
    statusLabel: activeOption.withheldReason
      ? t("cover.fe06ConceptReportedOnly")
      : t("evidence.outputCalculated"),
    periodEnd: m.periodEnd || scene.periodEnd,
    source: m.evidence.source || scene.sourceName,
    filingOrField:
      [scene.filingType, scene.filingReference && !scene.sourceUrl ? scene.filingReference : ""]
        .filter(Boolean)
        .join(" · ") || m.evidence.filingOrField,
    sourceUrl: scene.sourceUrl,
    formula: m.evidence.formula || (focusCalculation ? "See filing inputs" : null),
    substitution: activeOption.substitution,
    inputs,
    restatedNote: scene.restatedNote ? t("cover.fe06ConceptRestatedNote") : null,
    limitation: activeOption.withheldReason ?? t("evidence.defaultLimit"),
  };
}
