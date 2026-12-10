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

export interface CompanyDetail extends CompanyListItem {
  price: Figure;
  marketCap: Figure;
  pe: Figure;
  epsGrowth1y: Figure;
  nextEarningsDate: string | null;
  scores: AreaScores;
  /** Null when no fair-value model is available (production). */
  fairValue: FairValue | null;
  analystCounts: AnalystCounts | null;
  /** Plain-language summary of already-verified figures. */
  summary: string;
  summaryVerifierPassed: boolean;
}

/** One peer's value for one metric on a number line. */
export interface PeerPoint {
  ticker: string;
  value: number | null;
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

export interface SectorMove {
  sector: string;
  /** One-month change, percent. Positive = above zero, negative = below. */
  changePct1m: number;
}

export interface RiskDial {
  name: string;
  value: number;
  median: number;
  note: string;
  source: string;
}

export interface FredValue {
  name: string;
  value: string;
  source: string;
}

export interface TrailingReturn {
  period: string;
  basket: number | null;
  index: number | null;
}

export interface MarketData {
  sectorMoves: SectorMove[];
  riskMeter: RiskDial[];
  fred: FredValue[];
  watchlistReturns: TrailingReturn[];
}

export interface SourceInfo {
  name: string;
  status: "live" | "delayed";
  provides: string;
  freshness: string;
  does: string;
  neverDoes: string;
}

export interface SearchResult extends CompanyListItem {
  /** One line of figures with source chips, e.g. "P/E 36.0 · peer median
   * 30.0". Null when no figure is available for the result. */
  figureLine: string | null;
}

export interface AssistantAnswer {
  text: string;
  figures: Figure[];
  verifierPassed: boolean;
  historyId?: string;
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
