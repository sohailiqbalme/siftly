import type { WorkspaceSurface } from "./surfaces";

/** Typed field schema for workspace surfaces. The registry names fields;
 * this module decides what each field means: its input kind, numeric
 * constraints, select options, whether it is required for a given task,
 * and how it validates. Blank is never coerced to zero. */

export type FieldKind =
  | "decimal"
  | "currency"
  | "percent"
  | "quantity"
  | "date"
  | "email"
  | "text"
  | "textarea"
  | "select"
  | "search";

export interface FieldSchema {
  kind: FieldKind;
  /** Select option values; labels live under workspace.options.<value>. */
  options?: string[];
  min?: number;
  max?: number;
  step?: string;
  maxLength?: number;
  /** Sensitive values never ride in the URL. */
  sensitive?: boolean;
}

const SELECT_OPTIONS: Record<string, string[]> = {
  market: ["allMarkets", "pakistan", "unitedStates"],
  sector: ["banks", "energy", "cement", "technology", "pharmaceuticals", "textiles", "otherSector"],
  status: ["anyStatus", "openStatus", "pendingStatus", "closedStatus"],
  sort: ["sortName", "sortDate", "sortChange", "sortValue"],
  view: ["list", "table", "graph", "map"],
  period: ["week", "month", "quarter", "year", "allPeriods"],
  horizon: ["week", "month", "quarter", "year", "allPeriods"],
  range: ["week", "month", "quarter", "year", "allPeriods"],
  frequency: ["instant", "daily", "weekly", "monthly"],
  channel: ["emailChannel", "inAppChannel"],
  currency: ["pkr", "usd"],
  classification: ["eligible", "notEligible", "unknownClass"],
  role: ["operatorRole", "memberRole", "viewerRole"],
  severity: ["infoSeverity", "warningSeverity", "errorSeverity"],
  universe: ["allMarkets", "pakistan", "unitedStates"],
  history: ["oneYear", "threeYears", "fiveYears", "tenYears"],
  stage: ["receivedStage", "processingStage", "readyStage", "failedStage"],
  topic: ["accountTopic", "researchTopic", "billingTopic", "otherTopic"],
  event: ["anyEvent", "earningsEvent", "dividendEvent", "filingEvent", "holidayEvent"],
  type: ["anyType", "recordType", "updateType", "alertType"],
  risk: ["lowRisk", "mediumRisk", "highRisk"],
  exposure: ["lowRisk", "mediumRisk", "highRisk"],
};

const KIND_BY_FIELD: Record<string, FieldKind> = {
  minimum: "decimal",
  maximum: "decimal",
  value: "decimal",
  cost: "currency",
  yield: "percent",
  ownership: "percent",
  usage: "percent",
  quantity: "quantity",
  date: "date",
  expiry: "date",
  email: "email",
  message: "textarea",
  note: "textarea",
  summary: "textarea",
  question: "textarea",
  search: "search",
};

export function fieldSchema(field: string): FieldSchema {
  if (SELECT_OPTIONS[field]) return { kind: "select", options: SELECT_OPTIONS[field] };
  const kind = KIND_BY_FIELD[field] ?? "text";
  switch (kind) {
    case "quantity":
      return { kind, min: 0, step: "1", maxLength: 12 };
    case "percent":
      return { kind, min: 0, max: 100, step: "any", maxLength: 12 };
    case "currency":
      return { kind, min: 0, step: "any", maxLength: 16 };
    case "decimal":
      // Thresholds and scenario values may legitimately be negative.
      return { kind, step: "any", maxLength: 16 };
    case "email":
      return { kind, maxLength: 254, sensitive: true };
    case "textarea":
      return { kind, maxLength: 4000, sensitive: true };
    case "search":
      return { kind, maxLength: 120 };
    case "date":
      return { kind };
    default:
      return { kind, maxLength: 200 };
  }
}

/** Fields shown as ordinary inputs. Screener surfaces replace the old
 * metric/minimum/maximum/sector fields with the rule editor; the
 * recovery surface is driven by its connection widget plus a note. */
export function visibleFields(surface: WorkspaceSurface): string[] {
  if (surface.slug === "offline-recovery") return ["note"];
  if (surface.slug === "screener" || surface.slug === "advanced-screener") return [];
  return surface.fields.filter((f) => f !== "rule" && f !== "metric");
}

/** Required fields per task. Filter/browse surfaces require nothing:
 * leaving every choice blank is a valid review. Compose/save/invite
 * tasks require the fields that define the thing being composed. */
const REQUIRED_BY_SLUG: Record<string, string[]> = {
  "contact-support": ["email", "message"],
  "broker-partnership": ["organization", "email", "message"],
  "research-summary": ["title", "summary"],
  "document-chat": ["question"],
  transactions: ["company", "quantity"],
  portfolio: ["portfolio"],
  notes: ["title", "note"],
  bookmarks: ["title"],
  alerts: ["alert", "event"],
  "saved-screens": ["name"],
  "saved-comparisons": ["name"],
  "report-builder": ["company"],
  "organization-management": ["organization", "member", "role"],
  "developer-credentials": ["name"],
  "notification-settings": ["channel"],
};

export function isRequired(surface: WorkspaceSurface, field: string): boolean {
  return (REQUIRED_BY_SLUG[surface.slug] ?? []).includes(field);
}

/** Conditional requirement: a delivery channel needs a frequency, and
 * an alert event needs a frequency. Returns the i18n error key. */
export function conditionalError(
  surface: WorkspaceSurface,
  field: string,
  values: Record<string, string>,
): string | null {
  if (field !== "frequency") return null;
  if (surface.slug === "notification-settings" && values.channel && !values.frequency) {
    return "workspace.errors.frequencyNeeded";
  }
  if (surface.slug === "alerts" && values.event && !values.frequency) {
    return "workspace.errors.frequencyNeeded";
  }
  return null;
}

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const NUMBER_RE = /^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$/;

/** Validate one field. Returns an i18n error key or null. `today` is
 * injectable so expiry checks are testable. */
export function validateField(
  surface: WorkspaceSurface,
  field: string,
  raw: string,
  values: Record<string, string>,
  today: Date = new Date(),
): string | null {
  const schema = fieldSchema(field);
  const value = raw.trim();
  if (!value) {
    if (isRequired(surface, field)) return "workspace.errors.requiredField";
    return conditionalError(surface, field, values);
  }
  if (schema.maxLength && value.length > schema.maxLength) return "workspace.errors.tooLong";
  switch (schema.kind) {
    case "email":
      return EMAIL_RE.test(value) ? null : "workspace.errors.invalidEmail";
    case "date": {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return "workspace.errors.invalidDate";
      const parsed = new Date(`${value}T00:00:00`);
      // Reject rollover dates such as 2026-02-31, which Date would
      // silently turn into 3 March.
      const [year, month, day] = value.split("-").map(Number);
      if (
        Number.isNaN(parsed.getTime()) ||
        parsed.getFullYear() !== year ||
        parsed.getMonth() + 1 !== month ||
        parsed.getDate() !== day
      ) {
        return "workspace.errors.invalidDate";
      }
      if (field === "expiry") {
        const start = new Date(today.getFullYear(), today.getMonth(), today.getDate());
        if (parsed < start) return "workspace.errors.expiryPast";
      }
      return null;
    }
    case "quantity": {
      if (!NUMBER_RE.test(value) || !Number.isFinite(Number(value))) {
        return "workspace.errors.invalidNumber";
      }
      if (!Number.isInteger(Number(value))) return "workspace.errors.integerOnly";
      if (Number(value) < 0) return "workspace.errors.negativeNotAllowed";
      return null;
    }
    case "percent": {
      if (!NUMBER_RE.test(value) || !Number.isFinite(Number(value))) {
        return "workspace.errors.invalidNumber";
      }
      const n = Number(value);
      if (n < 0 || n > 100) return "workspace.errors.percentRange";
      return null;
    }
    case "currency": {
      if (!NUMBER_RE.test(value) || !Number.isFinite(Number(value))) {
        return "workspace.errors.invalidNumber";
      }
      if (Number(value) < 0) return "workspace.errors.negativeNotAllowed";
      return null;
    }
    case "decimal": {
      if (!NUMBER_RE.test(value) || !Number.isFinite(Number(value))) {
        return "workspace.errors.invalidNumber";
      }
      return null;
    }
    case "select":
      return schema.options?.includes(value) ? null : "workspace.errors.invalidChoice";
    default:
      return null;
  }
}

/** Cross-field checks that belong to a named field for display. */
export function validateForm(
  surface: WorkspaceSurface,
  values: Record<string, string>,
): Record<string, string> {
  const errors: Record<string, string> = {};
  for (const field of visibleFields(surface)) {
    const error = validateField(surface, field, values[field] ?? "", values);
    if (error) errors[field] = error;
  }
  const min = values.minimum?.trim();
  const max = values.maximum?.trim();
  if (min && max && Number.isFinite(Number(min)) && Number.isFinite(Number(max))) {
    if (Number(min) > Number(max) && !errors.maximum) {
      errors.maximum = "workspace.invalidRange";
    }
  }
  return errors;
}

/* ------------------------------------------------------------------ */
/* Screener rules                                                      */
/* ------------------------------------------------------------------ */

export type RuleOperator = "gt" | "gte" | "lt" | "lte" | "between" | "equals";
export type Combinator = "and" | "or";

export interface ScreenerRule {
  id: string;
  metric: string;
  operator: RuleOperator;
  value: string;
  valueTo: string;
}

/** Documented measures a rule can use. Percent measures carry a % unit,
 * ratios a plain multiple, sector is a category. */
export const SCREENER_METRICS: { id: string; unit: "percent" | "ratio" | "sector" }[] = [
  { id: "revenueGrowth", unit: "percent" },
  { id: "netMargin", unit: "percent" },
  { id: "currentRatio", unit: "ratio" },
  { id: "debtEquity", unit: "ratio" },
  { id: "roe", unit: "percent" },
  { id: "dividendYield", unit: "percent" },
  { id: "sector", unit: "sector" },
];

export const SECTOR_VALUES = SELECT_OPTIONS.sector;

export function metricUnit(metric: string): "percent" | "ratio" | "sector" {
  return SCREENER_METRICS.find((m) => m.id === metric)?.unit ?? "ratio";
}

export function operatorsFor(metric: string): RuleOperator[] {
  return metricUnit(metric) === "sector" ? ["equals"] : ["gt", "gte", "lt", "lte", "between"];
}

let ruleCounter = 0;
export function newRule(metric = "revenueGrowth"): ScreenerRule {
  ruleCounter += 1;
  const id =
    typeof crypto !== "undefined" && "randomUUID" in crypto
      ? crypto.randomUUID()
      : `rule-${ruleCounter}`;
  return {
    id,
    metric,
    operator: metricUnit(metric) === "sector" ? "equals" : "gt",
    value: "",
    valueTo: "",
  };
}

/** Per-rule errors keyed by rule id. Contradictions are only errors
 * inside an AND group; mutually exclusive OR alternatives are legal. */
export function validateRules(
  rules: ScreenerRule[],
  combinator: Combinator,
): Record<string, string> {
  const errors: Record<string, string> = {};
  for (const rule of rules) {
    if (metricUnit(rule.metric) === "sector") {
      if (!rule.value) errors[rule.id] = "workspace.ruleErrors.missingValue";
      else if (!SECTOR_VALUES.includes(rule.value)) {
        errors[rule.id] = "workspace.errors.invalidChoice";
      }
      continue;
    }
    const check = (raw: string): string | null => {
      if (!raw.trim()) return "workspace.ruleErrors.missingValue";
      if (!NUMBER_RE.test(raw.trim()) || !Number.isFinite(Number(raw))) {
        return "workspace.errors.invalidNumber";
      }
      return null;
    };
    const first = check(rule.value);
    if (first) {
      errors[rule.id] = first;
      continue;
    }
    if (rule.operator === "between") {
      const second = check(rule.valueTo);
      if (second) errors[rule.id] = second;
      else if (Number(rule.value) > Number(rule.valueTo)) {
        errors[rule.id] = "workspace.ruleErrors.invertedBetween";
      }
    }
  }
  if (combinator === "and" && Object.keys(errors).length === 0) {
    // Intersect the allowed interval per metric; an empty intersection
    // (e.g. ROE > 10 and ROE < 5) can never match anything.
    const bounds = new Map<
      string,
      { lo: number; loStrict: boolean; hi: number; hiStrict: boolean }
    >();
    for (const rule of rules) {
      if (metricUnit(rule.metric) === "sector") continue;
      const b = bounds.get(rule.metric) ?? {
        lo: -Infinity,
        loStrict: false,
        hi: Infinity,
        hiStrict: false,
      };
      const v = Number(rule.value);
      const raiseLo = (n: number, strict: boolean) => {
        if (n > b.lo || (n === b.lo && strict)) {
          b.lo = n;
          b.loStrict = strict;
        }
      };
      const lowerHi = (n: number, strict: boolean) => {
        if (n < b.hi || (n === b.hi && strict)) {
          b.hi = n;
          b.hiStrict = strict;
        }
      };
      if (rule.operator === "gt") raiseLo(v, true);
      else if (rule.operator === "gte") raiseLo(v, false);
      else if (rule.operator === "lt") lowerHi(v, true);
      else if (rule.operator === "lte") lowerHi(v, false);
      else if (rule.operator === "between") {
        raiseLo(v, false);
        lowerHi(Number(rule.valueTo), false);
      }
      bounds.set(rule.metric, b);
      if (b.lo > b.hi || (b.lo === b.hi && (b.loStrict || b.hiStrict))) {
        errors[rule.id] = "workspace.ruleErrors.contradiction";
      }
    }
    // Two different sectors under AND can never both hold either.
    const sectors = rules.filter((r) => metricUnit(r.metric) === "sector");
    const distinct = new Set(sectors.map((r) => r.value));
    if (distinct.size > 1) {
      for (const rule of sectors.slice(1)) {
        if (rule.value !== sectors[0].value) {
          errors[rule.id] = "workspace.ruleErrors.contradiction";
        }
      }
    }
  }
  return errors;
}

/** Compact, non-sensitive URL encoding of screener criteria. */
export function encodeRules(rules: ScreenerRule[], combinator: Combinator): string {
  const body = rules.map((r) => [r.metric, r.operator, r.value, r.valueTo].join(":")).join(";");
  return `${combinator}|${body}`;
}

export function decodeRules(raw: string): { rules: ScreenerRule[]; combinator: Combinator } | null {
  const [combinator, body] = raw.split("|", 2);
  if (combinator !== "and" && combinator !== "or") return null;
  if (!body) return { rules: [], combinator };
  const rules: ScreenerRule[] = [];
  for (const part of body.split(";")) {
    const [metric, operator, value = "", valueTo = ""] = part.split(":");
    if (!SCREENER_METRICS.some((m) => m.id === metric)) return null;
    if (!operatorsFor(metric).includes(operator as RuleOperator)) return null;
    // A hand-edited link must not restore values the editor could not
    // have produced: blank anything that is not a valid operand.
    const validOperand = (raw: string) =>
      metricUnit(metric) === "sector"
        ? SECTOR_VALUES.includes(raw)
          ? raw
          : ""
        : raw === "" || (NUMBER_RE.test(raw) && Number.isFinite(Number(raw)))
          ? raw
          : "";
    rules.push({
      ...newRule(metric),
      operator: operator as RuleOperator,
      value: validOperand(value),
      valueTo: validOperand(valueTo),
    });
  }
  return { rules, combinator };
}
