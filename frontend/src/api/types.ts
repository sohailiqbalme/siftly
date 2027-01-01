/**
 * Response shapes for the v3 frontend API contract (brief, section 9,
 * adapted to the real backend). The one client (`client.ts`) returns these
 * shapes from the real backend; a figure whose value is null is "Not
 * available" — never a guessed number.
 */

/** One figure with its source chip: source name + filing date. */
export interface Figure {
  value: number | null;
  /** e.g. "10-K · filed 2025-11-03". */
  source: string;
  /** ISO date the filing was made, e.g. "2025-11-03". Null when the
   * backend gives no filing date — never an invented date. */
  filedDate: string | null;
  /** Full evidence trace for the drawer, when the backend cited it. */
  evidence?: FigureEvidence;
}

export interface CompanyListItem {
  ticker: string;
  name: string;
  sector: string;
}

export interface AreaScores {
  value: Figure;
  quality: Figure;
  growth: Figure;
}

export interface FairValue {
  cautious: number;
  base: number;
  optimistic: number;
  /** Current market price the pin sits on. */
  currentPrice: number;
  /** Assumptions in plain words, e.g. discount rate, growth, margin. */
  assumptions: string[];
}

export interface AnalystCounts {
  strongBuy: number;
  buy: number;
  hold: number;
  sell: number;
  strongSell: number;
}

export type FactKind =
  "provider_fact" | "derived" | "project_rule" | "user_assumption" | "explanation";

export interface FigureEvidence {
  source: string;
  filingOrField: string;
  formula: string;
  inputs: Record<string, string>;
  /** RM-08: reported fact vs derived vs rule vs assumption vs explanation. */
  factKind?: FactKind | null;
  /** Verified source link, or empty with a plain reason (never guessed). */
  sourceUrl?: string;
  linkStatus?: string;
  linkReason?: string;
}

export interface ComputedMetric {
  metricId: string;
  name: string;
  periodEnd: string;
  status: "computed" | "not_applicable" | "insufficient_data";
  value: number | null;
  unit: string;
  reason: string;
  evidence: FigureEvidence;
}

/** Distance of one figure to its configured limit (T10A). A distance
 * exists only where a limit is actually set; otherwise the status says
 * so plainly and every distance field is null. */
export interface ThresholdDistanceItem {
  metricId: string | null;
  thresholdKey: string;
  limitKind: "minimum" | "maximum" | "periods_in_a_row" | "none";
  valueKind: "multiple" | "percent" | "periods";
  status:
    | "distance_available"
    | "limit_not_set"
    | "figure_not_available"
    | "not_enough_periods"
    | "no_limit_for_this_check";
  value: number | null;
  threshold: number | null;
  difference: number | null;
  percentOfLimit: number | null;
  direction: "above_limit" | "below_limit" | "at_limit" | null;
}

export interface RiskFindingItem {
  findingId: string;
  ruleId: string;
  name: string;
  periodEnd: string;
  label: "risk_finding" | "neutral_observation";
  triggered: boolean;
  reason: string;
  affectedPeriods: string[];
  evidence: FigureEvidence;
  thresholdDistances: ThresholdDistanceItem[];
}

export interface DataQualitySummary {
  status: "available" | "not_available";
  provenanceComplete: boolean;
  gapsCount: number;
  reason: string;
}

export interface ChartSeriesItem {
  metricId: string;
  name: string;
  unit: string;
  periods: string[];
  values: (number | null)[];
}

export interface CompanyDetail extends CompanyListItem {
  companyId?: string;
  reportId?: string;
  price: Figure;
  marketCap: Figure;
  pe: Figure;
  epsGrowth1y: Figure;
  nextEarningsDate: string | null;
  scores: AreaScores;
  /** Null when no fair-value model is available (production). */
  fairValue: FairValue | null;
  analystCounts: AnalystCounts | null;
  /** Plain-language summary built deterministically from the verified
   * figures in the fetched report (no verifier ran on these lines). */
  summary: string;
  summaryFromVerifiedFigures: boolean;
  computedMetrics?: ComputedMetric[];
  riskFindings?: RiskFindingItem[];
  dataQuality?: DataQualitySummary;
  chartSeries?: ChartSeriesItem[];
  reportSections?: ReportSectionItem[];
  freshnessNote?: string;
  qualityNote?: string;
}

/** One peer's value for one metric on a number line. */
export interface PeerPoint {
  ticker: string;
  value: number | null;
  status?: string;
  reason?: string;
  flags?: string[];
  periodEnd?: string | null;
}

export interface PeerCohortMemberItem {
  companyId: string;
  ticker: string;
  name: string;
  sector: string;
  included: boolean;
  reasons: string[];
  criteria: { criterion: string; status: string; detail: string }[];
}

export interface ReportSectionItem {
  sectionId: string;
  titleEn: string;
  titleUr: string;
  kind: string;
  status: string;
  reason: string;
  summary: string;
  freshnessAsOf: string | null;
}

export interface PeerMetric {
  /** Metric key, e.g. "altman_z". */
  metric: string;
  /** Display label, e.g. "Altman Z-Score". */
  label: string;
  /** The viewed company's value (null = not available). */
  companyValue: number | null;
  peers: PeerPoint[];
  median: number | null;
  min: number | null;
  max: number | null;
  /** The company's value for the last five years, oldest first. */
  trail: (number | null)[];
  /** Stored unit code from the report row (ratio / x / currency / points). */
  unit?: string;
  /** Period end (ISO date) of the company's value, when known. */
  periodEnd?: string;
  /** Evidence source for the company's value, as the backend recorded it.
   * Empty when the payload carries none — never guessed in the UI. */
  source?: string;
  status?: string;
  reason?: string;
  eligibleCount?: number;
  excludedCount?: number;
  minPeers?: number;
  normalization?: string;
  driverNote?: string;
  difference?: number | null;
}

export interface TopHolder {
  holder: string;
  pctHeld: number;
  positionChange: string;
  reportDate: string | null;
  source: string;
}

export interface Ownership {
  institutionalPct: number | null;
  insidersPct: number | null;
  otherPct: number | null;
  reportDate: string | null;
  topHolders: TopHolder[];
  /** Active vs passive net change over 3 months, in plain words. */
  investorType: { label: string; netChange3m: string }[];
}

export interface InsiderFiling {
  name: string;
  action: "bought" | "sold";
  shares: number;
  date: string;
}

export interface SourceInfo {
  /** Stable card id (sources.cards[].id), language-independent. */
  id: string;
  name: string;
  status: "live" | "partial" | "builtKeyNeeded" | "planned";
  provides: string;
  freshness: string;
  does: string;
  neverDoes: string;
}

export interface SearchResult extends CompanyListItem {
  /** One line of figures with source chips, e.g. "P/E 12.5 · peer median
   * 11.0". Null when no figure is available for the result. */
  figureLine: string | null;
}

/**
 * One company search, whole: the results plus the backend's
 * degraded-search state. `degraded` is true when part of the search
 * could not be checked, so `results` may be incomplete; `notice`
 * (English) and `noticeUr` (Urdu) say what is missing. Both notices
 * are null when the search ran in full.
 */
export type CompanySearchState = "complete" | "no_match" | "degraded" | "degraded_no_match";

export interface CompanySearchOutcome {
  results: SearchResult[];
  degraded: boolean;
  notice: string | null;
  noticeUr: string | null;
  /** Explicit honest state (QA-S3-06): a degraded_no_match empty list
   * never means "no such company". */
  state: CompanySearchState;
}

export interface AssistantConversationContext {
  conversationId: string;
  action: string;
  companyId: string | null;
  companyLabel: string | null;
  peerCompanyIds: string[];
  periodYear: number | null;
  topic: string | null;
  followUps: string[];
  toolsUsed: string[];
}

export interface AssistantAnswer {
  text: string;
  figures: Figure[];
  verifierPassed: boolean;
  historyId?: string;
  conversation?: AssistantConversationContext | null;
  followUps?: string[];
}

export interface HistoryEntry {
  id: string;
  question: string;
  askedAt: string;
}

export interface SavedAnalysis {
  id: string;
  ticker: string;
  companyName: string;
  savedAt: string;
  snapshotDate: string;
}

/** OBS-001 filing-event kinds (dated evidence, never a score). */
export type FilingEventKind = "late_filing_notice" | "auditor_change" | "non_reliance_restatement";

/** One dated filing event with its SEC filing link. */
export interface FilingEventItem {
  eventId: string;
  kind: FilingEventKind;
  form: string;
  item: string | null;
  filingDate: string;
  reportDate: string | null;
  accessionNumber: string;
  filingUrl: string;
  source: string;
}

/**
 * Latest OBS-001 check for a company. `none_found` always carries the
 * checked date range ("none found in the data checked", never "no
 * problems"); `not_available` carries no range and no events.
 */
export interface FilingEventCheck {
  status: "events_found" | "none_found" | "not_available";
  checkedFrom: string | null;
  checkedTo: string | null;
  checkedAt: string | null;
  source: string;
  events: FilingEventItem[];
}
