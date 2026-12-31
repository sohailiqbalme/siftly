import type { components } from "@siftly/api-types";
import { normalizeLanguage } from "@siftly/i18n";
import { API_BASE_URL } from "./config";
import { parseMacroPayload, type MacroData } from "@siftly/shared";

export type { MacroData, MacroIndicator, MacroUnavailable } from "@siftly/shared";

export { API_BASE_URL } from "./config";

export type Company = components["schemas"]["Company"];
type CompanySearchResponse = components["schemas"]["CompanySearchResponse"];

/**
 * One company search, whole: the companies plus the backend's
 * degraded-search state. `degraded` is true when part of the search
 * could not be checked, so `companies` may be incomplete; `notice`
 * (English) and `noticeUr` (Urdu) say what is missing. Both notices
 * are null when the search ran in full.
 */
export type CompanySearchState = "complete" | "no_match" | "degraded" | "degraded_no_match";

export interface CompanySearchOutcome {
  companies: Company[];
  degraded: boolean;
  notice: string | null;
  noticeUr: string | null;
  /** Explicit honest state (QA-S3-06): degraded_no_match never means
   * "no such company". */
  state: CompanySearchState;
}
export type MetricResult = components["schemas"]["MetricResult"];
export type ChartSeries = components["schemas"]["ChartSeries"];
export type RiskFinding = components["schemas"]["RiskFinding-Output"];
export type ThresholdDistance = components["schemas"]["ThresholdDistance-Output"];
export type PeerComparison = components["schemas"]["PeerComparison"];
export type PeerMetricComparison = components["schemas"]["PeerMetricComparison"];
export type CompanyReport = components["schemas"]["CompanyReport"];
export type PeerSuggestion = components["schemas"]["PeerSuggestion"];
export type ProfessionalComparison = components["schemas"]["ProfessionalComparison"];
export type Evidence = components["schemas"]["Evidence"];
export type VerifiedExplanation = components["schemas"]["VerifiedExplanation"];
export type AssistantAnswer = components["schemas"]["AssistantAnswer"];
export type AssistantHistoryEntry = components["schemas"]["AssistantHistoryEntry"];

// TODO(supervisor): the production API base URL for a real device. The
// development default reaches the backend from an emulator or a browser;
// see api/config.ts for the override point and the emulator-only limit.

export interface ApiErrorShape {
  error: string;
  message: string;
  message_ur?: string;
  request_id?: string;
}

/** One error type for every M9 API call, following the auth client shape. */
export class ApiError extends Error {
  readonly code: string;
  readonly messageUr: string;
  readonly requestId: string;
  readonly status: number;

  constructor(payload: ApiErrorShape, status: number) {
    super(payload.message);
    this.code = payload.error;
    this.messageUr = payload.message_ur ?? payload.message;
    this.requestId = payload.request_id ?? "-";
    this.status = status;
  }

  localizedMessage(language: string | undefined): string {
    return normalizeLanguage(language) === "ur" && this.messageUr ? this.messageUr : this.message;
  }
}

const UNREADABLE_RESPONSE: ApiErrorShape = {
  error: "invalid_response",
  message: "The server returned a response that could not be read.",
  message_ur: "سرور کا جواب پڑھا نہیں جا سکا۔",
};

const NETWORK_ERROR: ApiErrorShape = {
  error: "network_error",
  message: "The server could not be reached. Please try again.",
  message_ur: "سرور تک نہیں پہنچ سکا۔ براہ کرم دوبارہ کوشش کریں۔",
};

async function parseJsonBody(response: Response): Promise<unknown> {
  try {
    return (await response.json()) as unknown;
  } catch {
    throw new ApiError(UNREADABLE_RESPONSE, response.status);
  }
}

async function requestJson<T>(path: string, init: RequestInit): Promise<T> {
  let response: Response;
  try {
    // Every outside call has a timeout (FR-24.6): an aborted request is a
    // network error, same as an unreachable server.
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        ...(init.headers ?? {}),
      },
      signal: AbortSignal.timeout(30_000),
    });
  } catch {
    throw new ApiError(NETWORK_ERROR, 0);
  }
  const body = (await parseJsonBody(response)) as T | ApiErrorShape;
  if (!response.ok) {
    throw new ApiError(body as ApiErrorShape, response.status);
  }
  return body as T;
}

function companyPath(companyId: string): string {
  return `/api/v1/analysis/companies/${encodeURIComponent(companyId)}`;
}

/**
 * Candidate tickers by sector — the same existing acquisition endpoint
 * the web tape and companies list read. Tickers only; figures still come
 * from each company's own report endpoints.
 */
export async function fetchCandidateTickers(): Promise<string[]> {
  const res = await requestJson<{
    prototype_test_set: string[];
    sectors: Record<string, string[]>;
  }>("/api/v1/acquisition/companies/candidates", { method: "GET" });
  return Object.values(res.sectors).flat();
}

export async function searchCompanies(query: string): Promise<CompanySearchOutcome> {
  const res = await requestJson<CompanySearchResponse>(
    `/api/v1/acquisition/companies/search?q=${encodeURIComponent(query)}`,
    { method: "GET" },
  );
  // The degraded notice fields are normalised, never dropped: a
  // missing or non-string value reads as null, so screens render a
  // notice only when the backend actually sent one (BUG-02).
  const companies = res.companies ?? [];
  const degraded = res.degraded === true;
  return {
    companies,
    degraded,
    notice: typeof res.notice === "string" ? res.notice : null,
    noticeUr: typeof res.notice_ur === "string" ? res.notice_ur : null,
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

export async function fetchMetrics(companyId: string): Promise<MetricResult[]> {
  return requestJson<MetricResult[]>(companyPath(companyId), { method: "GET" });
}

export async function fetchFindings(companyId: string): Promise<RiskFinding[]> {
  return requestJson<RiskFinding[]>(`/api/v1/risk/companies/${encodeURIComponent(companyId)}`, {
    method: "GET",
  });
}

export async function fetchPeerComparison(companyId: string): Promise<PeerComparison> {
  return requestJson<PeerComparison>(`/api/v1/peers/companies/${encodeURIComponent(companyId)}`, {
    method: "GET",
  });
}

export async function fetchPeerSuggestions(companyId: string): Promise<Company[]> {
  return requestJson<Company[]>(
    `/api/v1/peers/companies/${encodeURIComponent(companyId)}/suggestions`,
    { method: "GET" },
  );
}

export async function fetchPeerSuggestionsDetailed(companyId: string): Promise<PeerSuggestion> {
  return requestJson<PeerSuggestion>(
    `/api/v1/peers/companies/${encodeURIComponent(companyId)}/suggestions/detailed`,
    { method: "GET" },
  );
}

export async function runPeerComparison(
  companyId: string,
  peerCompanyIds: string[],
  selectionMode: "manual" | "automatic",
): Promise<PeerComparison> {
  const res = await requestJson<{ comparison: PeerComparison }>(
    `/api/v1/peers/companies/${encodeURIComponent(companyId)}`,
    {
      method: "POST",
      body: JSON.stringify({
        peer_company_ids: peerCompanyIds,
        selection_mode: selectionMode,
      }),
    },
  );
  return res.comparison;
}

export async function fetchProfessionalComparison(
  companyId: string,
  peerCompanyIds: string[],
): Promise<ProfessionalComparison> {
  return requestJson<ProfessionalComparison>(
    `/api/v1/peers/companies/${encodeURIComponent(companyId)}/professional`,
    { method: "POST", body: JSON.stringify({ peer_company_ids: peerCompanyIds }) },
  );
}

export async function fetchReport(companyId: string): Promise<CompanyReport> {
  return requestJson<CompanyReport>(`/api/v1/evidence/companies/${encodeURIComponent(companyId)}`, {
    method: "GET",
  });
}

export async function fetchFigureEvidence(
  companyId: string,
  reportId: string,
  figureId: string,
): Promise<Evidence> {
  return requestJson<Evidence>(
    `/api/v1/evidence/companies/${encodeURIComponent(companyId)}/reports/${encodeURIComponent(reportId)}/figures/${encodeURIComponent(figureId)}`,
    { method: "GET" },
  );
}

export async function explainReport(
  companyId: string,
  question?: string,
): Promise<VerifiedExplanation> {
  return requestJson<VerifiedExplanation>(
    `/api/v1/explain/companies/${encodeURIComponent(companyId)}/reports`,
    { method: "POST", body: JSON.stringify({ question: question ?? null }) },
  );
}

export async function explainFinding(
  companyId: string,
  ruleId: string,
  question?: string,
): Promise<VerifiedExplanation> {
  return requestJson<VerifiedExplanation>(
    `/api/v1/explain/companies/${encodeURIComponent(companyId)}/findings/${encodeURIComponent(ruleId)}`,
    { method: "POST", body: JSON.stringify({ question: question ?? null }) },
  );
}

export async function askQuestion(
  companyId: string,
  input: {
    question: string;
    language: "en" | "ur";
    speakAnswer: boolean;
    peerCompanyIds?: string[];
    conversationId?: string;
  },
): Promise<AssistantAnswer> {
  return requestJson<AssistantAnswer>(
    `/api/v1/assistant/companies/${encodeURIComponent(companyId)}/ask`,
    {
      method: "POST",
      body: JSON.stringify({
        question: input.question,
        language: input.language,
        peer_company_ids: input.peerCompanyIds ?? null,
        speak_answer: input.speakAnswer,
        conversation_id: input.conversationId ?? null,
      }),
    },
  );
}

/**
 * Standalone (no-company) ask (P09-007): POST /api/v1/assistant/ask with
 * company_id null. The backend answers educational/methodology/product-help
 * questions deterministically in English/Urdu (Roman Urdu included),
 * honestly asks for a company on a company-specific question, and declines
 * advice/prediction questions (scope_declined) — no LLM, no company figure,
 * no advice. The answer is saved to history with a null company_id.
 */
export async function askStandaloneQuestion(input: {
  question: string;
  language: "en" | "ur";
  conversationId?: string;
}): Promise<AssistantAnswer> {
  return requestJson<AssistantAnswer>("/api/v1/assistant/ask", {
    method: "POST",
    body: JSON.stringify({
      question: input.question,
      language: input.language,
      company_id: null,
      peer_company_ids: null,
      speak_answer: false,
      conversation_id: input.conversationId ?? null,
    }),
  });
}

/** Delete one of the caller's own history entries (owner-only). */
export async function deleteHistoryEntry(entryId: string): Promise<void> {
  await requestJson(`/api/v1/assistant/history/${encodeURIComponent(entryId)}`, {
    method: "DELETE",
  });
}

/**
 * Transcribe a recorded voice question WITHOUT asking it (the
 * transcript is shown editable and sent through askQuestion only when
 * the user confirms). Native recording is not in this build yet, so
 * no screen calls this today; the contract is ready for it. Audio is
 * never re-sent blindly after a timeout.
 */
export async function transcribeVoice(input: {
  audioBase64: string;
  language: "en" | "ur";
}): Promise<string> {
  const data = await requestJson<{ transcript?: unknown; text?: unknown; question?: unknown }>(
    "/api/v1/assistant/transcribe",
    {
      method: "POST",
      body: JSON.stringify({ audio_base64: input.audioBase64, language: input.language }),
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

export async function fetchHistory(limit = 20, offset = 0): Promise<AssistantHistoryEntry[]> {
  return requestJson<AssistantHistoryEntry[]>(
    `/api/v1/assistant/history?limit=${limit}&offset=${offset}`,
    { method: "GET" },
  );
}

export async function fetchHistoryEntry(entryId: string): Promise<AssistantHistoryEntry> {
  return requestJson<AssistantHistoryEntry>(
    `/api/v1/assistant/history/${encodeURIComponent(entryId)}`,
    { method: "GET" },
  );
}

/**
 * Real macro numbers (BLS / BEA / Treasury): GET
 * /api/v1/acquisition/macro, runtime-validated, reason codes only.
 * One in-flight request is shared; there is no automatic retry, so
 * retries never queue behind the backend macro cache lock.
 */
let macroInflight: Promise<MacroData> | null = null;

export function fetchMacro(): Promise<MacroData> {
  if (macroInflight) return macroInflight;
  const promise = (async (): Promise<MacroData> => {
    const res = await requestJson<unknown>("/api/v1/acquisition/macro", { method: "GET" });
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

/** Backend health/config payload, for honest source-card status. */
export async function fetchHealth(): Promise<Record<string, unknown>> {
  return requestJson<Record<string, unknown>>("/health", { method: "GET" });
}

/* ------------------------------------------------------------------ */
/* Slice-4 parity: statements, filing events, report export, history  */
/* retention/export, API keys and admin users — existing backend      */
/* contracts only (no new endpoints, no invented data).               */
/* ------------------------------------------------------------------ */

export type FinancialStatement = components["schemas"]["FinancialStatement"];
export type FilingEventCheck = components["schemas"]["FilingEventCheck"];
export type ApiKeyMetadata = components["schemas"]["ApiKeyMetadataResponse"];
export type HistoryRetention = components["schemas"]["HistoryRetentionResponse"];

/** Stored canonical statements for a company (FR-2 surface). */
export async function fetchStatements(companyId: string): Promise<FinancialStatement[]> {
  const res = await requestJson<{ statements?: FinancialStatement[] }>(
    `/api/v1/acquisition/companies/${encodeURIComponent(companyId)}/statements`,
    { method: "GET" },
  );
  return res.statements ?? [];
}

/** Dated filing-event check (OBS-001); not_available stays honest. */
export async function fetchFilingEvents(companyId: string): Promise<FilingEventCheck> {
  return requestJson<FilingEventCheck>(
    `/api/v1/acquisition/companies/${encodeURIComponent(companyId)}/filing-events`,
    { method: "GET" },
  );
}

export interface DownloadedExport {
  filename: string;
  contentType: string;
  byteLength: number;
  /** Text body for json/csv; null for binary pdf/xlsx. */
  text: string | null;
  /** Base64 body for binary formats, for the OS share sheet. */
  base64: string | null;
}

function bytesToBase64(bytes: Uint8Array): string {
  let binary = "";
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunk));
  }
  return btoa(binary);
}

async function downloadExport(path: string, fallbackName: string): Promise<DownloadedExport> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method: "GET",
      credentials: "include",
      signal: AbortSignal.timeout(30_000),
    });
  } catch {
    throw new ApiError(NETWORK_ERROR, 0);
  }
  if (!response.ok) {
    throw new ApiError((await parseJsonBody(response)) as ApiErrorShape, response.status);
  }
  const buffer = await response.arrayBuffer();
  const bytes = new Uint8Array(buffer);
  const contentType = response.headers.get("content-type") ?? "application/octet-stream";
  const disposition = response.headers.get("content-disposition") ?? "";
  const rawFilename = /filename="([^"]+)"/.exec(disposition)?.[1] ?? fallbackName;
  const filename = rawFilename.split(/[\\/]/).pop()?.trim() || fallbackName;
  const isText = /json|csv|text/.test(contentType) || /\.(json|csv)$/.test(filename);
  return {
    filename,
    contentType,
    byteLength: bytes.byteLength,
    text: isText ? new TextDecoder().decode(bytes) : null,
    base64: isText ? null : bytesToBase64(bytes),
  };
}

/** Report evidence-bundle export (login required, same as web). */
export async function fetchReportExport(
  companyId: string,
  reportId: string,
  format: "json" | "csv" | "pdf" | "xlsx",
  language: "en" | "ur",
): Promise<DownloadedExport> {
  const query = format === "pdf" || format === "xlsx" ? `?language=${language}` : "";
  return downloadExport(
    `/api/v1/evidence/companies/${encodeURIComponent(companyId)}` +
      `/reports/${encodeURIComponent(reportId)}/export.${format}${query}`,
    `company-report.${format}`,
  );
}

/** Own assistant-history export.json (owner only, minimised). */
export async function fetchHistoryExport(): Promise<DownloadedExport> {
  return downloadExport("/api/v1/assistant/history/export.json", "assistant-history.json");
}

/** Apply the (provisional) retention policy to own history. */
export async function runHistoryRetention(): Promise<HistoryRetention> {
  return requestJson<HistoryRetention>("/api/v1/assistant/history/retention/run", {
    method: "POST",
  });
}

/** Own API keys, metadata only (FR-22.4). */
export async function listApiKeys(): Promise<ApiKeyMetadata[]> {
  const res = await requestJson<{ keys?: ApiKeyMetadata[] }>("/api/v1/auth/api-keys", {
    method: "GET",
  });
  return res.keys ?? [];
}

/** Create an API key; the plaintext is returned exactly once. */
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

export type AdminUser = components["schemas"]["User"];

/** Admin user list (FR-19.8, Admin role only; backend enforces). */
export async function adminListUsers(limit = 50, offset = 0): Promise<AdminUser[]> {
  const res = await requestJson<{ users?: AdminUser[] }>(
    `/api/v1/auth/users?limit=${limit}&offset=${offset}`,
    { method: "GET" },
  );
  return res.users ?? [];
}

/** Disable a user and revoke their sessions (Admin role only). */
export async function adminDisableUser(userId: string): Promise<AdminUser> {
  const res = await requestJson<{ user: AdminUser }>(
    `/api/v1/auth/users/${encodeURIComponent(userId)}/disable`,
    { method: "POST" },
  );
  return res.user;
}
