import type { components } from "@siftly/api-types";
import { normalizeLanguage } from "@siftly/i18n";
import {
  initI18n,
  parseMacroPayload,
  type MacroData,
  sourceConfigFromHealth,
  sourceStatusFor,
  formatIsoDate,
  type SourceConfigValue,
} from "@siftly/shared";
import type {
  AnalystCounts,
  AssistantAnswer,
  ChartSeriesItem,
  CompanyDetail,
  CompanyListItem,
  CompanySearchOutcome,
  ComputedMetric,
  DataQualitySummary,
  Figure,
  FigureEvidence,
  FilingEventCheck,
  HistoryEntry,
  InsiderFiling,
  Ownership,
  PeerCohortMemberItem,
  PeerMetric,
  RiskFindingItem,
  SavedAnalysis,
  SearchResult,
  SourceInfo,
  ThresholdDistanceItem,
} from "./types";

import { parseFilingEventsPayload } from "./filingEventsPayload";
import { parseLatestPricePayload } from "./pricePayload";
import type { LatestPriceInfo } from "./pricePayload";
import { formatMetricValue, metricSlug } from "../components/metricGuide";
import { plainDisplayText } from "../components/plainText";

const i18n = initI18n();

export type { MacroData, MacroIndicator, MacroUnavailable } from "@siftly/shared";
export type { LatestPriceInfo } from "./pricePayload";

type BackendCompany = components["schemas"]["Company"];
type BackendCompanySearch = components["schemas"]["CompanySearchResponse"];
type BackendCompanyReport = components["schemas"]["CompanyReport"];
type BackendPeerComparison = components["schemas"]["PeerComparison"];
type BackendPeerSuggestion = components["schemas"]["PeerSuggestion"];
type BackendProfessional = components["schemas"]["ProfessionalComparison"];
type BackendFinancialStatement = components["schemas"]["FinancialStatement"];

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
  /** Seconds to wait before retrying, when the server says (429). */
  retry_after_seconds?: number;
}

/** Parse a Retry-After header: delta-seconds or an HTTP date. Returns
 * whole seconds to wait (at least 1), or null when absent/unreadable. */
export function parseRetryAfterSeconds(
  headerValue: string | null | undefined,
  now: number = Date.now(),
): number | null {
  if (!headerValue) return null;
  const trimmed = headerValue.trim();
  if (/^\d+$/.test(trimmed)) {
    return Math.max(1, Number.parseInt(trimmed, 10));
  }
  const retryAt = Date.parse(trimmed);
  if (Number.isNaN(retryAt)) return null;
  return Math.max(1, Math.ceil((retryAt - now) / 1000));
}

/** One error type for every v3 API call. */
export class ApiError extends Error {
  readonly code: string;
  readonly messageUr: string;
  readonly requestId: string;
  readonly status: number;
  /** Seconds the server asked us to wait (429 Retry-After), else null. */
  readonly retryAfterSeconds: number | null;

  constructor(payload: ApiErrorShape, status: number, retryAfterSeconds?: number | null) {
    super(payload.message);
    this.code = payload.code ?? payload.error ?? "unknown_error";
    this.messageUr = payload.message_ur ?? payload.message;
    this.requestId = payload.request_id ?? "-";
    this.status = status;
    const fromBody =
      typeof payload.retry_after_seconds === "number" && payload.retry_after_seconds > 0
        ? Math.ceil(payload.retry_after_seconds)
        : null;
    this.retryAfterSeconds = retryAfterSeconds ?? fromBody;
  }

  /** True when the server rate-limited this request (HTTP 429). */
  get isRateLimited(): boolean {
    return this.status === 429 || this.code === "rate_limited";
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
    const known = translate(`apiErrors.${this.code}`);
    // An unknown code makes i18next return the key itself; never show that.
    return known === `apiErrors.${this.code}` ? translate("auth.genericError") : known;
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

interface RequestOptions {
  /**
   * Automatic retry on a network error / timeout. Defaults to true
   * only for idempotent GET/HEAD. Non-idempotent POSTs (ingest, ask,
   * explain, voice, auth) are NEVER retried blindly: a timeout may
   * mean the server already did the work, and repeating it could
   * double-ingest, double-ask or double-send audio. The macro GET
   * also opts out (see getMacro): queued retries behind the backend
   * cache lock only pile up.
   */
  retry?: boolean;
  /**
   * Caller cancellation (e.g. a stale search the user has typed past).
   * Aborting stops the fetch at once and is never retried; the caller
   * sees an AbortError and ignores it.
   */
  signal?: AbortSignal;
}

function abortError(): DOMException {
  return new DOMException("The request was cancelled.", "AbortError");
}

async function requestJson<T>(
  path: string,
  init: RequestInit,
  options: RequestOptions = {},
): Promise<T> {
  const method = (init.method ?? "GET").toUpperCase();
  const attempts = (options.retry ?? (method === "GET" || method === "HEAD")) ? 2 : 1;
  let lastNetworkError: ApiError | null = null;
  for (let attempt = 0; attempt < attempts; attempt += 1) {
    if (options.signal?.aborted) throw abortError();
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
    // The caller's signal and the timeout both abort this attempt.
    const onCallerAbort = () => controller.abort();
    options.signal?.addEventListener("abort", onCallerAbort, { once: true });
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
      const retryAfterSeconds = parseRetryAfterSeconds(response.headers?.get?.("Retry-After"));
      let body: T | ApiErrorShape;
      try {
        body = (await parseJsonBody(response)) as T | ApiErrorShape;
      } catch (parseErr) {
        if (response.ok) throw parseErr;
        // An unreadable error body still keeps its status (and the
        // 429 wait), so the screen can say "wait N seconds".
        throw new ApiError(
          {
            code: response.status === 429 ? "rate_limited" : "invalid_response",
            message: "",
          },
          response.status,
          retryAfterSeconds,
        );
      }
      if (!response.ok) {
        // A 401 outside the auth endpoints means the session expired:
        // tell the shell to clear the user and show the login gate.
        // Auth endpoints handle their own 401s (bad credentials, no
        // session), so they never trigger this.
        if (response.status === 401 && !path.startsWith("/api/v1/auth/")) {
          unauthorizedHandler?.();
        }
        throw new ApiError(body as ApiErrorShape, response.status, retryAfterSeconds);
      }
      return body as T;
    } catch (err) {
      if (err instanceof ApiError) throw err;
      if (options.signal?.aborted) {
        // Cancelled by the caller (stale request): never retried and
        // never dressed up as a network error.
        throw abortError();
      }
      if (err instanceof DOMException && err.name === "AbortError") {
        // A timeout retries only when this request allows it (see
        // RequestOptions); the 30s cap applies to each attempt.
        lastNetworkError = new ApiError(TIMEOUT_ERROR, 0);
        continue;
      }
      lastNetworkError = new ApiError(NETWORK_ERROR, 0);
    } finally {
      clearTimeout(timer);
      options.signal?.removeEventListener("abort", onCallerAbort);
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

/**
 * One backend company search, whole: the companies plus the
 * degraded state and its bilingual notice (BUG-02). The notice
 * fields are normalised, never dropped: a missing or non-string
 * value reads as null, so screens render a notice only when the
 * backend actually sent one.
 */
async function searchBackendCompanies(
  query: string,
  signal?: AbortSignal,
): Promise<BackendCompanySearch> {
  const res = await requestJson<BackendCompanySearch>(
    `/api/v1/acquisition/companies/search?q=${encodeURIComponent(query)}`,
    { method: "GET" },
    // A stale search must not retry behind the newer one.
    { signal, retry: signal ? false : undefined },
  );
  const companies = res.companies ?? [];
  const degraded = res.degraded === true;
  return {
    companies,
    degraded,
    notice: typeof res.notice === "string" ? res.notice : null,
    notice_ur: typeof res.notice_ur === "string" ? res.notice_ur : null,
    // QA-S3-06 explicit state; derived only for an older backend that
    // does not send it yet.
    state:
      res.state ??
      (degraded
        ? companies.length > 0
          ? "degraded"
          : "degraded_no_match"
        : companies.length > 0
          ? "complete"
          : "no_match"),
  };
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
  // The market comes from the searched company record, never a literal.
  // The backend never defaults the exchange MIC: it resolves it from
  // SEC submissions directory data or a stored instrument, and fails
  // closed for prices (statements still ingest) when it cannot.
  const res = await requestJson<{ company: BackendCompany }>("/api/v1/acquisition/ingest", {
    method: "POST",
    body: JSON.stringify({
      ticker,
      market_code: company.market_code,
    }),
  });
  return res.company;
}

async function fetchBackendReport(
  companyId: string,
  signal?: AbortSignal,
): Promise<BackendCompanyReport> {
  return requestJson<BackendCompanyReport>(
    `/api/v1/evidence/companies/${encodeURIComponent(companyId)}`,
    { method: "GET" },
    { signal, retry: signal ? false : undefined },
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
 * The company summary, built deterministically from the report already
 * fetched for the mount — no /explain call (D79: the explain endpoint
 * rebuilds the report server-side and may run an LLM adapter, which is
 * pure waste when the report is already in hand).
 *
 * These lines mirror the backend's deterministic company summary
 * (backend/app/modules/m7_explain_verify/domain/company_summary.py),
 * the same standard the assistant summary uses: one latest period
 * only (periods are never mixed; the report payload carries no
 * period_type, so the intro says "period", never a guessed "year"),
 * grouped headline figures only in plain sentences, share-price and
 * unavailable figures stated honestly, and risk findings in plain
 * words by rule in the screen language — never the backend's internal
 * reason text. Every figure is formatted from the fetched report's
 * verified value, so the summary cannot state a figure the report
 * does not carry. No verifier runs on these lines, so nothing here
 * claims one did: the badge says the lines come from the verified
 * figures, and the separate explain action is the verified path.
 */
const SUMMARY_GROUPS: [string, string[]][] = [
  ["growth", ["MET-001", "MET-002"]],
  ["profit", ["MET-003", "MET-004", "MET-005", "MET-006"]],
  ["cash", ["MET-014", "MET-015", "MET-016"]],
  ["debtBills", ["MET-009", "MET-010", "MET-011", "MET-013"]],
  ["efficiency", ["MET-017", "MET-018", "MET-019"]],
  ["scores", ["MET-024", "MET-025"]],
  ["valuation", ["MET-020", "MET-023"]],
];
const SUMMARY_PRICE_METRICS = new Set(["MET-020", "MET-021", "MET-022", "MET-023"]);

function summarizeReport(report: BackendCompanyReport): {
  summary: string;
  fromVerifiedFigures: boolean;
} {
  const results = report.metrics.status === "available" ? (report.metrics.results ?? []) : [];
  const findings = report.findings.status === "available" ? (report.findings.findings ?? []) : [];
  const period = results.reduce<string | null>(
    (latest, result) =>
      latest === null || result.period_end > latest ? result.period_end : latest,
    null,
  );
  const byMetric = new Map<string, (typeof results)[number]>();
  for (const result of results) {
    if (result.period_end === period && !byMetric.has(result.metric_id)) {
      byMetric.set(result.metric_id, result);
    }
  }
  const computed = new Map(
    [...byMetric].filter(
      ([, result]) =>
        result.status === "computed" && result.value !== null && result.value !== undefined,
    ),
  );
  const headlineIds = SUMMARY_GROUPS.flatMap(([, ids]) => ids);
  const shown = headlineIds.filter((metricId) => computed.has(metricId));
  if (shown.length === 0 && findings.length === 0) {
    return { summary: "", fromVerifiedFigures: false };
  }
  const lines: string[] = [];
  if (period !== null && shown.length > 0) {
    lines.push(i18n.t("company.summaryIntro", { date: formatIsoDate(period, i18n.language) }));
  }
  for (const [group, metricIds] of SUMMARY_GROUPS) {
    const groupShown = metricIds.filter((metricId) => computed.has(metricId));
    if (groupShown.length === 0) continue;
    lines.push(i18n.t(`company.summaryGroups.${group}`));
    for (const metricId of groupShown) {
      const result = computed.get(metricId);
      const slug = metricSlug(metricId);
      if (!result || !slug) continue;
      lines.push(
        i18n.t(`company.summaryMetrics.${slug}`, {
          value: formatMetricValue(metricId, Number(result.value), result.unit ?? "", {
            language: i18n.language,
            scoreLabel: (value, max) => i18n.t("figures.scoreOf", { value, max }),
          }),
        }),
      );
    }
  }
  const priceMissing = [...SUMMARY_PRICE_METRICS].some((metricId) => {
    const result = byMetric.get(metricId);
    return (
      result !== undefined &&
      result.status !== "computed" &&
      (result.reason ?? "").toLowerCase().includes("price")
    );
  });
  if (priceMissing) lines.push(i18n.t("company.summaryPriceMissing"));
  const unavailable = headlineIds.some((metricId) => {
    const result = byMetric.get(metricId);
    return (
      result !== undefined && result.status !== "computed" && !SUMMARY_PRICE_METRICS.has(metricId)
    );
  });
  if (unavailable) lines.push(i18n.t("company.summarySomeUnavailable"));

  if (findings.length > 0) {
    const findingPeriods = new Set(findings.map((finding) => finding.period_end));
    if (period !== null && findingPeriods.size === 1 && !findingPeriods.has(period)) {
      const [findingPeriod] = [...findingPeriods];
      lines.push(
        i18n.t("company.summaryRiskPeriod", {
          date: formatIsoDate(findingPeriod, i18n.language),
        }),
      );
    } else {
      lines.push(i18n.t("company.summaryRisk"));
    }
    for (const finding of findings.filter((item) => item.triggered)) {
      const ruleKey = `rule${(finding.rule_id ?? "").replace(/\D/g, "").padStart(3, "0")}`;
      const key = `company.summaryFindings.${ruleKey}`;
      lines.push(
        i18n.exists(key)
          ? i18n.t(key)
          : i18n.t("company.summaryFindingUnknown", {
              name: plainDisplayText(finding.name ?? ""),
            }),
      );
    }
    const notJudged = new Set<string>();
    for (const finding of findings.filter((item) => !item.triggered)) {
      const markers = `${finding.evidence?.result ?? ""} ${finding.reason ?? ""}`.toLowerCase();
      if (markers.includes("threshold not set") || markers.includes("thresholds are not set")) {
        notJudged.add("limits");
      } else if (markers.includes("insufficient data")) {
        notJudged.add("data");
      }
    }
    if (notJudged.has("limits")) lines.push(i18n.t("company.summaryRiskNotJudgedLimits"));
    if (notJudged.has("data")) lines.push(i18n.t("company.summaryRiskNotJudgedData"));
    if (!findings.some((finding) => finding.triggered) && notJudged.size === 0) {
      lines.push(i18n.t("company.summaryRiskNone"));
    }
  }
  const summary = lines.join(" ");
  return { summary, fromVerifiedFigures: summary !== "" };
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
    const suggestion = await requestJson<BackendPeerSuggestion>(
      `/api/v1/peers/companies/${encodeURIComponent(companyId)}/suggestions/detailed`,
      { method: "GET" },
    ).catch(() => null);
    if (suggestion && (suggestion.included_company_ids ?? []).length > 0) {
      await requestJson(`/api/v1/peers/companies/${encodeURIComponent(companyId)}`, {
        method: "POST",
        body: JSON.stringify({
          peer_company_ids: suggestion.included_company_ids,
          selection_mode: "automatic",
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
  const { companies: found } = await searchBackendCompanies(ticker);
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
        fact_kind?: string | null;
        source_url?: string;
        link_status?: string;
        link_reason?: string;
      }
    | undefined,
): FigureEvidence {
  return {
    // Never invent provenance: a missing source stays empty and the
    // chip shows "not available" instead of naming a provider.
    source: raw?.source ?? "",
    filingOrField: raw?.filing_or_field ?? "",
    formula: raw?.formula ?? "",
    // D99 defence in depth: drop any raw-close evidence input an older
    // payload might carry; provenance keys (share_price_provider,
    // share_price_trade_date, ...) are not prices and stay.
    factKind:
      raw?.fact_kind === "provider_fact" ||
      raw?.fact_kind === "derived" ||
      raw?.fact_kind === "project_rule" ||
      raw?.fact_kind === "user_assumption" ||
      raw?.fact_kind === "explanation"
        ? raw.fact_kind
        : null,
    inputs: Object.fromEntries(
      Object.entries(raw?.inputs ?? {}).filter(
        ([key]) => key !== "share_price" && !key.endsWith(".share_price"),
      ),
    ),
    sourceUrl: raw?.source_url ?? "",
    linkStatus: raw?.link_status ?? "",
    linkReason: raw?.link_reason ?? "",
  };
}

type BackendThresholdDistance = components["schemas"]["ThresholdDistance-Output"];

const DISTANCE_STATUSES: ThresholdDistanceItem["status"][] = [
  "distance_available",
  "limit_not_set",
  "figure_not_available",
  "not_enough_periods",
  "no_limit_for_this_check",
];

/** Map one T10A distance entry, failing closed on any malformed shape:
 * an entry that cannot be read exactly is dropped, never guessed. */
function mapThresholdDistance(raw: BackendThresholdDistance): ThresholdDistanceItem | null {
  if (!DISTANCE_STATUSES.includes(raw.status)) return null;
  const number = (value: string | null | undefined): number | null => {
    if (value === null || value === undefined || value === "") return null;
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : null;
  };
  const item: ThresholdDistanceItem = {
    metricId: raw.metric_id ?? null,
    thresholdKey: raw.threshold_key ?? "",
    limitKind: raw.limit_kind ?? "none",
    valueKind: raw.value_kind ?? "multiple",
    status: raw.status,
    value: number(raw.value),
    threshold: number(raw.threshold),
    difference: number(raw.difference),
    percentOfLimit: number(raw.percent_of_limit),
    direction: raw.direction ?? null,
  };
  if (
    item.status === "distance_available" &&
    (item.value === null ||
      item.threshold === null ||
      item.difference === null ||
      item.direction === null)
  ) {
    return null;
  }
  if (item.status === "limit_not_set" && item.threshold !== null) return null;
  return item;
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
    thresholdDistances: (item.threshold_distances ?? [])
      .map(mapThresholdDistance)
      .filter((distance): distance is ThresholdDistanceItem => distance !== null),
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
    // The report itself carries no price figure, and the raw close is
    // never displayed (free-provider terms): the company screen fetches
    // only the price-data labelling (getLatestPriceInfo: as-of date,
    // provider, currency, staleness) for figures calculated from the
    // stored bars. Market cap and the
    // P/E key figure stay Not available here — price metrics computed
    // from stored bars appear in the computed-metrics list, never as a
    // guessed key figure. EPS growth (1Y) is not one of the 26
    // registered metrics, so it is Not available too.
    price: noFigure("Free EOD price provider"),
    marketCap: noFigure("Free EOD price provider"),
    pe: noFigure("Free EOD price provider"),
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
    summaryFromVerifiedFigures: false,
    computedMetrics,
    riskFindings,
    dataQuality,
    chartSeries,
    reportSections: (report.sections ?? []).map((section) => ({
      sectionId: section.section_id,
      titleEn: section.title_en,
      titleUr: section.title_ur,
      kind: section.kind,
      status: section.status,
      reason: section.reason ?? "",
      summary: section.summary ?? "",
      freshnessAsOf: section.freshness_as_of ?? null,
    })),
    freshnessNote: report.freshness_note ?? "",
    qualityNote: report.quality_note ?? "",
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
      formula?: string;
      inputs?: Record<string, string>;
      fact_kind?: string | null;
      source_url?: string;
      link_status?: string;
      link_reason?: string;
    }[];
  };
  history_id: string;
  conversation?: {
    conversation_id: string;
    action: string;
    company_id: string | null;
    company_label: string | null;
    peer_company_ids: string[];
    period_year: number | null;
    topic: string | null;
    follow_ups: string[];
    tools_used: string[];
  } | null;
  follow_ups?: string[];
}): AssistantAnswer {
  const figures: Figure[] = (data.answer.cited_evidence ?? []).map((evidence) => {
    // D99: a raw-close input is never a displayable figure.
    const firstInput = Object.entries(evidence.inputs ?? {}).find(
      ([key]) => key !== "share_price" && !key.endsWith(".share_price"),
    )?.[1];
    const parsed = firstInput !== undefined ? Number(firstInput) : Number.NaN;
    return {
      value: Number.isNaN(parsed) ? null : parsed,
      source: `${evidence.source} · ${evidence.filing_or_field}`,
      filedDate: null,
      evidence: mapEvidence(evidence),
    };
  });
  return {
    text: data.answer.answer_text,
    figures,
    verifierPassed:
      data.answer.mode !== "scope_declined" &&
      (data.answer.claims ?? []).every((claim) => claim.supported),
    historyId: data.history_id,
    conversation: data.conversation
      ? {
          conversationId: data.conversation.conversation_id,
          action: data.conversation.action,
          companyId: data.conversation.company_id,
          companyLabel: data.conversation.company_label,
          peerCompanyIds: data.conversation.peer_company_ids,
          periodYear: data.conversation.period_year,
          topic: data.conversation.topic,
          followUps: data.conversation.follow_ups,
          toolsUsed: data.conversation.tools_used,
        }
      : null,
    followUps: data.follow_ups ?? data.conversation?.follow_ups ?? [],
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
  // quality and chart series; price-data labelling is filled by the
  // screen from getLatestPriceInfo, and score figures stay Not
  // available (D69).
  // The summary is built from the fetched (or just built) report,
  // never from a second /explain rebuild POST.
  const resolvedReport = report ?? (await ensureBackendReport(company, ticker));
  const detail = mapReportToDetail(company, ticker, resolvedReport);
  const { summary, fromVerifiedFigures } = summarizeReport(resolvedReport);
  detail.summary = summary;
  detail.summaryFromVerifiedFigures = fromVerifiedFigures;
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

export interface PublicStatementItem {
  statementId: string;
  filingType: string;
  periodEnd: string;
  periodType: "annual" | "quarterly";
  currency: string;
  provider: string;
  filingReference: string;
  filedAt: string;
  supersedesStatementId: string | null;
  version?: number;
  items: Record<string, string>;
}

export interface PublicTraceMetric {
  metricId: string;
  name: string;
  periodEnd: string;
  periodType: "annual" | "quarterly" | null;
  status: "computed" | "not_applicable" | "insufficient_data";
  value: number | null;
  previousValue: number | null;
  change: number | null;
  direction: "up" | "down" | "flat" | null;
  unit: string;
  reason: string;
  evidence: FigureEvidence;
}

export interface PublicCompanyTrace {
  ticker: string;
  companyName: string;
  marketCode: string;
  sector: string;
  statements: PublicStatementItem[];
  metrics: PublicTraceMetric[];
  chartSeries: ChartSeriesItem[];
  peers: PeerMetric[];
}

/**
 * Read-only public landing trace loader: fetches the existing report,
 * statements, and peer comparison without triggering any POST report-build
 * mutation. Missing statements or comparisons resolve cleanly to empty lists.
 */
export async function getPublicCompanyTrace(
  ticker: string,
  signal?: AbortSignal,
): Promise<PublicCompanyTrace | null> {
  if (signal?.aborted) throw abortError();
  const { company, report, comparison } = await loadCompanyBundle(ticker);
  if (signal?.aborted) throw abortError();
  if (!report && !comparison) return null;

  const rawStatements = await requestJson<{ statements?: BackendFinancialStatement[] }>(
    `/api/v1/acquisition/companies/${encodeURIComponent(company.company_id)}/statements`,
    { method: "GET" },
    { retry: false, signal },
  ).catch(() => ({ statements: [] as BackendFinancialStatement[] }));
  if (signal?.aborted) throw abortError();

  const statements: PublicStatementItem[] = (rawStatements.statements ?? []).map((stmt) => ({
    statementId: stmt.statement_id,
    filingType: stmt.filing_type,
    periodEnd: stmt.period_end,
    periodType: stmt.period_type,
    currency: stmt.currency,
    provider: stmt.provider,
    filingReference: stmt.filing_reference,
    filedAt: stmt.filed_at,
    supersedesStatementId: stmt.supersedes_statement_id ?? null,
    version: "version" in stmt && typeof stmt.version === "number" ? stmt.version : undefined,
    items: stmt.items ?? {},
  }));

  const results = report?.metrics?.status === "available" ? (report.metrics.results ?? []) : [];
  const metrics: PublicTraceMetric[] = results.map((item) => ({
    metricId: item.metric_id,
    name: item.name,
    periodEnd: item.period_end,
    periodType: item.period_type ?? null,
    status: item.status,
    value: toFiniteNumber(item.value),
    previousValue: toFiniteNumber(item.previous_value),
    change: toFiniteNumber(item.change),
    direction: item.direction ?? null,
    unit: item.unit ?? "",
    reason: item.reason ?? "",
    evidence: mapEvidence(item.evidence),
  }));

  const chartSeries: ChartSeriesItem[] = (report?.metrics?.chart_series ?? []).map((series) => ({
    metricId: series.metric_id,
    name: series.name,
    unit: series.unit ?? "",
    periods: series.periods ?? series.labels ?? [],
    values: (series.values ?? []).map((v) => toFiniteNumber(v)),
  }));

  const peers: PeerMetric[] = (comparison?.comparisons ?? []).map((item) => {
    const metric = results
      .filter(
        (result) =>
          result.metric_id === item.metric_id &&
          result.status === "computed" &&
          result.value !== null &&
          result.value !== undefined,
      )
      .sort((a, b) => b.period_end.localeCompare(a.period_end))[0];
    const series = chartSeries.find((row) => row.metricId === item.metric_id);
    const trail = (series?.values ?? []).slice(-5);
    while (trail.length < 5) trail.unshift(null);
    return {
      metric: item.metric_id,
      label: item.name,
      companyValue: metric ? toFiniteNumber(metric.value) : null,
      peers: (item.peer_values ?? []).map((peer) => ({
        ticker: peer.ticker,
        value: toFiniteNumber(peer.value),
        status: peer.status,
        reason: peer.reason ?? "",
        flags: peer.flags ?? [],
        periodEnd: peer.period_end ?? null,
      })),
      median: toFiniteNumber(item.peer_median),
      min: toFiniteNumber(item.peer_min),
      max: toFiniteNumber(item.peer_max),
      trail,
      unit: metric?.unit ?? "",
      periodEnd: metric?.period_end ?? "",
      source: metric?.evidence?.source ?? "",
      status: item.status,
      reason: item.reason ?? "",
      eligibleCount: item.eligible_peer_count ?? 0,
      excludedCount: item.excluded_peer_count ?? 0,
      minPeers: item.min_peers ?? 0,
      normalization: item.normalization ?? "",
      driverNote: item.driver_note ?? "",
      difference: toFiniteNumber(item.difference_from_median),
    };
  });

  return {
    ticker: company.external_ids?.ticker ?? ticker.toUpperCase(),
    companyName: company.name,
    marketCode: company.market_code,
    sector: company.sector,
    statements,
    metrics,
    chartSeries,
    peers,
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
    const metric = (results ?? [])
      .filter(
        (result) =>
          result.metric_id === item.metric_id &&
          result.status === "computed" &&
          result.value !== null &&
          result.value !== undefined,
      )
      .sort((a, b) => b.period_end.localeCompare(a.period_end))[0];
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
        status: peer.status,
        reason: peer.reason ?? "",
        flags: peer.flags ?? [],
        periodEnd: peer.period_end ?? null,
      })),
      median: toFiniteNumber(item.peer_median),
      min: toFiniteNumber(item.peer_min),
      max: toFiniteNumber(item.peer_max),
      trail,
      unit: metric?.unit ?? "",
      periodEnd: metric?.period_end ?? "",
      source: metric?.evidence?.source ?? "",
      status: item.status,
      reason: item.reason ?? "",
      eligibleCount: item.eligible_peer_count ?? 0,
      excludedCount: item.excluded_peer_count ?? 0,
      minPeers: item.min_peers ?? 0,
      normalization: item.normalization ?? "",
      driverNote: item.driver_note ?? "",
      difference: toFiniteNumber(item.difference_from_median),
    };
  });
}

export interface PeerRunResult {
  peers: PeerMetric[];
  cohort: PeerCohortMemberItem[];
  selectionMode: string;
  professional: BackendProfessional | null;
}

function mapCohort(comparison: BackendPeerComparison): PeerCohortMemberItem[] {
  return (comparison.cohort ?? []).map((member) => ({
    companyId: member.company_id,
    ticker: member.ticker ?? "",
    name: member.name ?? "",
    sector: member.sector ?? "",
    included: member.included,
    reasons: member.reasons ?? [],
    criteria: (member.criteria ?? []).map((criterion) => ({
      criterion: criterion.criterion,
      status: criterion.status,
      detail: criterion.detail ?? "",
    })),
  }));
}

function mapComparisonPeers(comparison: BackendPeerComparison): PeerMetric[] {
  return (comparison.comparisons ?? []).map((item) => ({
    metric: item.metric_id,
    label: item.name,
    companyValue: toFiniteNumber(item.target_value),
    peers: (item.peer_values ?? []).map((peer) => ({
      ticker: peer.ticker,
      value: toFiniteNumber(peer.value),
      status: peer.status,
      reason: peer.reason ?? "",
      flags: peer.flags ?? [],
      periodEnd: peer.period_end ?? null,
    })),
    median: toFiniteNumber(item.peer_median),
    min: toFiniteNumber(item.peer_min),
    max: toFiniteNumber(item.peer_max),
    trail: [null, null, null, null, null],
    unit: item.peer_values?.[0]?.unit ?? "",
    periodEnd: item.peer_values?.[0]?.period_end ?? "",
    source: item.evidence?.source ?? "",
    status: item.status,
    reason: item.reason ?? "",
    eligibleCount: item.eligible_peer_count ?? 0,
    excludedCount: item.excluded_peer_count ?? 0,
    minPeers: item.min_peers ?? 0,
    normalization: item.normalization ?? "",
    driverNote: item.driver_note ?? "",
    difference: toFiniteNumber(item.difference_from_median),
  }));
}

async function runPeerComparisonByIds(
  targetId: string,
  peerIds: string[],
  selectionMode: "manual" | "automatic",
): Promise<PeerRunResult> {
  const res = await requestJson<{ comparison: BackendPeerComparison }>(
    `/api/v1/peers/companies/${encodeURIComponent(targetId)}`,
    {
      method: "POST",
      body: JSON.stringify({ peer_company_ids: peerIds, selection_mode: selectionMode }),
    },
  );
  const professional = await requestJson<BackendProfessional>(
    `/api/v1/peers/companies/${encodeURIComponent(targetId)}/professional`,
    { method: "POST", body: JSON.stringify({ peer_company_ids: peerIds }) },
  ).catch(() => null);
  return {
    peers: mapComparisonPeers(res.comparison),
    cohort: mapCohort(res.comparison),
    selectionMode: res.comparison.selection_mode ?? selectionMode,
    professional,
  };
}

/** Manual multi-company peer selection (web): user-chosen tickers. */
export async function runManualPeerComparison(
  targetTicker: string,
  peerTickers: string[],
): Promise<PeerRunResult> {
  const target = await resolveBackendCompany(targetTicker);
  const peers = await Promise.all(peerTickers.map((ticker) => resolveBackendCompany(ticker)));
  return runPeerComparisonByIds(
    target.company_id,
    peers.map((peer) => peer.company_id),
    "manual",
  );
}

/** Automatic peers with inclusion/exclusion reasons (web). */
export async function runAutomaticPeerComparison(targetTicker: string): Promise<PeerRunResult> {
  const target = await resolveBackendCompany(targetTicker);
  const suggestion = await requestJson<BackendPeerSuggestion>(
    `/api/v1/peers/companies/${encodeURIComponent(target.company_id)}/suggestions/detailed`,
    { method: "GET" },
  );
  const included = suggestion.included_company_ids ?? [];
  if (included.length === 0) {
    return {
      peers: [],
      cohort: (suggestion.members ?? []).map((member) => ({
        companyId: member.company_id,
        ticker: member.ticker ?? "",
        name: member.name ?? "",
        sector: member.sector ?? "",
        included: member.included,
        reasons: member.reasons ?? [],
        criteria: (member.criteria ?? []).map((criterion) => ({
          criterion: criterion.criterion,
          status: criterion.status,
          detail: criterion.detail ?? "",
        })),
      })),
      selectionMode: "automatic",
      professional: null,
    };
  }
  return runPeerComparisonByIds(target.company_id, included, "automatic");
}

/**
 * Real macro numbers (US Treasury / BLS / BEA through the backend macro
 * adapter): GET /api/v1/acquisition/macro. Per-indicator failures come
 * back in `unavailable` with stable reason codes; only a whole-request
 * failure throws. The payload is runtime-validated and fails closed.
 *
 * One in-flight request is shared by concurrent callers and there is
 * no automatic retry: blind retries would queue behind the backend
 * macro cache lock. A user pressing Retry starts one fresh request.
 */
let macroInflight: Promise<MacroData> | null = null;

export function getMacro(): Promise<MacroData> {
  if (macroInflight) return macroInflight;
  const promise = (async (): Promise<MacroData> => {
    const res = await requestJson<unknown>(
      "/api/v1/acquisition/macro",
      { method: "GET" },
      { retry: false },
    );
    try {
      return parseMacroPayload(res);
    } catch {
      throw new ApiError(UNREADABLE_RESPONSE, 200);
    }
  })();
  macroInflight = promise;
  const forget = () => {
    if (macroInflight === promise) macroInflight = null;
  };
  promise.then(forget, forget);
  return promise;
}

/**
 * Labelling for the latest stored end-of-day price data:
 * GET /api/v1/acquisition/companies/{id}/price. Returns as-of date,
 * provider, currency and staleness only — the raw close is dropped by
 * the parser even if an older backend still sends it, and is never
 * displayed. No stored bar (provider unconfigured, no key, or nothing
 * ingested yet) is a 404 and returns null; any other failure throws
 * so the screen can show its distinct price-error state.
 */
export async function getLatestPriceInfo(companyId: string): Promise<LatestPriceInfo | null> {
  try {
    const res = await requestJson<unknown>(
      `/api/v1/acquisition/companies/${encodeURIComponent(companyId)}/price`,
      { method: "GET" },
    );
    try {
      return parseLatestPricePayload(res);
    } catch {
      throw new ApiError(UNREADABLE_RESPONSE, 200);
    }
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) {
      return null;
    }
    throw err;
  }
}

/**
 * OBS-001 filing-event evidence for a company:
 * GET /api/v1/acquisition/companies/{id}/filing-events. Dated
 * observation only (no score, no advice). The parser fails closed on
 * any shape that could read as "none found" without a checked range;
 * failures throw so the tile shows its distinct error state.
 */
export async function getFilingEvents(companyId: string): Promise<FilingEventCheck> {
  const res = await requestJson<unknown>(
    `/api/v1/acquisition/companies/${encodeURIComponent(companyId)}/filing-events`,
    { method: "GET" },
  );
  try {
    return parseFilingEventsPayload(res);
  } catch {
    throw new ApiError(UNREADABLE_RESPONSE, 200);
  }
}

/**
 * Source cards with honest status. Card copy lives in i18n
 * (sources.cards.*, keyed by stable card id). Status comes from the
 * backend health/config payload when it reports per-source
 * configuration; otherwise key-dependent sources read "built — key
 * needed" and only keyless SEC EDGAR reads live. 13F, Form 4 and
 * headline tone wait for approval (D67, D81) and stay planned.
 */
export async function getSources(): Promise<SourceInfo[]> {
  const copy = i18n.getResourceBundle(i18n.language, "translation") as
    { sources?: { cards?: Omit<SourceInfo, "status">[] } } | undefined;
  const cards = copy?.sources?.cards ?? [];
  let config = new Map<string, SourceConfigValue>();
  try {
    config = sourceConfigFromHealth(await getHealth());
  } catch {
    // Health unreachable: fall back to the honest defaults above
    // rather than failing the whole sources screen.
    config = new Map();
  }
  return cards.map((card) => ({
    ...card,
    status: sourceStatusFor(card.id, config),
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
  signal?: AbortSignal,
): Promise<CompanySearchOutcome> {
  // No verified-only filter exists on the backend search endpoint: the
  // screen calls searchVerifiedCompanies for the verified-only filter.
  const found = await searchBackendCompanies(query, signal);
  return {
    results: found.companies
      .filter((company) => sector === null || company.sector === sector)
      .map(toSearchResult),
    degraded: found.degraded,
    notice: found.notice ?? null,
    noticeUr: found.notice_ur ?? null,
    state: found.state ?? "complete",
  };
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
  signal?: AbortSignal,
): Promise<CompanySearchOutcome> {
  const found = await searchBackendCompanies(query, signal);
  const candidates = found.companies
    .filter((company) => sector === null || company.sector === sector)
    .slice(0, 10);
  const checks = await Promise.all(
    candidates.map((company) => hasVerifiedReportForCompany(company, signal)),
  );
  return {
    results: candidates.filter((_, index) => checks[index]).map(toSearchResult),
    degraded: found.degraded,
    notice: found.notice ?? null,
    noticeUr: found.notice_ur ?? null,
    state: found.state ?? "complete",
  };
}

/** True when the backend already holds a built report for this company.
 * Never builds one: the verified-only toggle only filters, it never
 * starts an ingestion. Only a 404 means "no report": any other error
 * propagates so the screen can show its error state. */
async function hasVerifiedReportForCompany(
  company: BackendCompany,
  signal?: AbortSignal,
): Promise<boolean> {
  try {
    await fetchBackendReport(company.company_id, signal);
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

/**
 * Ask the assistant. With a ticker the question goes to that company's
 * verified analysis; without one it goes to the standalone assistant
 * (POST /api/v1/assistant/ask, company_id null), which answers
 * educational/methodology/product-help questions deterministically and
 * honestly asks for a company on a company-specific question. Both
 * paths require login and save to the asker's history.
 */
export async function askAssistant(
  question: string,
  language: "en" | "ur",
  ticker?: string,
  conversationId?: string,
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
  type AskResponse = {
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
    conversation?: {
      conversation_id: string;
      action: string;
      company_id: string | null;
      company_label: string | null;
      peer_company_ids: string[];
      period_year: number | null;
      topic: string | null;
      follow_ups: string[];
      tools_used: string[];
    } | null;
    follow_ups?: string[];
  };
  if (!ticker) {
    const data = await requestJson<AskResponse>("/api/v1/assistant/ask", {
      method: "POST",
      body: JSON.stringify({
        question,
        language,
        company_id: null,
        peer_company_ids: null,
        speak_answer: false,
        conversation_id: conversationId ?? null,
      }),
    });
    return { ...mapAssistantAnswer(data), isAdvice: false };
  }
  const company = await resolveBackendCompany(ticker);
  const data = await requestJson<AskResponse>(
    `/api/v1/assistant/companies/${encodeURIComponent(company.company_id)}/ask`,
    {
      method: "POST",
      body: JSON.stringify({
        question,
        language,
        peer_company_ids: null,
        speak_answer: false,
        conversation_id: conversationId ?? null,
      }),
    },
  );
  return { ...mapAssistantAnswer(data), isAdvice: false };
}

/**
 * Transcribe a recorded voice question WITHOUT asking it:
 * POST /api/v1/assistant/transcribe (company-free). The
 * transcript is shown editable and only sent (through askAssistant)
 * when the user confirms — nothing is asked unseen. Advice wording
 * in the transcript gets the same fixed reply at send time, through
 * askAssistant's guard. No automatic retry: audio is never re-sent
 * blindly after a timeout.
 */
export async function deleteAssistantHistoryEntry(entryId: string): Promise<void> {
  await requestJson(`/api/v1/assistant/history/${encodeURIComponent(entryId)}`, {
    method: "DELETE",
  });
}

export async function transcribeVoice(audioBase64: string, language: "en" | "ur"): Promise<string> {
  const data = await requestJson<{ transcript?: unknown; text?: unknown; question?: unknown }>(
    "/api/v1/assistant/transcribe",
    {
      method: "POST",
      body: JSON.stringify({ audio_base64: audioBase64, language }),
    },
  );
  const transcript = [data.transcript, data.text, data.question].find(
    (value): value is string => typeof value === "string" && value.trim() !== "",
  );
  if (transcript === undefined) {
    throw new ApiError(UNREADABLE_RESPONSE, 200);
  }
  return transcript;
}

/** A plain-words explanation of a company's verified figures, with
 * the honest mode: written by the model provider and verified, built
 * deterministically from the figures, or declined. */
export interface CompanyExplanation {
  text: string;
  mode: "llm_verified" | "deterministic_fallback" | "scope_declined";
  verifierPassed: boolean;
}

/**
 * Explain a company's report on explicit user action only (never on
 * mount — D79 stands; the summary lines stay deterministic):
 * POST /api/v1/explain/companies/{id}/reports. No automatic retry.
 */
export async function explainCompany(companyId: string): Promise<CompanyExplanation> {
  const data = await requestJson<components["schemas"]["VerifiedExplanation"]>(
    `/api/v1/explain/companies/${encodeURIComponent(companyId)}/reports`,
    { method: "POST", body: JSON.stringify({ question: null }) },
  );
  if (typeof data.answer_text !== "string" || data.answer_text.trim() === "") {
    throw new ApiError(UNREADABLE_RESPONSE, 200);
  }
  return {
    text: data.answer_text,
    mode: data.mode,
    verifierPassed:
      data.mode !== "scope_declined" && (data.claims ?? []).every((claim) => claim.supported),
  };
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

/**
 * Download the evidence bundle for one saved report snapshot (T7).
 * The endpoint requires login (saved-analysis rule); the file carries
 * figures, formulas, inputs and provenance — never the raw close and
 * never user data. A non-OK response throws the standard ApiError so
 * the screen can show the backend's own bilingual message.
 */
export async function downloadEvidenceBundle(
  companyId: string,
  reportId: string,
  format: "json" | "csv" | "pdf" | "xlsx",
): Promise<void> {
  const language = i18n.language?.startsWith("ur") ? "ur" : "en";
  const path =
    `/api/v1/evidence/companies/${encodeURIComponent(companyId)}` +
    `/reports/${encodeURIComponent(reportId)}/export.${format}` +
    (format === "pdf" || format === "xlsx" ? `?language=${language}` : "");
  let response: Response;
  try {
    response = await fetch(path, { method: "GET", credentials: "include" });
  } catch {
    throw new ApiError(NETWORK_ERROR, 0);
  }
  if (!response.ok) {
    if (response.status === 401) {
      unauthorizedHandler?.();
    }
    throw new ApiError((await parseJsonBody(response)) as ApiErrorShape, response.status);
  }
  const blob = await response.blob();
  const disposition = response.headers.get("content-disposition") ?? "";
  const rawFilename = /filename="([^"]+)"/.exec(disposition)?.[1] ?? `evidence-bundle.${format}`;
  // Never let a server-supplied name carry path separators.
  const filename = rawFilename.split(/[\\/]/).pop()?.trim() || `evidence-bundle.${format}`;
  const url = URL.createObjectURL(blob);
  try {
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
  } finally {
    URL.revokeObjectURL(url);
  }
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

export async function getHealth(signal?: AbortSignal): Promise<Record<string, unknown>> {
  return requestJson<Record<string, unknown>>(
    "/api/v1/health",
    { method: "GET" },
    // A caller-timed-out health check must not retry behind the UI.
    { signal, retry: signal ? false : undefined },
  );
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

/** Own API keys, metadata only (FR-22.4): GET /api/v1/auth/api-keys. */
export interface ApiKeyMetadata {
  id: string;
  name: string;
  key_prefix: string;
  created_at: string;
  last_used_at: string | null;
  revoked_at: string | null;
}

export async function listApiKeys(): Promise<ApiKeyMetadata[]> {
  const res = await requestJson<{ keys?: ApiKeyMetadata[] }>("/api/v1/auth/api-keys", {
    method: "GET",
  });
  return res.keys ?? [];
}

/** Create an API key; plaintext returned exactly once, never stored. */
export async function createApiKey(name: string): Promise<{ apiKey: string; key: ApiKeyMetadata }> {
  const res = await requestJson<{ api_key: string; key: ApiKeyMetadata }>("/api/v1/auth/api-keys", {
    method: "POST",
    body: JSON.stringify({ name }),
  });
  return { apiKey: res.api_key, key: res.key };
}

/** Revoke one of the caller's own API keys. */
export async function revokeApiKey(keyId: string): Promise<void> {
  await requestJson(`/api/v1/auth/api-keys/${encodeURIComponent(keyId)}`, { method: "DELETE" });
}
