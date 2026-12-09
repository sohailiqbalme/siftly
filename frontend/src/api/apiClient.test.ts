import { afterEach, describe, expect, test, vi } from "vitest";
import {
  ApiError,
  askQuestion,
  askQuestionByVoice,
  explainFinding,
  explainReport,
  fetchCandidates,
  fetchFigureEvidence,
  fetchFindings,
  fetchHistory,
  fetchHistoryEntry,
  fetchMetrics,
  fetchPeerComparison,
  fetchPeerSuggestions,
  fetchReport,
  ingestCompany,
  searchCompanies,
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
    const companies = await searchCompanies("TEST");
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/acquisition/companies/search?q=TEST",
      expect.objectContaining({ method: "GET", credentials: "include" }),
    );
    expect(companies).toEqual([testCompany]);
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
});

describe("acquisition fetchers", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  test("fetchCandidates returns the candidate list", async () => {
    const candidates = {
      status: "proposed",
      prototype_test_set: ["AAPL", "MSFT"],
      sectors: { Technology: ["AAPL", "MSFT"] },
    };
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(jsonResponse(candidates));
    await expect(fetchCandidates()).resolves.toEqual(candidates);
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/acquisition/companies/candidates",
      expect.objectContaining({ method: "GET", credentials: "include" }),
    );
  });

  test("ingestCompany posts the ticker with the backend defaults", async () => {
    const ingestion = {
      company: testCompany,
      instrument: {
        instrument_id: "i-1",
        company_id: "test-company-1",
        ticker: "TEST",
        exchange_mic: "XNAS",
        currency: "USD",
        contract_version: "1.0.0",
      },
      statements_ingested: 3,
      statements_skipped_duplicate: 0,
      price_bars_ingested: 10,
      price_bars_skipped_duplicate: 0,
      data_quality: {
        company_id: "test-company-1",
        status: "complete",
        reason: "",
        version: "1.0.0",
        contract_version: "1.0.0",
      },
    };
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(jsonResponse(ingestion));
    await expect(ingestCompany("TEST")).resolves.toEqual(ingestion);
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/acquisition/ingest",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          ticker: "TEST",
          market_code: "US",
          market_name: "United States",
          currency: "USD",
          exchange_mic: "XNAS",
          exchange_name: "NASDAQ",
        }),
      }),
    );
  });

  test("ingestCompany throws ApiError with the API code on an error response", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(jsonResponse(errorBody(), 422));
    await expect(ingestCompany("BAD!")).rejects.toMatchObject({
      code: "not_found",
      status: 422,
    });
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
      "/api/v1/peers/companies/test-company-1",
      expect.any(Object),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      "/api/v1/peers/companies/test-company-1/suggestions",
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
      "/api/v1/evidence/companies/test-company-1/reports/r-1/figures/metric%3Agross_margin%3A2025-12-31",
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
      "/api/v1/explain/companies/test-company-1/reports",
      expect.objectContaining({ method: "POST" }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      "/api/v1/explain/companies/test-company-1/findings/RULE-001",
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
    });
  });

  test("askQuestionByVoice posts base64 audio", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(jsonResponse({ ...testAnswer, input_method: "spoken" }));
    const answer = await askQuestionByVoice("test-company-1", {
      audioBase64: "QUJD",
      language: "ur",
    });
    expect(answer.input_method).toBe("spoken");
    const body = JSON.parse(fetchMock.mock.calls[0]?.[1]?.body as string) as Record<
      string,
      unknown
    >;
    expect(body.audio_base64).toBe("QUJD");
    expect(body.language).toBe("ur");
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
      "/api/v1/assistant/history?limit=20&offset=0",
      expect.any(Object),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      "/api/v1/assistant/history/hist-1",
      expect.any(Object),
    );
  });
});
