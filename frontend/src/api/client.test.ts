import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import "../i18n";
import i18n from "../i18n";
import {
  ApiError,
  askAssistant,
  getAssistantHistory,
  getCompany,
  getMarket,
  getPeers,
  getSources,
  hasVerifiedReport,
  listCompanies,
  listSavedAnalyses,
  searchCompaniesV3,
} from "./client";

type RouteHandler = (url: string, init: RequestInit | undefined) => unknown;

function mockFetch(handler: RouteHandler) {
  return vi.fn(async (url: string, init?: RequestInit) => {
    const body = handler(url, init);
    if (body instanceof Error) throw body;
    return {
      ok: true,
      status: 200,
      json: async () => body,
    };
  });
}

function errorResponse(status: number, body: unknown) {
  return {
    ok: false,
    status,
    json: async () => body,
  };
}

/** Runs a promise that must reject and returns its error as an ApiError. */
async function captureError(promise: Promise<unknown>): Promise<ApiError> {
  try {
    await promise;
  } catch (err) {
    return err as ApiError;
  }
  throw new Error("Expected the promise to reject.");
}

const APPLE = {
  company_id: "c-aapl",
  name: "Apple",
  sector: "Technology",
  market_code: "US",
  fiscal_year_end_month: 9,
  external_ids: { ticker: "AAPL", sec_cik: "0000320193" },
  contract_version: "1.0.0",
};

const EMPTY_REPORT = {
  report_id: "r-1",
  company_id: "c-aapl",
  created_at: "2026-12-10T00:00:00Z",
  metrics: { status: "available", reason: "", results: [], chart_series: [] },
  findings: { status: "available", reason: "", results: [] },
  peers: { status: "available", reason: "", comparison: null },
  data_quality: { status: "available", reason: "", provenance_complete: true },
  contract_version: "1.0.0",
};

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    mockFetch(() => ({})),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("client", () => {
  test("lists candidate companies from the real backend", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch(() => ({
        prototype_test_set: ["AAPL"],
        sectors: { Technology: ["AAPL", "MSFT"], Financials: ["JPM"] },
      })),
    );
    const companies = await listCompanies();
    expect(companies).toEqual([
      { ticker: "AAPL", name: "AAPL", sector: "Technology" },
      { ticker: "MSFT", name: "MSFT", sector: "Technology" },
      { ticker: "JPM", name: "JPM", sector: "Financials" },
    ]);
  });

  test("retries once on a network error", async () => {
    const fetchMock = vi
      .fn()
      .mockRejectedValueOnce(new Error("network down"))
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => ({
          prototype_test_set: ["AAPL"],
          sectors: { Technology: ["AAPL"] },
        }),
      });
    vi.stubGlobal("fetch", fetchMock);
    const companies = await listCompanies();
    expect(companies).toHaveLength(1);
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  test("getCompany maps a real report and never invents a price", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch((url) => {
        if (url.includes("/acquisition/companies/search")) return { companies: [APPLE] };
        if (url.includes("/evidence/companies/")) return EMPTY_REPORT;
        if (url.includes("/explain/companies/")) {
          return {
            answer_text: "Apple's debt-to-equity is 0.5.",
            mode: "deterministic_fallback",
            claims: [{ claim_text: "debt-to-equity is 0.5", supported: true, reason: "" }],
          };
        }
        return {};
      }),
    );
    const detail = await getCompany("AAPL");
    expect(detail.ticker).toBe("AAPL");
    expect(detail.name).toBe("Apple");
    expect(detail.price.value).toBeNull();
    expect(detail.marketCap.value).toBeNull();
    expect(detail.pe.value).toBeNull();
    expect(detail.summary).toBe("Apple's debt-to-equity is 0.5.");
    expect(detail.summaryVerifierPassed).toBe(true);
  });

  test("getCompany reports not_found for an unknown ticker", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch((url) => {
        if (url.includes("/acquisition/companies/search")) return { companies: [] };
        return {};
      }),
    );
    await expect(getCompany("XXXX")).rejects.toMatchObject({ code: "not_found", status: 404 });
  });

  test("getPeers maps the real peer comparison and trails", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch((url) => {
        if (url.includes("/acquisition/companies/search")) return { companies: [APPLE] };
        if (url.includes("/evidence/companies/")) {
          return {
            ...EMPTY_REPORT,
            metrics: {
              status: "available",
              reason: "",
              results: [
                {
                  metric_id: "MET-011",
                  name: "Debt-to-equity",
                  company_id: "c-aapl",
                  period_end: "2025-09-30",
                  status: "computed",
                  value: "0.5",
                  unit: "",
                  reason: "",
                  version: "1",
                  evidence: {
                    source: "SEC EDGAR",
                    filing_or_field: "10-K",
                    formula: "debt / equity",
                    inputs: {},
                  },
                  contract_version: "1.0.0",
                },
              ],
              chart_series: [
                {
                  metric_id: "MET-011",
                  name: "Debt-to-equity",
                  unit: "",
                  values: ["0.4", "0.45", "0.5"],
                },
              ],
            },
          };
        }
        if (url.includes("/peers/companies/")) {
          return {
            comparison_id: "p-1",
            target_company_id: "c-aapl",
            peer_company_ids: ["c-msft"],
            comparisons: [
              {
                metric_id: "MET-011",
                name: "Debt-to-equity",
                target_company_id: "c-aapl",
                target_position: "below_median",
                peer_median: "0.6",
                peer_min: "0.2",
                peer_max: "0.9",
                status: "comparable",
                reason: "",
                fiscal_year_mismatch_flagged: false,
                peer_values: [
                  {
                    company_id: "c-msft",
                    ticker: "MSFT",
                    period_end: "2025-09-30",
                    value: "0.7",
                    status: "comparable",
                    reason: "",
                  },
                ],
                evidence: { source: "SEC EDGAR", filing_or_field: "10-K", formula: "", inputs: {} },
                contract_version: "1.0.0",
              },
            ],
            created_at: "2026-12-10T00:00:00Z",
            contract_version: "1.0.0",
          };
        }
        return {};
      }),
    );
    const peers = await getPeers("AAPL");
    expect(peers).toHaveLength(1);
    expect(peers[0].metric).toBe("MET-011");
    expect(peers[0].companyValue).toBe(0.5);
    expect(peers[0].median).toBe(0.6);
    expect(peers[0].min).toBe(0.2);
    expect(peers[0].max).toBe(0.9);
    expect(peers[0].peers).toEqual([{ ticker: "MSFT", value: 0.7 }]);
    expect(peers[0].trail).toEqual([null, null, 0.4, 0.45, 0.5]);
  });

  test("getMarket is not available (no backend)", async () => {
    await expect(getMarket()).rejects.toMatchObject({ code: "not_available" });
  });

  test("getSources lists EDGAR live and the rest delayed in production", async () => {
    const sources = await getSources();
    expect(sources).toHaveLength(5);
    expect(sources[0].name).toBe("SEC EDGAR");
    expect(sources[0].status).toBe("live");
    expect(sources.slice(1).every((source) => source.status === "delayed")).toBe(true);
  });

  test("search returns real companies with no figure line", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch(() => ({ companies: [APPLE] })),
    );
    const results = await searchCompaniesV3("app", null);
    expect(results).toEqual([
      { ticker: "AAPL", name: "Apple", sector: "Technology", figureLine: null },
    ]);
  });

  test("hasVerifiedReport is true only when a report already exists", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch((url) => {
        if (url.includes("/acquisition/companies/search")) return { companies: [APPLE] };
        if (url.includes("/evidence/companies/")) return EMPTY_REPORT;
        return {};
      }),
    );
    await expect(hasVerifiedReport("AAPL")).resolves.toBe(true);
  });

  test("hasVerifiedReport is false when no report exists and never builds one", async () => {
    const seen: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        seen.push(url);
        if (url.includes("/acquisition/companies/search")) {
          return { ok: true, status: 200, json: async () => ({ companies: [APPLE] }) };
        }
        if (url.includes("/evidence/companies/")) {
          return errorResponse(404, { code: "not_found", message: "No report." });
        }
        return { ok: true, status: 200, json: async () => ({}) };
      }),
    );
    await expect(hasVerifiedReport("AAPL")).resolves.toBe(false);
    expect(seen.some((url) => url.includes("/evidence/companies/c-aapl"))).toBe(true);
    // A GET only: no POST that would build a report.
    expect(seen.every((url) => !url.includes("/analysis/companies/"))).toBe(true);
  });

  test("askAssistant needs a company", async () => {
    await expect(
      askAssistant("Why is AAPL's P/E above the peer median?", "en"),
    ).rejects.toMatchObject({
      code: "not_available",
    });
  });

  test("askAssistant maps a verified backend answer", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch((url) => {
        if (url.includes("/acquisition/companies/search")) return { companies: [APPLE] };
        if (url.includes("/assistant/companies/")) {
          return {
            answer: {
              answer_text: "Apple's P/E is above the median.",
              mode: "deterministic_fallback",
              claims: [{ claim_text: "P/E above median", supported: true, reason: "" }],
              cited_evidence: [
                {
                  source: "SEC EDGAR",
                  filing_or_field: "10-K",
                  formula: "price / eps",
                  inputs: { pe: "12.5" },
                },
              ],
            },
            history_id: "h-1",
            input_method: "typed",
            contract_version: "1.0.0",
          };
        }
        return {};
      }),
    );
    const answer = await askAssistant("Why is AAPL's P/E above the peer median?", "en", "AAPL");
    expect(answer.text).toBe("Apple's P/E is above the median.");
    expect(answer.verifierPassed).toBe(true);
    expect(answer.figures[0].value).toBe(12.5);
    expect(answer.historyId).toBe("h-1");
  });

  test("getAssistantHistory maps real history entries", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch(() => [
        {
          id: "h-1",
          question: "Why is AAPL's P/E above the peer median?",
          created_at: "2026-12-10T10:00:00Z",
        },
      ]),
    );
    const history = await getAssistantHistory();
    expect(history).toEqual([
      {
        id: "h-1",
        question: "Why is AAPL's P/E above the peer median?",
        askedAt: "2026-12-10T10:00:00Z",
      },
    ]);
  });

  test("listSavedAnalyses is not available (no backend)", async () => {
    await expect(listSavedAnalyses()).rejects.toMatchObject({ code: "not_available" });
  });

  test("a 429 keeps the backend's message", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        errorResponse(429, {
          error: "rate_limited",
          message: "Too many tries. Wait a minute and try again.",
          message_ur: "بہت زیادہ کوششیں۔",
          request_id: "req-9",
        }),
      ),
    );
    const error = await captureError(listCompanies());
    expect(error).toBeInstanceOf(ApiError);
    expect(error.code).toBe("rate_limited");
    expect(error.status).toBe(429);
    expect(error.requestId).toBe("req-9");
    expect(error.displayMessage((key: string) => key, "en")).toBe(
      "Too many tries. Wait a minute and try again.",
    );
  });

  test("a network error falls back to the i18n message", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        throw new Error("network down");
      }),
    );
    const error = await captureError(listCompanies());
    expect(error.code).toBe("network_error");
    expect(error.displayMessage((key: string) => i18n.t(key), "en")).toBe(
      "The server could not be reached. Please try again.",
    );
  });
});
