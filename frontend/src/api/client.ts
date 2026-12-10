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
 * validation, analysis, risk, peers, evidence, explain, assistant,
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
  // One retry on a network error only — never on an HTTP error.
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
          "Content-Type": "application/json",
          ...(init.headers ?? {}),
        },
      });
      const body = (await parseJsonBody(response)) as T | ApiErrorShape;
      if (!response.ok) {
        throw new ApiError(body as ApiErrorShape, response.status);
      }
      return body as T;
    } catch (err) {
      if (err instanceof ApiError) throw err;
      if (err instanceof DOMException && err.name === "AbortError") {
        throw new ApiError(TIMEOUT_ERROR, 0);
      }
      lastNetworkError = new ApiError(NETWORK_ERROR, 0);
    } finally {
      clearTimeout(timer);
    }
  }
  throw lastNetworkError ?? new ApiError(NETWORK_ERROR, 0);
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

async function fetchBackendCandidates(): Promise<CompanyListItem[]> {
  const res = await requestJson<{
    prototype_test_set: string[];
    sectors: Record<string, string[]>;
  }>("/api/v1/acquisition/companies/candidates", { method: "GET" });
  const items: CompanyListItem[] = [];
  for (const [sector, tickers] of Object.entries(res.sectors)) {
    for (const ticker of tickers) {
      items.push({ ticker, name: ticker, sector });
    }
  }
  return items;
}

async function ingestBackendCompany(ticker: string): Promise<BackendCompany> {
  const res = await requestJson<{ company: BackendCompany }>("/api/v1/acquisition/ingest", {
    method: "POST",
    body: JSON.stringify({
      ticker,
      market_code: "US",
      market_name: "United States",
      currency: "USD",
      exchange_mic: "XNAS",
      exchange_name: "NASDAQ",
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
        resolved = await ingestBackendCompany(ticker);
      }
      await requestJson(`/api/v1/validation/companies/${encodeURIComponent(companyId)}`, {
        method: "POST",
      });
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        resolved = await ingestBackendCompany(ticker);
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
  const match =
    found.find((company) => company.external_ids?.ticker?.toUpperCase() === ticker.toUpperCase()) ??
    found[0];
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
];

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
  const company = await resolveBackendCompany(ticker);
  // Fetching the report also builds it on a 404 (ingest -> validate ->
  // analyze -> risk -> peers -> report), so the number-line data exists when
  // the peers screen asks for it.
  let report: BackendCompanyReport;
  try {
    report = await fetchBackendReport(company.company_id);
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) {
      report = await ensureBackendReport(company, ticker);
    } else {
      throw err;
    }
  }
  const detail = mapReportToDetail(company, ticker, report);
  // The verified summary comes from the explanation endpoint.
  try {
    const explanation = await requestJson<{
      answer_text: string;
      mode: string;
      claims?: { supported: boolean }[];
    }>(`/api/v1/explain/companies/${encodeURIComponent(company.company_id)}/reports`, {
      method: "POST",
      body: JSON.stringify({ question: null }),
    });
    detail.summary = explanation.answer_text;
    detail.summaryVerifierPassed =
      explanation.mode !== "scope_declined" &&
      (explanation.claims ?? []).every((claim) => claim.supported);
  } catch {
    detail.summary = "";
    detail.summaryVerifierPassed = false;
  }
  return detail;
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
  const company = await ingestBackendCompany(ticker);
  return {
    ticker: company.external_ids?.ticker ?? ticker.toUpperCase(),
    name: company.name,
    sector: company.sector,
  };
}

export async function getPeers(ticker: string): Promise<PeerMetric[]> {
  const company = await resolveBackendCompany(ticker);
  const report = await fetchBackendReport(company.company_id).catch(() => null);
  const comparison = await requestJson<BackendPeerComparison>(
    `/api/v1/peers/companies/${encodeURIComponent(company.company_id)}`,
    { method: "GET" },
  );
  const results = report?.metrics.status === "available" ? report.metrics.results : undefined;
  const chartSeries = report?.metrics.chart_series ?? [];
  return (comparison.comparisons ?? []).map((item) => {
    const metric = results?.find((result) => result.metric_id === item.metric_id);
    const series = chartSeries.find((row) => row.metric_id === item.metric_id);
    const trail = (series?.values ?? [])
      .slice(-5)
      .map((value) => (value === null ? null : Number(value)));
    while (trail.length < 5) trail.unshift(null);
    return {
      metric: item.metric_id,
      label: item.name,
      companyValue:
        metric?.status === "computed" && metric.value !== null && metric.value !== undefined
          ? Number(metric.value)
          : null,
      peers: (item.peer_values ?? []).map((peer) => ({
        ticker: peer.ticker,
        value: peer.value === null || peer.value === undefined ? null : Number(peer.value),
      })),
      median:
        item.peer_median === null || item.peer_median === undefined
          ? null
          : Number(item.peer_median),
      min: item.peer_min === null || item.peer_min === undefined ? null : Number(item.peer_min),
      max: item.peer_max === null || item.peer_max === undefined ? null : Number(item.peer_max),
      trail,
    };
  });
}

export async function getMarket(): Promise<MarketData> {
  // No market backend exists (D67): sector moves, risk meter, FRED and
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
    status: (card.name === "SEC EDGAR" ? "live" : "delayed") as SourceInfo["status"],
  }));
}

export async function searchCompaniesV3(
  query: string,
  sector: string | null,
): Promise<SearchResult[]> {
  // No verified-only filter exists on the backend search endpoint: the
  // screen filters client-side to companies with a built report.
  const found = await searchBackendCompanies(query);
  return found
    .filter((company) => sector === null || company.sector === sector)
    .map((company) => ({
      ticker: company.external_ids?.ticker ?? company.name,
      name: company.name,
      sector: company.sector,
      figureLine: null,
    }));
}

/** True when the backend already holds a built report for the ticker.
 * Never builds one: the verified-only toggle only filters, it never
 * starts an ingestion. */
export async function hasVerifiedReport(ticker: string): Promise<boolean> {
  const company = await resolveBackendCompany(ticker);
  try {
    await fetchBackendReport(company.company_id);
    return true;
  } catch {
    return false;
  }
}

export async function askAssistant(
  question: string,
  language: "en" | "ur",
  ticker?: string,
): Promise<AssistantAnswer> {
  // Advice questions get the fixed reply, never a backend call. The
  // assistant screen shows the current company's verified figures under
  // the reply.
  if (isAdviceQuestion(question)) {
    return {
      text: i18n.t("assistant.adviceReply", { lng: language }),
      figures: [],
      verifierPassed: true,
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
  return mapAssistantAnswer(data);
}

export async function askAssistantByVoice(
  audioBase64: string,
  language: "en" | "ur",
  ticker: string,
): Promise<AssistantAnswer> {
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
  return mapAssistantAnswer(data);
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
