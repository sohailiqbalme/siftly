import type { components } from "@siftly/api-types";
import { normalizeLanguage } from "@siftly/i18n";
import i18n from "../i18n";
import type {
  AnalystCounts,
  AssistantAnswer,
  ChartSeriesItem,
  CompanyDetail,
  CompanyListItem,
  ComputedMetric,
  DataQualitySummary,
  Figure,
  FigureEvidence,
  HistoryEntry,
  InsiderFiling,
  MarketData,
  Ownership,
  PeerMetric,
  RiskFindingItem,
  SavedAnalysis,
  SearchResult,
  SourceInfo,
} from "./types";

type BackendCompany = components["schemas"]["Company"];
type BackendCompanyReport = components["schemas"]["CompanyReport"];
type BackendPeerComparison = components["schemas"]["PeerComparison"];

/**
 * The one API client for every v3 screen (brief section 9, adapted to the
 * real backend — Sohail's correction 2026-12-10: no invented figures, no
 * stand-in data; every number comes from the real backend or the screen
 * shows "Not available").
 *
 * The brief's section-9 paths are idealised. Where they differ from the
 * built backend, this client calls the real endpoints (acquisition,
 * validation, analysis, risk, peers, evidence, assistant,
 * accounts) and maps the responses onto the v3 shapes. Screens whose data
 * has no real backend source yet throw the not-available error and render
 * the fail-closed state (D67 scope).
 */

export interface ApiErrorShape {
  /** The brief's error shape uses `code`; the built backend uses `error`. */
  code?: string;
  error?: string;
  message: string;
  message_ur?: string;
  request_id?: string;
}

/** One error type for every v3 API call. */
export class ApiError extends Error {
  readonly code: string;
  readonly messageUr: string;
  readonly requestId: string;
  readonly status: number;

  constructor(payload: ApiErrorShape, status: number) {
    super(payload.message);
    this.code = payload.code ?? payload.error ?? "unknown_error";
    this.messageUr = payload.message_ur ?? payload.message;
    this.requestId = payload.request_id ?? "-";
    this.status = status;
  }

  localizedMessage(language: string | undefined): string {
    return normalizeLanguage(language) === "ur" && this.messageUr ? this.messageUr : this.message;
  }

  /**
   * The message to show the user. The backend's own message wins when the
   * server sent one (rate-limit and lockout wording comes from the backend,
   * never invented). Client-generated errors carry no server text, so the
   * i18n key for the code is used instead.
   */
  displayMessage(translate: (key: string) => string, language: string | undefined): string {
    if (this.message) return this.localizedMessage(language);
    return translate(`apiErrors.${this.code}`);
  }
}

const UNREADABLE_RESPONSE: ApiErrorShape = {
  code: "invalid_response",
  message: "",
};

const NETWORK_ERROR: ApiErrorShape = {
  code: "network_error",
  message: "",
};

const TIMEOUT_ERROR: ApiErrorShape = {
  code: "timeout",
  message: "",
};

/** Thrown when a screen has no backend behind it (D67/D68 scope). */
const NOT_AVAILABLE: ApiErrorShape = {
  code: "not_available",
  message: "",
};

/** New-analysis ceiling (NFR-2): one request never waits longer than this. */
const REQUEST_TIMEOUT_MS = 30_000;

async function parseJsonBody(response: Response): Promise<unknown> {
  try {
    return (await response.json()) as unknown;
  } catch {
    throw new ApiError(UNREADABLE_RESPONSE, response.status);
  }
}

async function requestJson<T>(path: string, init: RequestInit): Promise<T> {
  // One retry on a network error or a timeout — never on an HTTP error.
  let lastNetworkError: ApiError | null = null;
  for (let attempt = 0; attempt < 2; attempt += 1) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
    try {
      const response = await fetch(path, {
        ...init,
        credentials: "include",
        signal: controller.signal,
        headers: {
          // No body, no Content-Type: GETs carry no JSON payload.
          ...(init.body !== undefined ? { "Content-Type": "application/json" } : {}),
          ...(init.headers ?? {}),
        },
      });
      const body = (await parseJsonBody(response)) as T | ApiErrorShape;
      if (!response.ok) {
        // A 401 outside the auth endpoints means the session expired:
        // tell the shell to clear the user and show the login gate.
        // Auth endpoints handle their own 401s (bad credentials, no
        // session), so they never trigger this.
        if (response.status === 401 && !path.startsWith("/api/v1/auth/")) {
          unauthorizedHandler?.();
        }
        throw new ApiError(body as ApiErrorShape, response.status);
      }
      return body as T;
    } catch (err) {
      if (err instanceof ApiError) throw err;
      if (err instanceof DOMException && err.name === "AbortError") {
        // A timeout gets the same one retry as any other network error;
        // the 30s cap still applies to each attempt.
        lastNetworkError = new ApiError(TIMEOUT_ERROR, 0);
        continue;
      }
      lastNetworkError = new ApiError(NETWORK_ERROR, 0);
    } finally {
      clearTimeout(timer);
    }
  }
  throw lastNetworkError ?? new ApiError(NETWORK_ERROR, 0);
}

/** Called when a non-auth request answers 401: the session has expired. */
let unauthorizedHandler: (() => void) | null = null;

/** The shell wires this so an expired session routes to the account view. */
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

function notAvailable(): never {
  throw new ApiError(NOT_AVAILABLE, 0);
}

/* ------------------------------------------------------------------ */
/* Real backend calls (built backend paths, company UUIDs).            */
/* ------------------------------------------------------------------ */

async function searchBackendCompanies(query: string): Promise<BackendCompany[]> {
  const res = await requestJson<{ companies: BackendCompany[] }>(
    `/api/v1/acquisition/companies/search?q=${encodeURIComponent(query)}`,
    { method: "GET" },
  );
  return res.companies;
}

let candidatesInflight: Promise<CompanyListItem[]> | null = null;

function fetchBackendCandidates(): Promise<CompanyListItem[]> {
  if (candidatesInflight) return candidatesInflight;
  const promise = (async () => {
    const res = await requestJson<{
      prototype_test_set: string[];
      sectors: Record<string, string[]>;
    }>("/api/v1/acquisition/companies/candidates", { method: "GET" });
    const items: CompanyListItem[] = [];
    for (const [sector, tickers] of Object.entries(res.sectors ?? {})) {
      for (const ticker of tickers) {
        items.push({ ticker, name: ticker, sector });
      }
    }
    return items;
  })();
  candidatesInflight = promise;
  const clear = () => {
    if (candidatesInflight === promise) candidatesInflight = null;
  };
  promise.then(clear, clear);
  return promise;
}

async function ingestBackendCompany(
  company: BackendCompany,
  ticker: string,
): Promise<BackendCompany> {
  // The market comes from the searched company record, never a literal:
  // the backend applies its IngestionRequest defaults for market_name,
  // currency and exchange. Exchange derivation stays under decision D77.
  const res = await requestJson<{ company: BackendCompany }>("/api/v1/acquisition/ingest", {
    method: "POST",
    body: JSON.stringify({
      ticker,
      market_code: company.market_code,
    }),
  });
  return res.company;
}

async function fetchBackendReport(companyId: string): Promise<BackendCompanyReport> {
  return requestJson<BackendCompanyReport>(
    `/api/v1/evidence/companies/${encodeURIComponent(companyId)}`,
    { method: "GET" },
  );
}

/**
 * One shared mount fetch for a company: resolve the company once, fetch
 * its report once, fetch its peer comparison once (M-P3-09). Concurrent
 * callers (the company screen mounts getCompany and getPeers together)
 * share the single in-flight promise instead of each repeating the
 * search + report GET. The entry is dropped when the promise settles, so
 * a later mount re-fetches fresh — this is in-flight dedup, not a cache.
 *
 * A missing report (404) is null here, never a build: getCompany builds
 * one on a 404 (ensureBackendReport, the old getCompany behaviour);
 * getPeers renders the comparison without it, as before. Any other
 * report error still throws, so a failed check fails closed.
 */
interface CompanyBundle {
  company: BackendCompany;
  report: BackendCompanyReport | null;
  comparison: BackendPeerComparison | null;
}

const companyBundleInflight = new Map<string, Promise<CompanyBundle>>();

async function resolveOrIngestCandidate(ticker: string): Promise<BackendCompany> {
  try {
    return await resolveBackendCompany(ticker);
  } catch (err) {
    if (!(err instanceof ApiError && err.status === 404)) {
      throw err;
    }
    // Check whether ticker is a known backend candidate not yet ingested into DB
    const candidates = await fetchBackendCandidates().catch(() => [] as CompanyListItem[]);
    const isCandidate = candidates.some(
      (item) => item.ticker.toUpperCase() === ticker.toUpperCase(),
    );
    if (!isCandidate) {
      throw err;
    }
    const res = await requestJson<{ company: BackendCompany }>("/api/v1/acquisition/ingest", {
      method: "POST",
      body: JSON.stringify({
        ticker: ticker.toUpperCase(),
        market_code: "US",
      }),
    });
    return res.company;
  }
}

function loadCompanyBundle(ticker: string): Promise<CompanyBundle> {
  const key = ticker.toUpperCase();
  const shared = companyBundleInflight.get(key);
  if (shared) return shared;
  const promise = (async (): Promise<CompanyBundle> => {
    const company = await resolveBackendCompany(ticker);
    const report = await fetchBackendReport(company.company_id).catch((err: unknown) => {
      if (err instanceof ApiError && err.status === 404) return null;
      throw err;
    });
    const comparison = await requestJson<BackendPeerComparison>(
      `/api/v1/peers/companies/${encodeURIComponent(company.company_id)}`,
      { method: "GET" },
    ).catch((err: unknown) => {
      // Zero-peer companies (e.g. TSLA, GOOGL, JPM) return 404 on peers before/after report build.
      if (err instanceof ApiError && err.status === 404) return null;
      throw err;
    });
    return { company, report, comparison };
  })();
  companyBundleInflight.set(key, promise);
  const forget = () => {
    if (companyBundleInflight.get(key) === promise) companyBundleInflight.delete(key);
  };
  promise.then(forget, forget);
  return promise;
}

/**
 * The company summary, built from the report already fetched for the
 * mount — no /explain call. The explain endpoint rebuilds the whole
 * report server-side and runs an LLM adapter call, which is pure waste
 * when the report is already in hand (M-P3-09). These lines mirror the
 * deterministic fallback in
 * backend/app/modules/m7_explain_verify/domain/fallback.py
 * (fallback_for_report): one line per computed metric, one per finding.
 * Every line quotes a figure from the fetched report verbatim, so the
 * figures match their evidence by construction.
 */
function summarizeReport(report: BackendCompanyReport): {
  summary: string;
  verifierPassed: boolean;
} {
  const lines: string[] = [];
  if (report.metrics.status === "available") {
    for (const result of report.metrics.results ?? []) {
      if (result.status === "computed" && result.value !== null && result.value !== undefined) {
        lines.push(
          i18n.t("company.summaryMetricLine", {
            name: result.name ?? result.metric_id,
            metricId: result.metric_id,
            value: String(result.value),
          }),
        );
      }
    }
  }
  if (report.findings.status === "available") {
    for (const finding of report.findings.findings ?? []) {
      lines.push(
        i18n.t("company.summaryFindingLine", {
          ruleId: finding.rule_id,
          reason: finding.reason,
        }),
      );
    }
  }
  const summary = lines.join(" ");
  return { summary, verifierPassed: summary !== "" };
}

async function buildBackendReport(companyId: string): Promise<BackendCompanyReport> {
  const res = await requestJson<{ report: BackendCompanyReport }>(
    `/api/v1/evidence/companies/${encodeURIComponent(companyId)}`,
    { method: "POST" },
  );
  return res.report;
}

/**
 * Runs the deterministic pipeline for a company with no report yet
 * (ingest -> validate -> analyze -> risk -> peers -> report), the same
 * sequence the old analysis screen used on a 404.
 */
async function ensureBackendReport(
  company: BackendCompany,
  ticker: string,
): Promise<BackendCompanyReport> {
  const companyId = company.company_id;
  let resolved = company;
  try {
    try {
      if (resolved.sector === "Unknown") {
        resolved = await ingestBackendCompany(resolved, ticker);
      }
      await requestJson(`/api/v1/validation/companies/${encodeURIComponent(companyId)}`, {
        method: "POST",
      });
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        resolved = await ingestBackendCompany(resolved, ticker);
        await requestJson(`/api/v1/validation/companies/${encodeURIComponent(companyId)}`, {
          method: "POST",
        });
      } else {
        throw err;
      }
    }
    await requestJson(`/api/v1/analysis/companies/${encodeURIComponent(companyId)}`, {
      method: "POST",
    });
    await requestJson(`/api/v1/risk/companies/${encodeURIComponent(companyId)}`, {
      method: "POST",
    });
    const suggestions = await requestJson<BackendCompany[]>(
      `/api/v1/peers/companies/${encodeURIComponent(companyId)}/suggestions`,
      { method: "GET" },
    ).catch(() => [] as BackendCompany[]);
    if (suggestions.length > 0) {
      await requestJson(`/api/v1/peers/companies/${encodeURIComponent(companyId)}`, {
        method: "POST",
        body: JSON.stringify({
          peer_company_ids: suggestions.slice(0, 5).map((peer) => peer.company_id),
        }),
      }).catch(() => null);
    }
    return await buildBackendReport(companyId);
  } catch {
    // The pipeline failed; surface the original missing report, not a
    // half-built one.
    return await fetchBackendReport(companyId);
  }
}

async function resolveBackendCompany(ticker: string): Promise<BackendCompany> {
  const found = await searchBackendCompanies(ticker);
  // No silent fallback: when no result matches the requested ticker
  // exactly, the ticker is unknown — returning another company would
  // show the wrong company's figures.
  const match = found.find(
    (company) => company.external_ids?.ticker?.toUpperCase() === ticker.toUpperCase(),
  );
  if (!match) {
    throw new ApiError({ code: "not_found", message: "", request_id: "-" }, 404);
  }
  return match;
}

function mapEvidence(
  raw:
    | {
        source?: string;
        filing_or_field?: string;
        formula?: string;
        inputs?: Record<string, string>;
      }
    | undefined,
): FigureEvidence {
  return {
    source: raw?.source ?? "SEC EDGAR",
    filingOrField: raw?.filing_or_field ?? "",
    formula: raw?.formula ?? "",
    inputs: raw?.inputs ?? {},
  };
}

function mapReportToDetail(
  company: BackendCompany,
  ticker: string,
  report: BackendCompanyReport,
): CompanyDetail {
  const noFigure = (source: string): Figure => ({ value: null, source, filedDate: null });
  const computedMetrics: ComputedMetric[] = (report.metrics?.results ?? []).map((item) => ({
    metricId: item.metric_id,
    name: item.name,
    periodEnd: item.period_end,
    status: item.status,
    value:
      item.value !== null && item.value !== undefined && item.value !== ""
        ? Number(item.value)
        : null,
    unit: item.unit ?? "",
    reason: item.reason ?? "",
    evidence: mapEvidence(item.evidence),
  }));
  const riskFindings: RiskFindingItem[] = (report.findings?.findings ?? []).map((item) => ({
    findingId: item.finding_id,
    ruleId: item.rule_id,
    name: item.name,
    periodEnd: item.period_end,
    label: item.label,
    triggered: item.triggered,
    reason: item.reason ?? "",
    affectedPeriods: item.affected_periods ?? [],
    evidence: mapEvidence(item.evidence),
  }));
  const dataQuality: DataQualitySummary = {
    status: report.data_quality?.status ?? "not_available",
    provenanceComplete: report.data_quality?.provenance_complete ?? false,
    gapsCount: (report.data_quality?.provenance_gaps ?? []).length,
    reason: report.data_quality?.reason ?? "",
  };
  const chartSeries: ChartSeriesItem[] = (report.metrics?.chart_series ?? []).map((series) => ({
    metricId: series.metric_id,
    name: series.name,
    unit: series.unit ?? "",
    periods: series.periods ?? series.labels ?? [],
    values: (series.values ?? []).map((v) => (v === null || v === undefined ? null : Number(v))),
  }));

  return {
    companyId: company.company_id,
    reportId: report.report_id,
    ticker,
    name: company.name,
    sector: company.sector,
    // No price data exists yet (no price provider, D67/B2): price, market
    // cap and P/E (MET-020) are Not available, never a guessed number.
    // EPS growth (1Y) is not one of the 26 registered metrics, so it is
    // Not available too.
    price: noFigure("Licensed price provider"),
    marketCap: noFigure("Licensed price provider"),
    pe: noFigure("Licensed price provider"),
    epsGrowth1y: noFigure("SEC EDGAR"),
    nextEarningsDate: null,
    scores: {
      value: noFigure("Siftly descriptive score"),
      quality: noFigure("Siftly descriptive score"),
      growth: noFigure("Siftly descriptive score"),
    },
    fairValue: null,
    analystCounts: null,
    summary: "",
    summaryVerifierPassed: false,
    computedMetrics,
    riskFindings,
    dataQuality,
    chartSeries,
  };
}

const ADVICE_PATTERNS = [
  "should i buy",
  "should i sell",
  "should i invest",
  "is it a good time to buy",
  "is it a good time to sell",
  "should i hold",
  "should i purchase",
  "worth buying",
  "is it a good investment",
  "recommend",
  // Urdu advice phrasing: "should buy / should sell / should invest".
  "خریدنا چاہیے",
  "بیچنا چاہیے",
  "سرمایہ کاری کرنی چاہیے",
];

// Client-side advice guard only: phrasings this list does not cover still
// reach the backend, which is the guard for the rest.
function isAdviceQuestion(question: string): boolean {
  const lowered = question.toLowerCase();
  return ADVICE_PATTERNS.some((pattern) => lowered.includes(pattern));
}

function mapAssistantAnswer(data: {
  answer: {
    answer_text: string;
    mode: string;
    claims?: { supported: boolean }[];
    cited_evidence?: {
      source: string;
      filing_or_field: string;
      inputs?: Record<string, string>;
    }[];
  };
  history_id: string;
}): AssistantAnswer {
  const figures: Figure[] = (data.answer.cited_evidence ?? []).map((evidence) => {
    const firstInput = Object.values(evidence.inputs ?? {})[0];
    const parsed = firstInput !== undefined ? Number(firstInput) : Number.NaN;
    return {
      value: Number.isNaN(parsed) ? null : parsed,
      source: `${evidence.source} · ${evidence.filing_or_field}`,
      filedDate: null,
    };
  });
  return {
    text: data.answer.answer_text,
    figures,
    verifierPassed:
      data.answer.mode !== "scope_declined" &&
      (data.answer.claims ?? []).every((claim) => claim.supported),
    historyId: data.history_id,
  };
}

/* ------------------------------------------------------------------ */
/* Public API: one client for every screen (brief section 9).          */
/* ------------------------------------------------------------------ */

export async function listCompanies(): Promise<CompanyListItem[]> {
  return fetchBackendCandidates();
}

export async function getCompany(ticker: string): Promise<CompanyDetail> {
  let company: BackendCompany;
  let report: BackendCompanyReport | null;
  try {
    const bundle = await loadCompanyBundle(ticker);
    company = bundle.company;
    report = bundle.report;
  } catch (err) {
    if (!(err instanceof ApiError && err.status === 404)) {
      throw err;
    }
    company = await resolveOrIngestCandidate(ticker);
    report = await fetchBackendReport(company.company_id).catch((repErr: unknown) => {
      if (repErr instanceof ApiError && repErr.status === 404) return null;
      throw repErr;
    });
  }
  // A missing report is built by the same pipeline the old getCompany ran
  // on a 404 (ingest → validate → analyze → risk → peers → report), so
  // the number-line data exists when the peers screen asks for it. The
  // detail carries the report's computed metrics, risk findings, data
  // quality and chart series; price and score figures are Not available
  // (D67). The summary is built from the fetched (or just built) report,
  // never from a second /explain rebuild POST.
  const resolvedReport = report ?? (await ensureBackendReport(company, ticker));
  const detail = mapReportToDetail(company, ticker, resolvedReport);
  const { summary, verifierPassed } = summarizeReport(resolvedReport);
  detail.summary = summary;
  detail.summaryVerifierPassed = verifierPassed;
  return detail;
}

/** An assistant answer with the explicit advice flag: the fixed advice
 * reply is marked here, never detected by comparing answer text (which
 * breaks on language switch). */
export type AssistantAnswerWithFlag = AssistantAnswer & { isAdvice: boolean };

/** A backend value that is not a finite number is "Not available", never NaN. */
function toFiniteNumber(value: unknown): number | null {
  if (value === null || value === undefined) return null;
  const parsed = typeof value === "number" ? value : Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

export async function getFigureEvidence(
  companyId: string,
  reportId: string,
  figureId: string,
): Promise<FigureEvidence> {
  const raw = await requestJson<{
    source: string;
    filing_or_field: string;
    formula: string;
    inputs?: Record<string, string>;
  }>(
    `/api/v1/evidence/companies/${encodeURIComponent(companyId)}/reports/${encodeURIComponent(reportId)}/figures/${encodeURIComponent(figureId)}`,
    { method: "GET" },
  );
  return mapEvidence(raw);
}

export async function ingestCompanyByTicker(ticker: string): Promise<CompanyListItem> {
  // The market comes from the searched company record (D77), never a
  // hard-coded market: resolve first, then ingest with that record.
  // (The Mac's version ingested by ticker alone with a hard-coded US
  // market; that undoes D77, so it is rewired here — see D80.)
  const company = await resolveBackendCompany(ticker);
  const ingested = await ingestBackendCompany(company, ticker);
  return {
    ticker: ingested.external_ids?.ticker ?? ticker.toUpperCase(),
    name: ingested.name,
    sector: ingested.sector,
  };
}

export async function getPeers(ticker: string): Promise<PeerMetric[]> {
  const { report, comparison } = await loadCompanyBundle(ticker);
  if (comparison === null) {
    return [];
  }
  const results = report?.metrics.status === "available" ? report.metrics.results : undefined;
  const chartSeries = report?.metrics.chart_series ?? [];
  return (comparison.comparisons ?? []).map((item) => {
    const metric = results?.find((result) => result.metric_id === item.metric_id);
    const series = chartSeries.find((row) => row.metric_id === item.metric_id);
    const trail = (series?.values ?? [])
      .slice(-5)
      .map((value) => (value === null ? null : toFiniteNumber(value)));
    while (trail.length < 5) trail.unshift(null);
    return {
      metric: item.metric_id,
      label: item.name,
      companyValue:
        metric?.status === "computed" && metric.value !== null && metric.value !== undefined
          ? toFiniteNumber(metric.value)
          : null,
      peers: (item.peer_values ?? []).map((peer) => ({
        ticker: peer.ticker,
        value: peer.value === null || peer.value === undefined ? null : toFiniteNumber(peer.value),
      })),
      median: toFiniteNumber(item.peer_median),
      min: toFiniteNumber(item.peer_min),
      max: toFiniteNumber(item.peer_max),
      trail,
    };
  });
}

export async function getMarket(): Promise<MarketData> {
  // No market backend exists (D67): sector moves, risk meter, macro and
  // watchlist-vs-index have no endpoint yet.
  return notAvailable();
}

export async function getSources(): Promise<SourceInfo[]> {
  // Card copy lives in i18n (sources.cards.*). Only EDGAR is live today;
  // the rest wait for their backend source (D67).
  const copy = i18n.getResourceBundle(i18n.language, "translation") as
    { sources?: { cards?: Omit<SourceInfo, "status">[] } } | undefined;
  const cards = copy?.sources?.cards ?? [];
  return cards.map((card) => ({
    ...card,
    status: (card.name === "SEC EDGAR" ? "live" : "planned") as SourceInfo["status"],
  }));
}

function toSearchResult(company: BackendCompany): SearchResult {
  return {
    ticker: company.external_ids?.ticker ?? company.name,
    name: company.name,
    sector: company.sector,
    figureLine: null,
  };
}

export async function searchCompaniesV3(
  query: string,
  sector: string | null,
): Promise<SearchResult[]> {
  // No verified-only filter exists on the backend search endpoint: the
  // screen calls searchVerifiedCompanies for the verified-only filter.
  const found = await searchBackendCompanies(query);
  return found
    .filter((company) => sector === null || company.sector === sector)
    .map(toSearchResult);
}

/**
 * Verified-only search: one search, then a report check for each of the
 * first 10 matches, reusing the searched company records instead of
 * re-searching per row. No batch endpoint exists yet (decision D74), so
 * the check is capped at 10 results.
 */
export async function searchVerifiedCompanies(
  query: string,
  sector: string | null,
): Promise<SearchResult[]> {
  const found = await searchBackendCompanies(query);
  const candidates = found
    .filter((company) => sector === null || company.sector === sector)
    .slice(0, 10);
  const checks = await Promise.all(
    candidates.map((company) => hasVerifiedReportForCompany(company)),
  );
  return candidates.filter((_, index) => checks[index]).map(toSearchResult);
}

/** True when the backend already holds a built report for this company.
 * Never builds one: the verified-only toggle only filters, it never
 * starts an ingestion. Only a 404 means "no report": any other error
 * propagates so the screen can show its error state. */
async function hasVerifiedReportForCompany(company: BackendCompany): Promise<boolean> {
  try {
    await fetchBackendReport(company.company_id);
    return true;
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) {
      return false;
    }
    throw err;
  }
}

/** True when the backend already holds a built report for the ticker.
 * Never builds one: the verified-only toggle only filters, it never
 * starts an ingestion. */
export async function hasVerifiedReport(ticker: string): Promise<boolean> {
  const company = await resolveBackendCompany(ticker);
  return hasVerifiedReportForCompany(company);
}

export async function askAssistant(
  question: string,
  language: "en" | "ur",
  ticker?: string,
): Promise<AssistantAnswerWithFlag> {
  // Advice questions get the fixed reply, never a backend call. The
  // assistant screen shows the current company's verified figures under
  // the reply.
  if (isAdviceQuestion(question)) {
    return {
      text: i18n.t("assistant.adviceReply", { lng: language }),
      figures: [],
      verifierPassed: true,
      isAdvice: true,
    };
  }
  if (!ticker) {
    return notAvailable();
  }
  const company = await resolveBackendCompany(ticker);
  const data = await requestJson<{
    answer: {
      answer_text: string;
      mode: string;
      claims?: { supported: boolean }[];
      cited_evidence?: {
        source: string;
        filing_or_field: string;
        inputs?: Record<string, string>;
      }[];
    };
    history_id: string;
  }>(`/api/v1/assistant/companies/${encodeURIComponent(company.company_id)}/ask`, {
    method: "POST",
    body: JSON.stringify({
      question,
      language,
      peer_company_ids: null,
      speak_answer: false,
    }),
  });
  return { ...mapAssistantAnswer(data), isAdvice: false };
}

export async function askAssistantByVoice(
  audioBase64: string,
  language: "en" | "ur",
  ticker: string,
  transcript?: string,
): Promise<AssistantAnswerWithFlag> {
  // A transcript, when the caller has one, gets the same advice guard as
  // typed questions: the fixed reply, never a backend call. The recorder
  // path has no transcript — nothing is claimed about it here.
  if (transcript !== undefined && isAdviceQuestion(transcript)) {
    return {
      text: i18n.t("assistant.adviceReply", { lng: language }),
      figures: [],
      verifierPassed: true,
      isAdvice: true,
    };
  }
  const company = await resolveBackendCompany(ticker);
  const data = await requestJson<{
    answer: {
      answer_text: string;
      mode: string;
      claims?: { supported: boolean }[];
      cited_evidence?: {
        source: string;
        filing_or_field: string;
        inputs?: Record<string, string>;
      }[];
    };
    history_id: string;
  }>(`/api/v1/assistant/companies/${encodeURIComponent(company.company_id)}/voice`, {
    method: "POST",
    body: JSON.stringify({ audio_base64: audioBase64, language, peer_company_ids: null }),
  });
  return { ...mapAssistantAnswer(data), isAdvice: false };
}

export async function getAssistantHistory(): Promise<HistoryEntry[]> {
  const entries = await requestJson<{ id: string; question: string; created_at: string }[]>(
    "/api/v1/assistant/history?limit=20&offset=0",
    { method: "GET" },
  );
  return entries.map((entry) => ({
    id: entry.id,
    question: entry.question,
    askedAt: entry.created_at,
  }));
}

export async function listSavedAnalyses(): Promise<SavedAnalysis[]> {
  // No saved-analyses list endpoint exists yet (D68 scope).
  return notAvailable();
}

export async function getSavedAnalysis(): Promise<SavedAnalysis> {
  return notAvailable();
}

export async function saveAnalysis(): Promise<SavedAnalysis> {
  return notAvailable();
}

export async function deleteSavedAnalysis(): Promise<void> {
  return notAvailable();
}

export async function getOwnership(): Promise<Ownership> {
  // No 13F backend exists (D67).
  return notAvailable();
}

export async function getInsiders(): Promise<InsiderFiling[]> {
  // No Form 4 backend exists (D67).
  return notAvailable();
}

export async function getAnalystCounts(): Promise<AnalystCounts | null> {
  // No analyst-ratings backend exists (D67).
  return notAvailable();
}

export async function getHealth(): Promise<{ status: string }> {
  return requestJson<{ status: string }>("/health", { method: "GET" });
}

/* ------------------------------------------------------------------ */
/* Accounts (M11 auth). Moved here from features/auth/authClient.ts    */
/* (T048): the v3 brief requires ONE API client module, so the auth     */
/* API lives in this file. Same endpoints, same request shapes, same   */
/* error mapping (ApiError with backend code/status/requestId), same    */
/* cookie-based auth via the shared requestJson above. Lockout and     */
/* rate-limit wording always comes from the backend, never invented.   */
/* ------------------------------------------------------------------ */

export type UserProfile = components["schemas"]["User"];
export type AuthMessage = components["schemas"]["AuthMessageResponse"];

// Single frontend source for the minimum password length. It mirrors the
// backend provisional policy (config/rate_limits.yaml password_policy,
// TODO(supervisor)); every auth form reads this value, never a literal.
export const MIN_PASSWORD_LENGTH = 8;

export async function fetchCurrentUser(): Promise<UserProfile | null> {
  try {
    const res = await requestJson<{ user: UserProfile }>("/api/v1/auth/me", {
      method: "GET",
    });
    return res.user;
  } catch (err) {
    // Unauthenticated: no session, no user — never an error screen.
    if (err instanceof ApiError && err.status === 401) {
      return null;
    }
    throw err;
  }
}

export async function registerAccount(input: {
  name: string;
  email: string;
  password: string;
}): Promise<UserProfile> {
  const res = await requestJson<{ user: UserProfile }>("/api/v1/auth/register", {
    method: "POST",
    body: JSON.stringify(input),
  });
  return res.user;
}

export async function loginAccount(input: {
  email: string;
  password: string;
}): Promise<UserProfile> {
  const res = await requestJson<{ user: UserProfile }>("/api/v1/auth/login", {
    method: "POST",
    body: JSON.stringify(input),
  });
  return res.user;
}

export async function logoutAccount(): Promise<AuthMessage> {
  return requestJson<AuthMessage>("/api/v1/auth/logout", {
    method: "POST",
  });
}

export async function updateOwnProfile(input: {
  name?: string;
  bio?: string;
  language_preference?: "en" | "ur";
}): Promise<UserProfile> {
  const res = await requestJson<{ user: UserProfile }>("/api/v1/auth/me", {
    method: "PATCH",
    body: JSON.stringify(input),
  });
  return res.user;
}

export async function changeOwnPassword(input: {
  old_password: string;
  new_password: string;
}): Promise<AuthMessage> {
  return requestJson<AuthMessage>("/api/v1/auth/password/change", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function requestPasswordReset(email: string): Promise<AuthMessage> {
  return requestJson<AuthMessage>("/api/v1/auth/password/reset-request", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

export async function confirmPasswordReset(input: {
  token: string;
  new_password: string;
}): Promise<AuthMessage> {
  return requestJson<AuthMessage>("/api/v1/auth/password/reset-confirm", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function verifyEmailToken(token: string): Promise<UserProfile> {
  const res = await requestJson<{ user: UserProfile }>("/api/v1/auth/verify-email", {
    method: "POST",
    body: JSON.stringify({ token }),
  });
  return res.user;
}

export async function deleteOwnAccount(confirm: boolean): Promise<AuthMessage> {
  return requestJson<AuthMessage>("/api/v1/auth/me", {
    method: "DELETE",
    body: JSON.stringify({ confirm }),
  });
}

/** Admin user list (FR-19.8): GET /api/v1/auth/users, Admin role only.
 * Verified against backend/app/modules/m11_accounts/router.py. */
export async function adminListUsers(limit = 50, offset = 0): Promise<UserProfile[]> {
  const res = await requestJson<{ users: UserProfile[] }>(
    `/api/v1/auth/users?limit=${limit}&offset=${offset}`,
    { method: "GET" },
  );
  return res.users;
}

/** Disable a user and revoke their sessions (FR-19.8):
 * POST /api/v1/auth/users/{user_id}/disable, Admin role only. */
export async function adminDisableUser(userId: string): Promise<UserProfile> {
  const res = await requestJson<{ user: UserProfile }>(
    `/api/v1/auth/users/${encodeURIComponent(userId)}/disable`,
    { method: "POST" },
  );
  return res.user;
}
