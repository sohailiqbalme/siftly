import type { PublicCompanyTrace, PublicStatementItem, PublicTraceMetric } from "../../api/client";
import type { EvidenceTraceDetail } from "../../components/EvidenceDrawer";
import { formatMultiple, formatNumber, formatPercentFraction } from "../../components/formatNumber";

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

export type WithheldCode =
  | "unmatched_period"
  | "incomplete_evidence"
  | "invalid_denominator"
  | "ambiguous_conflict"
  | "period_or_currency_mismatch"
  | "backend_unavailable";

export interface QualifiedTraceOption {
  metric: PublicTraceMetric;
  highlightRowIds: string[];
  signedResult: string;
  movementSign: "positive" | "negative" | "neutral";
  absChangeText: string | null;
  comparisonNote: string | null;
  substitution: string | null;
  withheldCode: WithheldCode | null;
  withheldReason: string | null;
  statusKind: "verified" | "reported_only";
}

export interface HeroTraceScene {
  kind: "verified" | "reported_only" | "educational";
  ticker: string | null;
  companyName: string | null;
  marketCode: string | null;
  filingType: string | null;
  filingDate: string | null;
  fiscalYear: string | null;
  periodEnd: string | null;
  priorPeriodEnd: string | null;
  currency: string | null;
  scaleDivisor: 1 | 1_000_000;
  sourceName: string;
  sourceUrl: string | null;
  filingReference: string | null;
  restatedNote: boolean;
  statementConflict: boolean;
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

const COMPARATIVE_GROWTH_IDS = new Set(["MET-001", "MET-002"]);

const PERCENT_RATIO_IDS = new Set([
  "MET-001",
  "MET-002",
  "MET-003",
  "MET-004",
  "MET-005",
  "MET-006",
  "MET-007",
  "MET-008",
]);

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

/** Only HTTPS URLs on documented official source hosts are linkable. */
export function authorizedSourceUrl(raw: string | null | undefined): string | null {
  if (!raw) return null;
  try {
    const parsed = new URL(raw.trim());
    if (parsed.protocol !== "https:") return null;
    const host = parsed.hostname.toLowerCase();
    return AUTHORIZED_HOSTS.some((domain) => host === domain || host.endsWith(`.${domain}`))
      ? parsed.toString()
      : null;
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

function formatSignedMetric(metric: PublicTraceMetric): {
  signed: string;
  movement: "positive" | "negative" | "neutral";
} {
  if (metric.value === null || !Number.isFinite(metric.value)) {
    return { signed: "—", movement: "neutral" };
  }
  const isSignedMetric = COMPARATIVE_GROWTH_IDS.has(metric.metricId);
  if (metric.unit === "ratio" && PERCENT_RATIO_IDS.has(metric.metricId)) {
    const formatted = formatPercentFraction(metric.value, isSignedMetric);
    const pct = Math.round(metric.value * 1000) / 10;
    const movement = pct > 0 ? "positive" : pct < 0 ? "negative" : "neutral";
    return { signed: formatted, movement };
  }
  if (metric.unit === "percent") {
    const rounded = Math.round(metric.value * 10) / 10;
    const body = `${formatNumber(Math.abs(rounded), 1)}%`;
    const signed = rounded < 0 ? `−${body}` : isSignedMetric && rounded > 0 ? `+${body}` : body;
    const movement = rounded > 0 ? "positive" : rounded < 0 ? "negative" : "neutral";
    return { signed, movement };
  }
  if (metric.unit === "ratio" || metric.unit === "") {
    const formatted = formatMultiple(metric.value);
    const movement =
      metric.direction === "up"
        ? "positive"
        : metric.direction === "down"
          ? "negative"
          : metric.value < 0
            ? "negative"
            : "neutral";
    return { signed: formatted, movement };
  }
  const body = formatNumber(Math.abs(metric.value), 2);
  const signed =
    metric.value < 0 ? `−${body}` : isSignedMetric && metric.value > 0 ? `+${body}` : body;
  const movement =
    metric.direction === "up"
      ? "positive"
      : metric.direction === "down"
        ? "negative"
        : metric.value < 0
          ? "negative"
          : "neutral";
  return { signed, movement };
}

/** Deduplicate statements sharing the same (periodEnd, periodType) cleanly,
 * preferring superseding amendments (/A, supersedesStatementId, higher version,
 * newer filedAt). Rejects unrankable conflicting pairs for the same period. */
function resolveStatements(statements: PublicStatementItem[]): {
  deduped: PublicStatementItem[];
  conflict: boolean;
} {
  const groups = new Map<string, PublicStatementItem[]>();
  for (const stmt of statements) {
    if (!stmt.periodEnd) continue;
    const key = `${stmt.periodEnd}|${stmt.periodType}`;
    groups.set(key, [...(groups.get(key) ?? []), stmt]);
  }

  let conflict = false;
  const winners: PublicStatementItem[] = [];
  const rank = (s: PublicStatementItem): [number, number, number, string] => [
    s.supersedesStatementId ? 1 : 0,
    s.filingType.endsWith("/A") ? 1 : 0,
    s.version ?? 1,
    s.filedAt || "",
  ];
  const compareRank = (a: PublicStatementItem, b: PublicStatementItem): number => {
    const ra = rank(a);
    const rb = rank(b);
    for (let i = 0; i < 3; i += 1) {
      if (ra[i] !== rb[i]) return (rb[i] as number) - (ra[i] as number);
    }
    return String(rb[3]).localeCompare(String(ra[3]));
  };

  for (const list of groups.values()) {
    if (list.length === 1) {
      winners.push(list[0]);
      continue;
    }
    const sorted = [...list].sort(compareRank);
    const first = sorted[0];
    const second = sorted[1];
    // Identical rank with differing numeric facts is ambiguous -> withhold
    if (compareRank(first, second) === 0) {
      const keys = new Set([...Object.keys(first.items), ...Object.keys(second.items)]);
      const differs = [...keys].some((k) => first.items[k] !== second.items[k]);
      if (differs) conflict = true;
    }
    winners.push(first);
  }

  winners.sort((a, b) => b.periodEnd.localeCompare(a.periodEnd));
  return { deduped: winners, conflict };
}

function readInputNumber(inputs: Record<string, string>, keys: string[]): number | null {
  for (const k of keys) {
    if (k in inputs) {
      const parsed = parseFinite(inputs[k]);
      if (parsed !== null) return parsed;
    }
  }
  return null;
}

/** Strict F35 & F36 validation for one metric bound to statement context. */
function evaluateMetricBinding(
  metric: PublicTraceMetric,
  currStmt: PublicStatementItem | null,
  priorStmt: PublicStatementItem | null,
  mismatchedStmt: PublicStatementItem | null,
  statementConflict: boolean,
): { code: WithheldCode; fallbackReason: string } | null {
  if (statementConflict) {
    return {
      code: "ambiguous_conflict",
      fallbackReason: "Ambiguous duplicate filings prevent verification.",
    };
  }

  if (metric.status !== "computed" || metric.value === null || !Number.isFinite(metric.value)) {
    const isDenom = /zero|negative|denominator|base/i.test(metric.reason);
    return {
      code: isDenom ? "invalid_denominator" : "backend_unavailable",
      fallbackReason: metric.reason || "No verified calculation matches this filing period yet.",
    };
  }

  // F35: reject incompatible period types (annual vs quarterly)
  if (currStmt && metric.periodType && metric.periodType !== currStmt.periodType) {
    return {
      code: "period_or_currency_mismatch",
      fallbackReason: `Metric period type (${metric.periodType}) differs from filing (${currStmt.periodType}).`,
    };
  }

  // F36: computed status without provenance, formula, filing ref, or inputs downgrades
  const effectiveSource = (metric.evidence.source || currStmt?.provider || "").trim();
  const effectiveFiling = (currStmt?.filingType || metric.evidence.filingOrField || "").trim();
  const effectiveFormula = metric.evidence.formula.trim();
  const safeInputs = Object.entries(metric.evidence.inputs).filter(
    ([k, v]) => k !== "share_price" && !k.endsWith(".share_price") && String(v).trim() !== "",
  );
  if (!effectiveSource || !effectiveFiling || !effectiveFormula) {
    return {
      code: "incomplete_evidence",
      fallbackReason: "Calculation lacks complete provenance, filing reference, or formula.",
    };
  }

  // Negative/zero denominator rules per docs/04-specs/formulas.md (never abs()-corrected)
  const priorInput = readInputNumber(metric.evidence.inputs, [
    "revenue_prior",
    "rev_t1",
    "prior.revenue",
    "net_income_prior",
    "prior.net_income",
  ]);
  const currInput = readInputNumber(metric.evidence.inputs, [
    "revenue_current",
    "rev_t",
    "current.revenue",
    "net_income_current",
    "current.net_income",
  ]);

  if (COMPARATIVE_GROWTH_IDS.has(metric.metricId)) {
    if (mismatchedStmt && !priorStmt) {
      return {
        code: "period_or_currency_mismatch",
        fallbackReason: `Period types or currencies differ (${currStmt?.periodType}/${currStmt?.currency} vs ${mismatchedStmt.periodType}/${mismatchedStmt.currency}).`,
      };
    }

    const lineKey =
      metric.metricId === "MET-001" ? ["revenue", "net_sales", "sales"] : ["net_income"];
    const stmtCurr = currStmt ? parseFinite(lookupStmtValue(currStmt.items, lineKey)) : null;
    const stmtPrior = priorStmt ? parseFinite(lookupStmtValue(priorStmt.items, lineKey)) : null;

    if (currStmt && !priorStmt && (priorInput === null || currInput === null)) {
      return {
        code: "unmatched_period",
        fallbackReason: "No comparable prior-period statement matches this filing.",
      };
    }

    const resolvedPrior = stmtPrior ?? priorInput;
    const resolvedCurr = stmtCurr ?? currInput;

    if (resolvedPrior === null || resolvedCurr === null) {
      return {
        code: "incomplete_evidence",
        fallbackReason: "Growth calculation lacks matched current and prior inputs.",
      };
    }

    if (resolvedPrior <= 0) {
      return {
        code: "invalid_denominator",
        fallbackReason: "Prior-period base must be positive for growth comparison.",
      };
    }

    // Reject if evidence.inputs conflict with displayed statement lines or computed ratio
    if (
      stmtCurr !== null &&
      currInput !== null &&
      Math.abs(stmtCurr - currInput) > 1e-6 * Math.max(1, Math.abs(stmtCurr))
    ) {
      return {
        code: "ambiguous_conflict",
        fallbackReason: "Current filing line differs from calculation input.",
      };
    }
    if (
      stmtPrior !== null &&
      priorInput !== null &&
      Math.abs(stmtPrior - priorInput) > 1e-6 * Math.max(1, Math.abs(stmtPrior))
    ) {
      return {
        code: "ambiguous_conflict",
        fallbackReason: "Prior filing line differs from calculation input.",
      };
    }

    const expectedRatio = (resolvedCurr - resolvedPrior) / resolvedPrior;
    if (Math.abs(expectedRatio - metric.value) > 0.002) {
      return {
        code: "ambiguous_conflict",
        fallbackReason: "Headline metric disagrees with comparative statement operands.",
      };
    }
  } else {
    // Non-growth ratio metrics must have either matching statement inputs or explicit evidence.inputs
    const equityDenom = readInputNumber(metric.evidence.inputs, [
      "shareholders_equity",
      "equity",
      "average_shareholders_equity",
    ]);
    const revDenom = readInputNumber(metric.evidence.inputs, [
      "revenue",
      "total_revenue",
      "net_sales",
    ]);
    if (metric.metricId === "MET-011" && equityDenom !== null && equityDenom <= 0) {
      return {
        code: "invalid_denominator",
        fallbackReason: "Shareholders' equity denominator must be positive.",
      };
    }
    if (
      ["MET-003", "MET-004", "MET-005"].includes(metric.metricId) &&
      revDenom !== null &&
      revDenom <= 0
    ) {
      return {
        code: "invalid_denominator",
        fallbackReason: "Revenue base must be positive for margin ratios.",
      };
    }
    if (safeInputs.length === 0 && !currStmt) {
      return {
        code: "incomplete_evidence",
        fallbackReason: "Calculation lacks inspectable reported inputs.",
      };
    }
  }

  return null;
}

function buildSubstitution(metric: PublicTraceMetric, signedResult: string): string | null {
  const entries = Object.entries(metric.evidence.inputs).filter(
    ([key, val]) =>
      key !== "share_price" && !key.endsWith(".share_price") && String(val).trim() !== "",
  );
  if (entries.length === 0 || !metric.evidence.formula) return null;
  const paired = entries.map(([k, v]) => `${k.replaceAll("_", " ")} = ${v}`).join("; ");
  return `${paired}  ->  ${signedResult}`;
}

export function formatStatementCell(
  rawNum: number | null,
  rawStr: string | null,
  divisor: 1 | 1_000_000,
): string {
  if (rawNum === null) return rawStr ?? "—";
  if (rawNum === 0) return divisor === 1_000_000 ? "0.0" : "0";
  const scaled = rawNum / divisor;
  const decimals = divisor === 1_000_000 ? 1 : Number.isInteger(scaled) ? 0 : 2;
  const absFormatted = formatNumber(Math.abs(scaled), decimals);
  return scaled < 0 ? `−${absFormatted}` : absFormatted;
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

  const revCurr = parseFinite(inputs.revenue_current ?? inputs.rev_t ?? inputs["current.revenue"]);
  const revPrior = parseFinite(inputs.revenue_prior ?? inputs.rev_t1 ?? inputs["prior.revenue"]);
  if (revCurr !== null || revPrior !== null) {
    rows.push({
      id: "revenue",
      labelKey: "cover.fe06ConceptRows.revenue",
      fallbackLabel: "Net sales",
      priorRaw: inputs.revenue_prior ?? inputs.rev_t1 ?? inputs["prior.revenue"] ?? null,
      currentRaw: inputs.revenue_current ?? inputs.rev_t ?? inputs["current.revenue"] ?? null,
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
): HeroTraceScene {
  if (!trace || (trace.metrics.length === 0 && trace.statements.length === 0)) {
    return {
      kind: "educational",
      ticker: null,
      companyName: null,
      marketCode: null,
      filingType: null,
      filingDate: null,
      fiscalYear: null,
      periodEnd: null,
      priorPeriodEnd: null,
      currency: null,
      scaleDivisor: 1,
      sourceName: "",
      sourceUrl: null,
      filingReference: null,
      restatedNote: false,
      statementConflict: false,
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

  const { deduped: sortedStatements, conflict: statementConflict } = resolveStatements(
    trace.statements,
  );
  const currStmt = sortedStatements[0] ?? null;
  const comparablePrior = currStmt
    ? (sortedStatements.find(
        (s) =>
          s.periodEnd < currStmt.periodEnd &&
          s.periodType === currStmt.periodType &&
          Boolean(s.currency) &&
          s.currency === currStmt.currency,
      ) ?? null)
    : null;
  const mismatchedStmt =
    currStmt && !comparablePrior
      ? (sortedStatements.find((s) => s.periodEnd < currStmt.periodEnd) ?? null)
      : null;

  // Strictly match anchor reporting period (NO fallback to older unmatched periods!)
  const anchorPeriod =
    currStmt?.periodEnd ?? trace.metrics.find((m) => m.status === "computed")?.periodEnd ?? null;
  const matchedMetrics = [...trace.metrics]
    .filter((m) => !anchorPeriod || m.periodEnd === anchorPeriod)
    .sort((a, b) => {
      const ia = METRIC_PRIORITY.indexOf(a.metricId);
      const ib = METRIC_PRIORITY.indexOf(b.metricId);
      return (ia === -1 ? 999 : ia) - (ib === -1 ? 999 : ib);
    });

  const options: QualifiedTraceOption[] = matchedMetrics.map((metric) => {
    const issue = evaluateMetricBinding(
      metric,
      currStmt,
      comparablePrior,
      mismatchedStmt,
      statementConflict,
    );
    const { signed, movement } = formatSignedMetric(metric);
    const absDelta =
      metric.change !== null && Number.isFinite(metric.change)
        ? `${metric.change > 0 ? "+" : ""}${formatStatementCell(
            metric.change,
            null,
            Math.abs(metric.change) >= 1_000_000 ? 1_000_000 : 1,
          )}`
        : null;
    return {
      metric,
      highlightRowIds: rowIdsForMetric(metric),
      signedResult: issue ? "—" : signed,
      movementSign: issue ? "neutral" : movement,
      absChangeText: issue ? null : absDelta,
      comparisonNote: comparablePrior
        ? `${comparablePrior.periodEnd.slice(0, 4)} vs ${currStmt?.periodEnd.slice(0, 4)}`
        : null,
      substitution: issue ? null : buildSubstitution(metric, signed),
      withheldCode: issue?.code ?? null,
      withheldReason: issue?.fallbackReason ?? null,
      statusKind: issue ? "reported_only" : "verified",
    };
  });

  const verifiedOptions = options.filter((opt) => opt.statusKind === "verified");
  // When statements exist for currPeriod without ANY verified metric matching currPeriod -> synthetic unmatched withholding
  const unmatchedOption: QualifiedTraceOption | null =
    currStmt && options.length === 0
      ? {
          metric: {
            metricId: "REPORTED",
            name: currStmt.filingType,
            periodEnd: currStmt.periodEnd,
            periodType: currStmt.periodType,
            status: "insufficient_data",
            value: null,
            previousValue: null,
            change: null,
            direction: null,
            unit: "",
            reason: "",
            evidence: {
              source: currStmt.provider,
              filingOrField: currStmt.filingType,
              formula: "",
              inputs: {},
            },
          },
          highlightRowIds: ["revenue"],
          signedResult: "—",
          movementSign: "neutral",
          absChangeText: null,
          comparisonNote: comparablePrior
            ? `${comparablePrior.periodEnd.slice(0, 4)} vs ${currStmt.periodEnd.slice(0, 4)}`
            : null,
          substitution: null,
          withheldCode: statementConflict ? "ambiguous_conflict" : "unmatched_period",
          withheldReason: statementConflict
            ? "Ambiguous duplicate filings prevent verification."
            : "No verified calculation matches this filing period yet.",
          statusKind: "reported_only",
        }
      : null;

  const pool =
    verifiedOptions.length > 0
      ? verifiedOptions
      : options.length > 0
        ? options
        : unmatchedOption
          ? [unmatchedOption]
          : [];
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
  if (rows.length === 0 && activeOption && matchedMetrics.length > 0) {
    const built = selectRowsFromReport(
      matchedMetrics,
      trace.chartSeries,
      activeOption.metric,
      activeHighlightIds,
    );
    rows = built.rows;
    priorPeriodEnd = built.priorPeriodEnd;
  }

  const allNums = rows
    .flatMap((r) => [r.priorNum, r.currentNum])
    .filter((n): n is number => n !== null);
  const scaleDivisor: 1 | 1_000_000 =
    allNums.length > 0 && allNums.every((n) => n === 0 || Math.abs(n) >= 1_000_000) ? 1_000_000 : 1;

  const filingType = currStmt?.filingType ?? activeOption?.metric.evidence.filingOrField ?? null;
  const periodEnd = currStmt?.periodEnd ?? activeOption?.metric.periodEnd ?? null;
  const filingDate = currStmt?.filedAt ? currStmt.filedAt.slice(0, 10) : null;
  const fiscalYear = periodEnd ? periodEnd.slice(0, 4) : null;
  // Never invent "SEC EDGAR" when source/provider is missing
  const sourceName = currStmt?.provider || activeOption?.metric.evidence.source || "";
  const sourceUrl = authorizedSourceUrl(currStmt?.filingReference);

  return {
    kind: verifiedOptions.length > 0 ? "verified" : "reported_only",
    ticker: trace.ticker,
    companyName: trace.companyName,
    marketCode: trace.marketCode,
    filingType,
    filingDate,
    fiscalYear,
    periodEnd,
    priorPeriodEnd,
    currency: currStmt?.currency ?? null,
    scaleDivisor,
    sourceName,
    sourceUrl,
    filingReference: currStmt?.filingReference ?? null,
    restatedNote: Boolean(currStmt?.supersedesStatementId),
    statementConflict,
    rows,
    options:
      verifiedOptions.length > 1 ? verifiedOptions.slice(0, 3) : activeOption ? [activeOption] : [],
  };
}

export function resolveWithheldText(
  option: QualifiedTraceOption | null,
  t: (key: string) => string,
): string {
  if (!option) return t("cover.fe06GuideCardBody");
  switch (option.withheldCode) {
    case "invalid_denominator":
      return t("cover.fe06ConceptWithheldDenominator");
    case "unmatched_period":
      return t("cover.fe06ConceptWithheldUnmatched");
    case "incomplete_evidence":
      return t("cover.fe06ConceptWithheldIncomplete");
    case "ambiguous_conflict":
      return t("cover.fe06ConceptWithheldConflict");
    case "period_or_currency_mismatch":
      return t("cover.fe06ConceptWithheldPeriodMismatch");
    default:
      return option.withheldReason || t("cover.fe06ConceptWithheldUnmatched");
  }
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
      source: t("cover.fe06ConceptEducationalSource"),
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

  const withheldMsg = activeOption.withheldCode ? resolveWithheldText(activeOption, t) : null;

  return {
    title: `${scene.companyName ?? scene.ticker ?? ""} (${scene.ticker ?? ""}) · ${m.name}`,
    valueText: withheldMsg ? undefined : activeOption.signedResult,
    unitText: withheldMsg ? undefined : m.unit || undefined,
    statusLabel: withheldMsg ? t("cover.fe06ConceptReportedOnly") : t("evidence.outputCalculated"),
    periodEnd: m.periodEnd || scene.periodEnd,
    filingDate: scene.filingDate,
    source: m.evidence.source || scene.sourceName || t("analysis.notAvailable"),
    filingOrField:
      [scene.filingType, scene.filingReference && !scene.sourceUrl ? scene.filingReference : ""]
        .filter(Boolean)
        .join(" · ") ||
      m.evidence.filingOrField ||
      t("analysis.notAvailable"),
    sourceUrl: scene.sourceUrl,
    formula: m.evidence.formula || (focusCalculation ? t("evidence.notAvailable") : null),
    substitution: activeOption.substitution,
    inputs,
    restatedNote: scene.restatedNote ? t("cover.fe06ConceptRestatedNote") : null,
    limitation: withheldMsg ?? t("evidence.defaultLimit"),
  };
}
