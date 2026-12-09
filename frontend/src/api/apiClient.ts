import type { components } from "@siftly/api-types";
import { normalizeLanguage } from "@siftly/i18n";

export type Company = components["schemas"]["Company"];
export type CandidateListResponse = components["schemas"]["CandidateListResponse"];
export type IngestionResponse = components["schemas"]["IngestionResponse"];
export type MetricResult = components["schemas"]["MetricResult"];
export type ChartSeries = components["schemas"]["ChartSeries"];
export type RiskFinding = components["schemas"]["RiskFinding"];
export type PeerComparison = components["schemas"]["PeerComparison"];
export type PeerMetricComparison = components["schemas"]["PeerMetricComparison"];
export type CompanyReport = components["schemas"]["CompanyReport"];
export type Evidence = components["schemas"]["Evidence"];
export type VerifiedExplanation = components["schemas"]["VerifiedExplanation"];
export type AssistantAnswer = components["schemas"]["AssistantAnswer"];
export type AssistantHistoryEntry = components["schemas"]["AssistantHistoryEntry"];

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
    response = await fetch(path, {
      ...init,
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        ...(init.headers ?? {}),
      },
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

export async function searchCompanies(query: string): Promise<Company[]> {
  const res = await requestJson<{ companies: Company[] }>(
    `/api/v1/acquisition/companies/search?q=${encodeURIComponent(query)}`,
    { method: "GET" },
  );
  return res.companies;
}

export async function fetchCandidates(): Promise<CandidateListResponse> {
  return requestJson<CandidateListResponse>("/api/v1/acquisition/companies/candidates", {
    method: "GET",
  });
}

export async function ingestCompany(ticker: string): Promise<IngestionResponse> {
  // Only the ticker is supplied; the backend defaults (US / United States /
  // USD / XNAS / NASDAQ) fill the remaining IngestionRequest fields.
  return requestJson<IngestionResponse>("/api/v1/acquisition/ingest", {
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

export async function fetchReport(companyId: string): Promise<CompanyReport> {
  return requestJson<CompanyReport>(`/api/v1/evidence/companies/${encodeURIComponent(companyId)}`, {
    method: "GET",
  });
}

export async function validateCompany(companyId: string): Promise<unknown> {
  return requestJson<unknown>(`/api/v1/validation/companies/${encodeURIComponent(companyId)}`, {
    method: "POST",
  });
}

export async function analyzeCompany(companyId: string): Promise<MetricResult[]> {
  return requestJson<MetricResult[]>(companyPath(companyId), { method: "POST" });
}

export async function runRiskRules(companyId: string): Promise<RiskFinding[]> {
  return requestJson<RiskFinding[]>(`/api/v1/risk/companies/${encodeURIComponent(companyId)}`, {
    method: "POST",
  });
}

export async function comparePeers(
  companyId: string,
  peerCompanyIds: string[],
): Promise<{ snapshot_id: string; comparison: PeerComparison }> {
  return requestJson<{ snapshot_id: string; comparison: PeerComparison }>(
    `/api/v1/peers/companies/${encodeURIComponent(companyId)}`,
    {
      method: "POST",
      body: JSON.stringify({ peer_company_ids: peerCompanyIds }),
    },
  );
}

export async function buildCompanyReport(
  companyId: string,
): Promise<{ snapshot_id: string; report: CompanyReport }> {
  return requestJson<{ snapshot_id: string; report: CompanyReport }>(
    `/api/v1/evidence/companies/${encodeURIComponent(companyId)}`,
    { method: "POST" },
  );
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
      }),
    },
  );
}

export async function askQuestionByVoice(
  companyId: string,
  input: { audioBase64: string; language: "en" | "ur"; peerCompanyIds?: string[] },
): Promise<AssistantAnswer> {
  return requestJson<AssistantAnswer>(
    `/api/v1/assistant/companies/${encodeURIComponent(companyId)}/voice`,
    {
      method: "POST",
      body: JSON.stringify({
        audio_base64: input.audioBase64,
        language: input.language,
        peer_company_ids: input.peerCompanyIds ?? null,
      }),
    },
  );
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
