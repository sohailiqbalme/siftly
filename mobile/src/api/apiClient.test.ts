import { afterEach, describe, expect, test, vi } from "vitest";
import {
  ApiError,
  askQuestion,
  askStandaloneQuestion,
  fetchMacro,
  transcribeVoice,
  explainFinding,
  explainReport,
  fetchFigureEvidence,
  fetchFindings,
  fetchHistory,
  fetchHistoryEntry,
  fetchMetrics,
  fetchPeerComparison,
  fetchPeerSuggestions,
  fetchReport,
  searchCompanies,
  fetchStatements,
  fetchFilingEvents,
  fetchReportExport,
  fetchHistoryExport,
  runHistoryRetention,
  listApiKeys,
  createApiKey,
  revokeApiKey,
  adminListUsers,
  adminDisableUser,
  type ApiErrorShape,
} from "./apiClient";

const testCompany = {
  company_id: "test-company-1",
  name: "TEST Company",
  sector: "TEST sector",
  market_code: "TEST",
  fiscal_year_end_month: 12,
  contract_version: "1.0.0",
};

const testEvidence = {
  source: "TEST filing",
  filing_or_field: "TEST-10K",
  formula: "TEST formula",
  inputs: { revenue: "1000" },
  timestamp: "2026-12-09T00:00:00Z",
  version: "1.0.0",
  result: "0.111111",
  output_label: "system_calculated",
  contract_version: "1.0.0",
};

const testMetric = {
  metric_id: "gross_margin",
  name: "Gross margin",
  company_id: "test-company-1",
  period_end: "2025-12-31",
  status: "computed",
  value: "0.400000",
  unit: "ratio",
  reason: "",
  version: "1.0.0",
  evidence: testEvidence,
  contract_version: "1.0.0",
};

const testExplanation = {
  answer_text: "TEST explanation with no numbers.",
  mode: "deterministic_fallback",
  language: "en",
  claims: [],
  cited_evidence: [testEvidence],
  generated_at: "2026-12-09T00:00:00Z",
  notice_key: "app.educationalNotice",
  contract_version: "1.0.0",
};

const testAnswer = {
  answer: testExplanation,
  history_id: "hist-1",
  input_method: "typed",
  speak_text: null,
  audio_base64: null,
  contract_version: "1.0.0",
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status });
}

function errorBody(overrides: Partial<ApiErrorShape> = {}): ApiErrorShape {
  return {
    error: "not_found",
    message: "Not found.",
    message_ur: "نہیں ملا۔",
    request_id: "req-test",
    ...overrides,
  };
}

describe("ApiError", () => {
  test("keeps the status and the Urdu message", () => {
    const err = new ApiError(errorBody(), 404);
    expect(err.code).toBe("not_found");
    expect(err.status).toBe(404);
    expect(err.requestId).toBe("req-test");
    expect(err.localizedMessage("ur")).toBe("نہیں ملا۔");
    expect(err.localizedMessage("en")).toBe("Not found.");
  });
});

describe("searchCompanies", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  test("returns the companies from the search response", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(jsonResponse({ companies: [testCompany] }));
    const outcome = await searchCompanies("TEST");
    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:8000/api/v1/acquisition/companies/search?q=TEST",
      expect.objectContaining({ method: "GET", credentials: "include" }),
    );
    expect(outcome).toEqual({
      companies: [testCompany],
      degraded: false,
      notice: null,
      noticeUr: null,
      state: "complete",
    });
  });

  test("keeps the degraded bilingual notice instead of dropping it", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      jsonResponse({
        companies: [testCompany],
        degraded: true,
        notice: "Part of the search could not be checked. Results may be incomplete.",
        notice_ur: "تلاش کا کچھ حصہ جانچا نہیں جا سکا۔ نتائج نامکمل ہو سکتے ہیں۔",
      }),
    );
    const outcome = await searchCompanies("TEST");
    expect(outcome.degraded).toBe(true);
    expect(outcome.notice).toBe(
      "Part of the search could not be checked. Results may be incomplete.",
    );
    expect(outcome.noticeUr).toBe("تلاش کا کچھ حصہ جانچا نہیں جا سکا۔ نتائج نامکمل ہو سکتے ہیں۔");
    expect(outcome.companies).toEqual([testCompany]);
    expect(outcome.state).toBe("degraded");
  });

  test("distinguishes degraded no-match from a true no-match (QA-S3-06)", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      jsonResponse({
        companies: [],
        degraded: true,
        state: "degraded_no_match",
        notice: "No saved company matches and the directory is unavailable.",
        notice_ur: "محفوظ کوئی کمپنی نہیں ملتی اور ڈائریکٹری دستیاب نہیں ہے۔",
      }),
    );
    const outcome = await searchCompanies("ZZZZ");
    expect(outcome.companies).toEqual([]);
    expect(outcome.state).toBe("degraded_no_match");
  });

  test("throws ApiError with the API code on an error response", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(jsonResponse(errorBody(), 404));
    await expect(searchCompanies("TEST")).rejects.toMatchObject({
      code: "not_found",
      status: 404,
    });
  });

  test("throws ApiError when the body cannot be read", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("not json", { status: 200 }));
    await expect(searchCompanies("TEST")).rejects.toMatchObject({
      code: "invalid_response",
    });
  });

  test("throws ApiError when the server cannot be reached", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("fetch failed"));
    await expect(searchCompanies("TEST")).rejects.toMatchObject({ code: "network_error" });
  });

  test("maps a timed-out request to the network error shape", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation((_input, init) => {
      const signal = (init as RequestInit | undefined)?.signal;
      expect(signal).toBeInstanceOf(AbortSignal);
      return Promise.reject(new DOMException("The operation timed out.", "TimeoutError"));
    });
    await expect(searchCompanies("TEST")).rejects.toMatchObject({ code: "network_error" });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});

describe("analysis fetchers", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  test("fetchMetrics returns the metric list", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(jsonResponse([testMetric]));
    const metrics = await fetchMetrics("test-company-1");
    expect(metrics).toHaveLength(1);
    expect(metrics[0]?.value).toBe("0.400000");
  });

  test("fetchFindings returns the findings list", async () => {
    const finding = {
      finding_id: "f-1",
      rule_id: "RULE-001",
      name: "Liquidity risk",
      company_id: "test-company-1",
      period_end: "2025-12-31",
      label: "risk_finding",
      triggered: true,
      threshold_version: "1.0.0",
      reason: "TEST reason",
      evidence: testEvidence,
      contract_version: "1.0.0",
    };
    vi.spyOn(globalThis, "fetch").mockResolvedValue(jsonResponse([finding]));
    const findings = await fetchFindings("test-company-1");
    expect(findings[0]?.rule_id).toBe("RULE-001");
  });

  test("fetchPeerComparison and fetchPeerSuggestions call the peer endpoints", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch");
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        comparison_id: "c-1",
        target_company_id: "test-company-1",
        comparisons: [],
        created_at: "2026-12-09T00:00:00Z",
        contract_version: "1.0.0",
      }),
    );
    fetchMock.mockResolvedValueOnce(jsonResponse([testCompany]));
    await fetchPeerComparison("test-company-1");
    await fetchPeerSuggestions("test-company-1");
    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      "http://127.0.0.1:8000/api/v1/peers/companies/test-company-1",
      expect.any(Object),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      "http://127.0.0.1:8000/api/v1/peers/companies/test-company-1/suggestions",
      expect.any(Object),
    );
  });

  test("fetchReport returns the report and fetchFigureEvidence encodes the figure id", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch");
    const report = {
      report_id: "r-1",
      company_id: "test-company-1",
      created_at: "2026-12-09T00:00:00Z",
      metrics: { status: "available", reason: "", results: [testMetric], chart_series: [] },
      findings: { status: "available", reason: "", findings: [] },
      peers: { status: "available", reason: "", comparison: null },
      data_quality: { status: "available", reason: "", provenance_complete: true },
      contract_version: "1.0.0",
    };
    fetchMock.mockResolvedValueOnce(jsonResponse(report));
    fetchMock.mockResolvedValueOnce(jsonResponse(testEvidence));
    const loaded = await fetchReport("test-company-1");
    expect(loaded.report_id).toBe("r-1");
    const evidence = await fetchFigureEvidence(
      "test-company-1",
      "r-1",
      "metric:gross_margin:2025-12-31",
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      "http://127.0.0.1:8000/api/v1/evidence/companies/test-company-1/reports/r-1/figures/metric%3Agross_margin%3A2025-12-31",
      expect.any(Object),
    );
    expect(evidence.source).toBe("TEST filing");
  });
});

describe("explain and assistant fetchers", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  test("explainReport and explainFinding post to the explain endpoints", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch");
    fetchMock.mockImplementation(() => Promise.resolve(jsonResponse(testExplanation)));
    const reportExplanation = await explainReport("test-company-1");
    expect(reportExplanation.answer_text).toContain("TEST explanation");
    const findingExplanation = await explainFinding("test-company-1", "RULE-001");
    expect(findingExplanation.notice_key).toBe("app.educationalNotice");
    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      "http://127.0.0.1:8000/api/v1/explain/companies/test-company-1/reports",
      expect.objectContaining({ method: "POST" }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      "http://127.0.0.1:8000/api/v1/explain/companies/test-company-1/findings/RULE-001",
      expect.objectContaining({ method: "POST" }),
    );
  });

  test("askQuestion posts the question with language and speak flag", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(jsonResponse(testAnswer));
    const answer = await askQuestion("test-company-1", {
      question: "What is the gross margin?",
      language: "en",
      speakAnswer: true,
    });
    expect(answer.history_id).toBe("hist-1");
    const body = JSON.parse(fetchMock.mock.calls[0]?.[1]?.body as string) as Record<
      string,
      unknown
    >;
    expect(body).toEqual({
      question: "What is the gross margin?",
      language: "en",
      peer_company_ids: null,
      speak_answer: true,
      conversation_id: null,
    });
  });

  test("askStandaloneQuestion posts company_id null to /assistant/ask (P09-007)", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(jsonResponse(testAnswer));
    const answer = await askStandaloneQuestion({
      question: "What is net margin?",
      language: "ur",
    });
    expect(answer.history_id).toBe("hist-1");
    expect(fetchMock.mock.calls[0]?.[0]).toBe("http://127.0.0.1:8000/api/v1/assistant/ask");
    const body = JSON.parse(fetchMock.mock.calls[0]?.[1]?.body as string) as Record<
      string,
      unknown
    >;
    expect(body).toEqual({
      question: "What is net margin?",
      language: "ur",
      company_id: null,
      peer_company_ids: null,
      speak_answer: false,
      conversation_id: null,
    });
  });

  test("transcribeVoice posts base64 audio to the transcribe endpoint only", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(jsonResponse({ transcript: "TEST transcript?" }));
    const transcript = await transcribeVoice({ audioBase64: "QUJD", language: "ur" });
    expect(transcript).toBe("TEST transcript?");
    expect(fetchMock.mock.calls[0]?.[0]).toContain("/assistant/transcribe");
    const body = JSON.parse(fetchMock.mock.calls[0]?.[1]?.body as string) as Record<
      string,
      unknown
    >;
    expect(body).toEqual({ audio_base64: "QUJD", language: "ur" });
  });

  test("fetchMacro maps reason codes and dedupes concurrent calls", async () => {
    const holder: { release: (() => void) | null } = { release: null };
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async () => {
      await new Promise<void>((resolve) => {
        holder.release = resolve;
      });
      return jsonResponse({
        indicators: [
          {
            id: "cpi_yoy",
            source: "BLS",
            value: "2.345",
            unit: "percent",
            period: "2026-11",
            observed_on: "2026-11-30",
            retrieved_at: "2026-12-12T00:00:00Z",
            derived: true,
          },
        ],
        unavailable: [{ id: "pce_yoy", source: "BEA", reason: "The BEA key is missing" }],
      });
    });
    const first = fetchMacro();
    const second = fetchMacro();
    expect(first).toBe(second);
    holder.release?.();
    const macro = await first;
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(macro.indicators[0].value).toBe("2.345");
    // English backend prose / env-var names never pass through.
    expect(macro.unavailable[0].reasonCode).toBe("unknown");
  });

  test("fetchHistory and fetchHistoryEntry call the history endpoints", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch");
    const entry = {
      id: "hist-1",
      user_id: "u-1",
      company_id: "test-company-1",
      question: "TEST question",
      input_method: "typed",
      language: "en",
      answer: testExplanation,
      created_at: "2026-12-09T00:00:00Z",
      contract_version: "1.0.0",
    };
    fetchMock.mockResolvedValueOnce(jsonResponse([entry]));
    fetchMock.mockResolvedValueOnce(jsonResponse(entry));
    const history = await fetchHistory();
    expect(history).toHaveLength(1);
    const one = await fetchHistoryEntry("hist-1");
    expect(one.question).toBe("TEST question");
    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      "http://127.0.0.1:8000/api/v1/assistant/history?limit=20&offset=0",
      expect.any(Object),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      "http://127.0.0.1:8000/api/v1/assistant/history/hist-1",
      expect.any(Object),
    );
  });
});

describe("slice-4 parity clients", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  test("statements and filing events hit the existing endpoints", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch");
    fetchMock.mockResolvedValueOnce(jsonResponse({ company_id: "c1", statements: [] }));
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ status: "not_available", events: [], company_id: "c1" }),
    );
    expect(await fetchStatements("c1")).toEqual([]);
    expect((await fetchFilingEvents("c1")).status).toBe("not_available");
    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      "http://127.0.0.1:8000/api/v1/acquisition/companies/c1/statements",
      expect.any(Object),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      "http://127.0.0.1:8000/api/v1/acquisition/companies/c1/filing-events",
      expect.any(Object),
    );
  });

  test("report export downloads text and binary honestly", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch");
    fetchMock.mockResolvedValueOnce(
      new Response('{"ok":true}', {
        status: 200,
        headers: {
          "content-type": "application/json",
          "content-disposition": 'attachment; filename="company-report.json"',
        },
      }),
    );
    const json = await fetchReportExport("c1", "r1", "json", "en");
    expect(json.filename).toBe("company-report.json");
    expect(json.text).toBe('{"ok":true}');
    expect(json.byteLength).toBeGreaterThan(0);
    fetchMock.mockResolvedValueOnce(
      new Response(new Uint8Array([37, 80, 68, 70]), {
        status: 200,
        headers: { "content-type": "application/pdf" },
      }),
    );
    const pdf = await fetchReportExport("c1", "r1", "pdf", "ur");
    expect(pdf.text).toBeNull();
    expect(pdf.base64).toBeTruthy();
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      "http://127.0.0.1:8000/api/v1/evidence/companies/c1/reports/r1/export.pdf?language=ur",
      expect.any(Object),
    );
  });

  test("history export and retention use owner endpoints", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch");
    fetchMock.mockResolvedValueOnce(
      new Response('{"entries":[],"count":0}', {
        status: 200,
        headers: { "content-type": "application/json" },
      }),
    );
    expect((await fetchHistoryExport()).filename).toBe("assistant-history.json");
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ deleted: 2, kept: 3, retention_days: 365, provisional: true }),
    );
    expect((await runHistoryRetention()).deleted).toBe(2);
  });

  test("api keys and admin users use existing contracts", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch");
    const key = {
      id: "k1",
      name: "mine",
      key_prefix: "sk-test",
      created_at: "2027-01-01T00:00:00Z",
      last_used_at: null,
      revoked_at: null,
    };
    fetchMock.mockResolvedValueOnce(jsonResponse({ keys: [key] }));
    expect(await listApiKeys()).toEqual([key]);
    fetchMock.mockResolvedValueOnce(jsonResponse({ api_key: "secret-once", key }));
    expect((await createApiKey("mine")).apiKey).toBe("secret-once");
    fetchMock.mockResolvedValueOnce(jsonResponse({ message: "revoked" }));
    await revokeApiKey("k1");
    fetchMock.mockResolvedValueOnce(jsonResponse({ users: [] }));
    expect(await adminListUsers()).toEqual([]);
    fetchMock.mockResolvedValueOnce(jsonResponse({ user: { id: "u2", is_active: false } }));
    expect((await adminDisableUser("u2")).is_active).toBe(false);
  });
});
