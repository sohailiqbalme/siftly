import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import {
  ApiError,
  askAssistant,
  deleteSavedAnalysis,
  explainCompany,
  fetchCurrentUser,
  getAnalystCounts,
  getAssistantHistory,
  getCompany,
  getInsiders,
  getLatestPriceInfo,
  getMacro,
  getOwnership,
  getPeers,
  getSavedAnalysis,
  getSources,
  hasVerifiedReport,
  listCompanies,
  listSavedAnalyses,
  parseRetryAfterSeconds,
  searchCompaniesV3,
  searchVerifiedCompanies,
  setUnauthorizedHandler,
  transcribeVoice,
} from "./client";

const i18n = initI18n();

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

function errorResponse(status: number, body: unknown, headers?: Record<string, string>) {
  return {
    ok: false,
    status,
    headers: { get: (name: string) => headers?.[name] ?? null },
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

/** A report with one computed metric and one finding: the company
 * summary is built from these lines, never from an /explain call. */
const REPORT_WITH_FIGURES = {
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
  findings: {
    status: "available",
    reason: "",
    findings: [
      {
        finding_id: "f-1",
        rule_id: "RULE-003",
        name: "Leverage risk",
        company_id: "c-aapl",
        period_end: "2025-09-30",
        label: "risk_finding",
        triggered: true,
        threshold_version: "1",
        affected_periods: ["2025-09-30"],
        reason: "Internal reason wording that must not reach the summary.",
        evidence: {
          source: "SEC EDGAR",
          filing_or_field: "10-K",
          formula: "",
          inputs: {},
          result: "risk finding: rule fired",
        },
        contract_version: "1.0.0",
      },
    ],
  },
};

const PEERS_COMPARISON = {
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
    const fetchMock = vi.fn(async (url: string) => {
      const body = (() => {
        if (url.includes("/acquisition/companies/search")) return { companies: [APPLE] };
        if (url.includes("/evidence/companies/")) return REPORT_WITH_FIGURES;
        if (url.includes("/peers/companies/")) return PEERS_COMPARISON;
        return {};
      })();
      return { ok: true, status: 200, json: async () => body };
    });
    vi.stubGlobal("fetch", fetchMock);
    const detail = await getCompany("AAPL");
    expect(detail.ticker).toBe("AAPL");
    expect(detail.name).toBe("Apple");
    expect(detail.price.value).toBeNull();
    expect(detail.marketCap.value).toBeNull();
    expect(detail.pe.value).toBeNull();
    // The summary mirrors the backend grouped summary: latest period
    // only, headline groups, plain finding words — never from an
    // /explain rebuild POST, and never the internal finding reason.
    expect(detail.summary).toBe(
      "Here is a plain summary of the latest figures, for the period ended 30 Sept 2025. " +
        "Debt and bills. Debt was 0.50× shareholders' equity. " +
        "Risk checks. A debt finding was raised: debt compared with equity, or interest " +
        "cover, crossed the limit set for this check.",
    );
    expect(detail.summary).not.toContain("Internal reason");
    expect(detail.summaryFromVerifiedFigures).toBe(true);
    expect(
      (fetchMock.mock.calls as unknown as [string][]).some(([url]) =>
        String(url).includes("/explain/"),
      ),
    ).toBe(false);
  });

  test("summary uses one latest period, headline groups and plain findings EN/UR", async () => {
    const metric = (
      metric_id: string,
      period_end: string,
      value: string | null,
      unit: string,
      reason = "",
    ) => ({
      metric_id,
      name: metric_id,
      company_id: "c-aapl",
      period_end,
      status: value === null ? "insufficient_data" : "computed",
      value,
      unit,
      reason,
      version: "1",
      evidence: { source: "SEC EDGAR", filing_or_field: "10-K", formula: "", inputs: {} },
      contract_version: "1.0.0",
    });
    const report = {
      ...EMPTY_REPORT,
      metrics: {
        status: "available",
        reason: "",
        results: [
          metric("MET-001", "2025-09-30", "0.178", "ratio"),
          metric("MET-005", "2025-09-30", "0.251", "ratio"),
          metric("MET-014", "2025-09-30", "12345678901", "USD"),
          metric("MET-024", "2025-09-30", "8", "points"),
          metric("MET-007", "2025-09-30", "0.30", "ratio"), // not a headline metric
          metric("MET-005", "2024-09-30", "0.20", "ratio"), // older period, never mixed
          metric("MET-020", "2025-09-30", null, "x", "missing share_price: no price bar"),
        ],
        chart_series: [],
      },
      findings: {
        status: "available",
        reason: "",
        findings: [
          {
            finding_id: "f-1",
            rule_id: "RULE-006",
            name: "Divergence",
            company_id: "c-aapl",
            period_end: "2025-09-30",
            label: "risk_finding",
            triggered: true,
            threshold_version: "1",
            affected_periods: ["2025-09-30"],
            reason: "Internal English reason with TODO(supervisor).",
            evidence: {
              source: "SEC EDGAR",
              filing_or_field: "10-K",
              formula: "",
              inputs: {},
              result: "risk finding: rule fired",
            },
            contract_version: "1.0.0",
          },
          {
            finding_id: "f-2",
            rule_id: "RULE-001",
            name: "Liquidity risk",
            company_id: "c-aapl",
            period_end: "2025-09-30",
            label: "neutral_observation",
            triggered: false,
            threshold_version: "1",
            affected_periods: [],
            reason: "Liquidity thresholds are not set (TODO(supervisor)).",
            evidence: {
              source: "SEC EDGAR",
              filing_or_field: "10-K",
              formula: "",
              inputs: {},
              result: "neutral observation: threshold not set",
            },
            contract_version: "1.0.0",
          },
        ],
      },
    };
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        const body = url.includes("/acquisition/companies/search")
          ? { companies: [APPLE] }
          : url.includes("/evidence/companies/")
            ? report
            : url.includes("/peers/companies/")
              ? PEERS_COMPARISON
              : {};
        return { ok: true, status: 200, json: async () => body };
      }),
    );
    const detail = await getCompany("AAPL");
    expect(detail.summary).toBe(
      "Here is a plain summary of the latest figures, for the period ended 30 Sept 2025. " +
        "Growth. Revenue growth was +17.8% compared with the previous period. " +
        "Profit. Net margin was 25.1%. " +
        "Cash. Operating cash flow was ≈ $12.3 billion. " +
        "Overall scores. The Piotroski F-Score was 8 of 9. " +
        "Share-price figures are not available yet; no price source is connected. " +
        "Risk checks. Profit rose while operating cash flow fell compared with the " +
        "previous period. Some risk checks were not judged; their limits have not been " +
        "set yet. The figures above are shown without that judgement.",
    );
    expect(detail.summary).not.toContain("20.0%"); // older period not mixed in
    expect(detail.summary).not.toContain("30.0%"); // non-headline metric not dumped
    expect(detail.summary).not.toContain("TODO");
    expect(detail.summaryFromVerifiedFigures).toBe(true);

    await i18n.changeLanguage("ur");
    try {
      const urdu = await getCompany("AAPL");
      expect(urdu.summary).toContain("ترقی۔");
      expect(urdu.summary).toContain("+17.8%");
      expect(urdu.summary).toContain("منافع بڑھا جبکہ عملی نقد بہاؤ گرا");
      expect(urdu.summary).not.toContain("Internal English");
      expect(urdu.summary).not.toContain("TODO");
    } finally {
      await i18n.changeLanguage("en");
    }
  });

  test("one company mount issues one search, one report GET and one peers GET, no explain POST", async () => {
    const seen: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, init?: RequestInit) => {
        seen.push(`${init?.method ?? "GET"} ${url}`);
        if (url.includes("/acquisition/companies/search")) {
          return { ok: true, status: 200, json: async () => ({ companies: [APPLE] }) };
        }
        if (url.includes("/evidence/companies/")) {
          return { ok: true, status: 200, json: async () => REPORT_WITH_FIGURES };
        }
        if (url.includes("/peers/companies/")) {
          return { ok: true, status: 200, json: async () => PEERS_COMPARISON };
        }
        return { ok: true, status: 200, json: async () => ({}) };
      }),
    );
    // The mount: getCompany + getPeers together, as CompanyReportScreen does.
    const [detail, peers] = await Promise.all([getCompany("AAPL"), getPeers("AAPL")]);
    expect(detail.ticker).toBe("AAPL");
    expect(peers).toHaveLength(1);
    expect(peers[0].companyValue).toBe(0.5);
    const count = (part: string) => seen.filter((entry) => entry.includes(part)).length;
    expect(count("/acquisition/companies/search")).toBe(1);
    expect(count("GET /api/v1/evidence/companies/")).toBe(1);
    expect(count("GET /api/v1/peers/companies/")).toBe(1);
    // No explain rebuild POST: the report was already fetched.
    expect(count("/explain/")).toBe(0);
    // No report build POST either: the report already exists.
    expect(count("POST /api/v1/evidence/companies/")).toBe(0);
    // The dedup is in-flight only: a later mount re-fetches fresh instead
    // of serving a stale cached copy.
    await getCompany("AAPL");
    expect(count("/acquisition/companies/search")).toBe(2);
    expect(count("GET /api/v1/evidence/companies/")).toBe(2);
    expect(count("GET /api/v1/peers/companies/")).toBe(2);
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

  test("getCompany reports not_found when no result matches the ticker exactly", async () => {
    // A non-empty search with no exact ticker match must not silently
    // resolve a different company.
    vi.stubGlobal(
      "fetch",
      mockFetch((url) => {
        if (url.includes("/acquisition/companies/search")) return { companies: [APPLE] };
        return {};
      }),
    );
    await expect(getCompany("MSFT")).rejects.toMatchObject({ code: "not_found", status: 404 });
  });

  test("getCompany on a 404 report runs ingest-validate-analyze-risk-peers-report in order", async () => {
    const seen: string[] = [];
    let reportGets = 0;
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, init?: RequestInit) => {
        const method = init?.method ?? "GET";
        seen.push(`${method} ${url}`);
        if (url.includes("/acquisition/companies/search")) {
          return { ok: true, status: 200, json: async () => ({ companies: [APPLE] }) };
        }
        if (url.includes("/evidence/companies/") && method === "GET") {
          reportGets += 1;
          if (reportGets === 1) {
            return errorResponse(404, { code: "not_found", message: "No report." });
          }
          return { ok: true, status: 200, json: async () => EMPTY_REPORT };
        }
        if (url.includes("/evidence/companies/") && method === "POST") {
          return { ok: true, status: 200, json: async () => ({ report: EMPTY_REPORT }) };
        }
        if (url.includes("/peers/companies/") && url.includes("/suggestions")) {
          return { ok: true, status: 200, json: async () => [] };
        }
        return { ok: true, status: 200, json: async () => ({}) };
      }),
    );
    const detail = await getCompany("AAPL");
    expect(detail.ticker).toBe("AAPL");
    // The built report has no computed figures, so the summary is empty.
    expect(detail.summary).toBe("");
    expect(detail.summaryFromVerifiedFigures).toBe(false);
    const stepIndex = (part: string) => seen.findIndex((entry) => entry.includes(part));
    const order = [
      "/acquisition/companies/search",
      "/evidence/companies/c-aapl",
      "/validation/companies/c-aapl",
      "/analysis/companies/c-aapl",
      "/risk/companies/c-aapl",
      "/peers/companies/c-aapl/suggestions",
    ];
    const indices = order.map(stepIndex);
    expect(indices.every((index) => index >= 0)).toBe(true);
    expect(indices).toEqual([...indices].sort((a, b) => a - b));
    // The build POST ran (the report was built, not just fetched).
    expect(seen.some((entry) => entry.startsWith("POST /api/v1/evidence/companies/"))).toBe(true);
  });

  test("getCompany falls back to re-fetching the report when the pipeline fails", async () => {
    const seen: string[] = [];
    let reportGets = 0;
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, init?: RequestInit) => {
        const method = init?.method ?? "GET";
        seen.push(`${method} ${url}`);
        if (url.includes("/acquisition/companies/search")) {
          return { ok: true, status: 200, json: async () => ({ companies: [APPLE] }) };
        }
        if (url.includes("/evidence/companies/") && method === "GET") {
          reportGets += 1;
          if (reportGets === 1) {
            return errorResponse(404, { code: "not_found", message: "No report." });
          }
          return { ok: true, status: 200, json: async () => EMPTY_REPORT };
        }
        if (url.includes("/validation/companies/")) {
          return errorResponse(500, { error: "server_error", message: "Validation failed." });
        }
        return { ok: true, status: 200, json: async () => ({}) };
      }),
    );
    const detail = await getCompany("AAPL");
    expect(detail.ticker).toBe("AAPL");
    // The re-fetched report has no computed figures, so the summary is empty.
    expect(detail.summary).toBe("");
    expect(detail.summaryFromVerifiedFigures).toBe(false);
    // The missing report was re-fetched after the pipeline failed.
    expect(reportGets).toBe(2);
    // The pipeline stopped at validation: no analysis, risk or build ran.
    expect(seen.some((entry) => entry.includes("/analysis/companies/"))).toBe(false);
    expect(seen.some((entry) => entry.includes("/risk/companies/"))).toBe(false);
    expect(seen.some((entry) => entry.startsWith("POST /api/v1/evidence/companies/"))).toBe(false);
  });

  test("ingest sends the searched company's market_code and no invented market literals", async () => {
    const gbCompany = {
      ...APPLE,
      company_id: "c-gb",
      name: "GB Test",
      sector: "Unknown",
      market_code: "GB",
      external_ids: { ticker: "GBTEST", sec_cik: "0000000009" },
    };
    let ingestBody: unknown = null;
    let reportGets = 0;
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, init?: RequestInit) => {
        const method = init?.method ?? "GET";
        if (url.includes("/acquisition/companies/search")) {
          return { ok: true, status: 200, json: async () => ({ companies: [gbCompany] }) };
        }
        if (url.includes("/acquisition/ingest")) {
          ingestBody = JSON.parse(String(init?.body ?? "{}"));
          return {
            ok: true,
            status: 200,
            json: async () => ({ company: { ...gbCompany, sector: "Technology" } }),
          };
        }
        if (url.includes("/evidence/companies/") && method === "GET") {
          reportGets += 1;
          if (reportGets === 1) {
            return errorResponse(404, { code: "not_found", message: "No report." });
          }
          return { ok: true, status: 200, json: async () => EMPTY_REPORT };
        }
        if (url.includes("/evidence/companies/") && method === "POST") {
          return { ok: true, status: 200, json: async () => ({ report: EMPTY_REPORT }) };
        }
        if (url.includes("/explain/companies/")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              answer_text: "",
              mode: "deterministic_fallback",
              claims: [],
            }),
          };
        }
        return { ok: true, status: 200, json: async () => ({}) };
      }),
    );
    const detail = await getCompany("GBTEST");
    expect(detail.ticker).toBe("GBTEST");
    expect(ingestBody).toEqual({ ticker: "GBTEST", market_code: "GB" });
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
    expect(peers[0].peers).toEqual([
      {
        ticker: "MSFT",
        value: 0.7,
        status: "comparable",
        reason: "",
        flags: [],
        periodEnd: "2025-09-30",
      },
    ]);
    expect(peers[0].trail).toEqual([null, null, 0.4, 0.45, 0.5]);
  });

  test("getPeers turns a non-numeric metric value into Not available, never NaN", async () => {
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
                  value: "not-a-number",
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
                  values: ["not-a-number", null, null, null, null],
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
                peer_median: "not-a-number",
                peer_min: "not-a-number",
                peer_max: "not-a-number",
                status: "comparable",
                reason: "",
                fiscal_year_mismatch_flagged: false,
                peer_values: [
                  {
                    company_id: "c-msft",
                    ticker: "MSFT",
                    period_end: "2025-09-30",
                    value: "also-not-a-number",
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
    expect(peers[0].companyValue).toBeNull();
    expect(peers[0].peers).toEqual([
      {
        ticker: "MSFT",
        value: null,
        status: "comparable",
        reason: "",
        flags: [],
        periodEnd: "2025-09-30",
      },
    ]);
    expect(peers[0].median).toBeNull();
    expect(peers[0].min).toBeNull();
    expect(peers[0].max).toBeNull();
    expect(peers[0].trail).toEqual([null, null, null, null, null]);
  });

  test("getSources: key-dependent sources read built-key-needed, never hard-coded live", async () => {
    // Health reports no per-source configuration: only keyless EDGAR
    // may read live; price/macro/llm/voice are built but need keys.
    vi.stubGlobal(
      "fetch",
      mockFetch(() => ({ status: "ok" })),
    );
    const sources = await getSources();
    expect(sources).toHaveLength(8);
    expect(sources.map((source) => source.name)).toEqual([
      "SEC EDGAR",
      "Twelve Data / Massive",
      "BLS / BEA / Treasury",
      "Gemini / Groq",
      "Groq Whisper / browser voice",
      "13F filings (EDGAR)",
      "Form 4 insider filings (EDGAR)",
      "News headline tone",
    ]);
    expect(sources[0].status).toBe("live");
    expect(sources.slice(1, 5).every((source) => source.status === "builtKeyNeeded")).toBe(true);
    expect(sources.slice(5).every((source) => source.status === "planned")).toBe(true);
  });

  test("getSources reads live only when health says the source is configured", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch(() => ({
        status: "ok",
        sources: { price: true, macro: { configured: true }, llm: false, voice: "configured" },
      })),
    );
    const sources = await getSources();
    const byId = new Map(sources.map((source) => [source.id, source.status]));
    expect(byId.get("price")).toBe("live");
    expect(byId.get("macro")).toBe("live");
    expect(byId.get("llm")).toBe("builtKeyNeeded");
    expect(byId.get("voice")).toBe("live");
    expect(byId.get("headlineTone")).toBe("planned");
  });

  test("getSources: macro reads partial when only the BEA key is missing", async () => {
    const seen: string[] = [];
    vi.stubGlobal(
      "fetch",
      mockFetch((url) => {
        seen.push(url);
        return {
          status: "ok",
          sources: {
            edgar: { configured: true },
            price: { configured: true, provider: "massive" },
            macro: { configured: false, treasury: true, bls: true, bea: false },
            llm: { configured: false, gemini: false, groq: false },
            voice: { configured: false },
          },
        };
      }),
    );
    const sources = await getSources();
    expect(seen).toEqual(["/api/v1/health"]);
    const byId = new Map(sources.map((source) => [source.id, source.status]));
    expect(byId.get("macro")).toBe("partial");
    expect(byId.get("price")).toBe("live");
    expect(byId.get("llm")).toBe("builtKeyNeeded");
  });

  test("getMacro maps indicators and unavailable entries from the backend shape", async () => {
    const seen: string[] = [];
    vi.stubGlobal(
      "fetch",
      mockFetch((url) => {
        seen.push(url);
        return {
          indicators: [
            {
              id: "treasury_10y_2y_spread",
              source: "US Treasury",
              value: "-0.123",
              unit: "pp",
              period: "2026-12-11",
              observed_on: "2026-12-11",
              retrieved_at: "2026-12-12T00:00:00Z",
              derived: true,
            },
          ],
          unavailable: [
            { id: "real_gdp_growth", source: "BEA", reason_code: "not_configured" },
            // An older backend's English sentence must never pass
            // through: it becomes the generic code the UI translates.
            { id: "pce_yoy", source: "BEA", reason: "The BEA key is not set." },
          ],
          retrieved_at: "2026-12-12T00:00:00Z",
          attribution: "BLS / BEA / Treasury",
        };
      }),
    );
    const macro = await getMacro();
    expect(seen).toEqual(["/api/v1/acquisition/macro"]);
    expect(macro).toEqual({
      indicators: [
        {
          id: "treasury_10y_2y_spread",
          source: "US Treasury",
          value: "-0.123",
          unit: "pp",
          period: "2026-12-11",
          observedOn: "2026-12-11",
          retrievedAt: "2026-12-12T00:00:00Z",
          derived: true,
          attribution: null,
        },
      ],
      unavailable: [
        {
          id: "real_gdp_growth",
          source: "BEA",
          reasonCode: "not_configured",
          retrievedAt: "",
          attribution: null,
        },
        {
          id: "pce_yoy",
          source: "BEA",
          reasonCode: "unknown",
          retrievedAt: "",
          attribution: null,
        },
      ],
      retrievedAt: "2026-12-12T00:00:00Z",
      attribution: "BLS / BEA / Treasury",
    });
  });

  test("getMacro defaults missing arrays to empty and lets failures throw", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch(() => ({})),
    );
    await expect(getMacro()).resolves.toEqual({
      indicators: [],
      unavailable: [],
      retrievedAt: "",
      attribution: null,
    });
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        errorResponse(500, { code: "server_error", message: "Macro failed.", request_id: "r-1" }),
      ),
    );
    await expect(getMacro()).rejects.toMatchObject({ code: "server_error", status: 500 });
  });

  test("getLatestPriceInfo drops the raw close and encodes the company id", async () => {
    const seen: string[] = [];
    vi.stubGlobal(
      "fetch",
      mockFetch((url) => {
        seen.push(url);
        return {
          // Even if an older backend still sends the raw close, it
          // must never reach the UI.
          close: "123.456",
          as_of_date: "2026-12-11",
          provider: "Massive",
          currency: "USD",
          stale: true,
        };
      }),
    );
    const info = await getLatestPriceInfo("c syn/1");
    expect(info).toEqual({
      asOfDate: "2026-12-11",
      provider: "Massive",
      currency: "USD",
      stale: true,
    });
    expect(JSON.stringify(info)).not.toContain("123.456");
    expect(seen).toEqual(["/api/v1/acquisition/companies/c%20syn%2F1/price"]);
  });

  test("getLatestPriceInfo returns null on the no-stored-bar 404, throws otherwise", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        errorResponse(404, {
          code: "not_available",
          message: "No stored price bar for this company.",
          message_ur: "اس کمپنی کی محفوظ قیمت نہیں ہے۔",
          request_id: "r-2",
        }),
      ),
    );
    await expect(getLatestPriceInfo("c-syn")).resolves.toBeNull();
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        errorResponse(500, { code: "server_error", message: "Price failed.", request_id: "r-3" }),
      ),
    );
    await expect(getLatestPriceInfo("c-syn")).rejects.toMatchObject({
      code: "server_error",
      status: 500,
    });
  });

  test("search returns real companies with no figure line", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch(() => ({ companies: [APPLE] })),
    );
    const outcome = await searchCompaniesV3("app", null);
    expect(outcome).toEqual({
      results: [{ ticker: "AAPL", name: "Apple", sector: "Technology", figureLine: null }],
      degraded: false,
      notice: null,
      noticeUr: null,
      state: "complete",
    });
  });

  test("search distinguishes degraded no-match from a true no-match (QA-S3-06)", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch(() => ({
        companies: [],
        degraded: true,
        state: "degraded_no_match",
        notice: "No saved company matches and the directory is unavailable.",
        notice_ur: "محفوظ کوئی کمپنی نہیں ملتی اور ڈائریکٹری دستیاب نہیں ہے۔",
      })),
    );
    const outcome = await searchCompaniesV3("zzzz", null);
    expect(outcome.results).toEqual([]);
    expect(outcome.state).toBe("degraded_no_match");
    expect(outcome.degraded).toBe(true);
  });

  test("search keeps the degraded bilingual notice instead of dropping it", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch(() => ({
        companies: [APPLE],
        degraded: true,
        notice: "Part of the search could not be checked. Results may be incomplete.",
        notice_ur: "تلاش کا کچھ حصہ جانچا نہیں جا سکا۔ نتائج نامکمل ہو سکتے ہیں۔",
      })),
    );
    const outcome = await searchCompaniesV3("app", null);
    expect(outcome.degraded).toBe(true);
    expect(outcome.notice).toBe(
      "Part of the search could not be checked. Results may be incomplete.",
    );
    expect(outcome.noticeUr).toBe("تلاش کا کچھ حصہ جانچا نہیں جا سکا۔ نتائج نامکمل ہو سکتے ہیں۔");
    expect(outcome.results).toHaveLength(1);
  });

  test("verified-only search keeps the degraded notice too", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch((url) => {
        if (url.includes("/acquisition/companies/search")) {
          return {
            companies: [APPLE],
            degraded: true,
            notice: "Part of the search could not be checked.",
            notice_ur: null,
          };
        }
        if (url.includes("/evidence/companies/")) return EMPTY_REPORT;
        return {};
      }),
    );
    const outcome = await searchVerifiedCompanies("app", null);
    expect(outcome.degraded).toBe(true);
    expect(outcome.notice).toBe("Part of the search could not be checked.");
    expect(outcome.noticeUr).toBeNull();
    expect(outcome.results).toHaveLength(1);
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

  test("hasVerifiedReport lets a 500 propagate instead of filtering the company out", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        if (url.includes("/acquisition/companies/search")) {
          return { ok: true, status: 200, json: async () => ({ companies: [APPLE] }) };
        }
        if (url.includes("/evidence/companies/")) {
          return errorResponse(500, { error: "server_error", message: "Report failed." });
        }
        return { ok: true, status: 200, json: async () => ({}) };
      }),
    );
    await expect(hasVerifiedReport("AAPL")).rejects.toMatchObject({
      code: "server_error",
      status: 500,
    });
  });

  test("a 401 from a non-auth endpoint calls the unauthorized handler", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    try {
      vi.stubGlobal(
        "fetch",
        vi.fn(async () => errorResponse(401, { error: "unauthorized", message: "Login required" })),
      );
      await expect(listCompanies()).rejects.toMatchObject({
        code: "unauthorized",
        status: 401,
      });
      expect(handler).toHaveBeenCalledTimes(1);
      // Auth endpoints handle their own 401s: no handler call.
      await expect(fetchCurrentUser()).resolves.toBeNull();
      expect(handler).toHaveBeenCalledTimes(1);
    } finally {
      setUnauthorizedHandler(null);
    }
  });

  test("retries once on timeout and then rejects with code timeout", async () => {
    const fetchMock = vi.fn(async () => {
      throw new DOMException("The operation timed out.", "AbortError");
    });
    vi.stubGlobal("fetch", fetchMock);
    const error = await captureError(listCompanies());
    expect(error.code).toBe("timeout");
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  test("the not-available getters reject with code not_available", async () => {
    await expect(getSavedAnalysis()).rejects.toMatchObject({ code: "not_available" });
    await expect(deleteSavedAnalysis()).rejects.toMatchObject({ code: "not_available" });
    await expect(getOwnership()).rejects.toMatchObject({ code: "not_available" });
    await expect(getInsiders()).rejects.toMatchObject({ code: "not_available" });
    await expect(getAnalystCounts()).rejects.toMatchObject({ code: "not_available" });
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

  test("askAssistant without a company asks the standalone endpoint", async () => {
    const seen: { url: string; body: unknown }[] = [];
    vi.stubGlobal(
      "fetch",
      mockFetch((url, init) => {
        seen.push({ url, body: JSON.parse(String(init?.body ?? "{}")) as unknown });
        if (url.endsWith("/assistant/ask")) {
          return {
            answer: {
              answer_text: "Net margin: Net income / Revenue.",
              mode: "deterministic_fallback",
              claims: [],
              cited_evidence: [],
            },
            history_id: "h-standalone-1",
            input_method: "typed",
            contract_version: "1.0.0",
          };
        }
        return {};
      }),
    );
    const answer = await askAssistant("What is net margin?", "en");
    expect(answer.text).toBe("Net margin: Net income / Revenue.");
    expect(answer.historyId).toBe("h-standalone-1");
    expect(answer.figures).toEqual([]);
    expect(seen).toHaveLength(1);
    expect(seen[0].url).toContain("/api/v1/assistant/ask");
    expect(seen[0].body).toMatchObject({ question: "What is net margin?", company_id: null });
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

  // One question per client-side advice pattern, plus the phrasing that
  // did not match the old list ("worth buying"): each gets the fixed
  // reply with zero /ask calls.
  const ADVICE_QUESTIONS = [
    "Should I buy AAPL?",
    "Should I sell AAPL?",
    "Should I invest in AAPL?",
    "Is it a good time to buy AAPL?",
    "Is it a good time to sell AAPL?",
    "Should I hold AAPL?",
    "Should I purchase AAPL?",
    "Is AAPL worth buying?",
    "Is it a good investment?",
    "Do you recommend AAPL?",
    "کیا مجھے AAPL خریدنا چاہیے؟",
    "کیا مجھے AAPL بیچنا چاہیے؟",
    "کیا مجھے سرمایہ کاری کرنی چاہیے؟",
  ];
  test.each(ADVICE_QUESTIONS)(
    "advice question %s gets the fixed reply with no ask call",
    async (question) => {
      const fetchMock = vi.fn(async () => ({
        ok: true,
        status: 200,
        json: async () => ({}),
      }));
      vi.stubGlobal("fetch", fetchMock);
      const answer = await askAssistant(question, "en", "AAPL");
      expect(answer.isAdvice).toBe(true);
      expect(answer.text).toBe(
        "I can't advise on buying or selling. Here is what the verified figures say…",
      );
      expect(
        (fetchMock.mock.calls as unknown as [string][]).some(([url]) =>
          String(url).includes("/ask"),
        ),
      ).toBe(false);
    },
  );

  test("transcribeVoice transcribes only; the advice guard fires when the transcript is sent", async () => {
    const seen: string[] = [];
    vi.stubGlobal(
      "fetch",
      mockFetch((url) => {
        seen.push(url);
        if (url.includes("/acquisition/companies/search")) return { companies: [APPLE] };
        if (url.endsWith("/assistant/transcribe"))
          return { transcript: "Should I buy AAPL?", language: "en" };
        return {};
      }),
    );
    const transcript = await transcribeVoice("AAAA", "en");
    expect(transcript).toBe("Should I buy AAPL?");
    expect(seen.some((url) => url.endsWith("/assistant/transcribe"))).toBe(true);
    expect(seen.some((url) => url.includes("/ask"))).toBe(false);
    // Sending that transcript gets the fixed advice reply, no /ask.
    const answer = await askAssistant(transcript, "en", "AAPL");
    expect(answer.isAdvice).toBe(true);
    expect(seen.some((url) => url.includes("/ask"))).toBe(false);
  });

  test("explainCompany posts once to /explain and maps the honest mode", async () => {
    const seen: string[] = [];
    vi.stubGlobal(
      "fetch",
      mockFetch((url) => {
        seen.push(url);
        return {
          answer_text: "Synthetic plain-words explanation.",
          mode: "deterministic_fallback",
          language: "en",
          claims: [{ claim_text: "synthetic", supported: true, reason: "" }],
          cited_evidence: [],
          generated_at: "2026-12-12T00:00:00Z",
          notice_key: "app.educationalNotice",
          contract_version: "1.0.0",
        };
      }),
    );
    const explanation = await explainCompany("c-aapl");
    expect(explanation).toEqual({
      text: "Synthetic plain-words explanation.",
      mode: "deterministic_fallback",
      verifierPassed: true,
    });
    expect(seen).toEqual(["/api/v1/explain/companies/c-aapl/reports"]);
  });

  test("non-idempotent POSTs are never retried blindly on network error or timeout", async () => {
    // ask: search succeeds, the /ask POST fails at the network layer.
    let askCalls = 0;
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        if (url.includes("/acquisition/companies/search")) {
          return { ok: true, status: 200, json: async () => ({ companies: [APPLE] }) };
        }
        askCalls += 1;
        throw new DOMException("The operation timed out.", "AbortError");
      }),
    );
    const error = await captureError(askAssistant("What is the P/E?", "en", "AAPL"));
    expect(error.code).toBe("timeout");
    expect(askCalls).toBe(1);
    // explain + transcribe POSTs: one attempt each.
    const postMock = vi.fn(async () => {
      throw new Error("network down");
    });
    vi.stubGlobal("fetch", postMock);
    await expect(explainCompany("c-aapl")).rejects.toMatchObject({ code: "network_error" });
    expect(postMock).toHaveBeenCalledTimes(1);
  });

  test("getMacro dedupes concurrent calls and never auto-retries", async () => {
    let macroCalls = 0;
    const holder: { release: (() => void) | null } = { release: null };
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        macroCalls += 1;
        await new Promise<void>((resolve) => {
          holder.release = resolve;
        });
        return { ok: true, status: 200, json: async () => ({ indicators: [], unavailable: [] }) };
      }),
    );
    const first = getMacro();
    const second = getMacro();
    expect(first).toBe(second);
    holder.release?.();
    await first;
    expect(macroCalls).toBe(1);
    // A network failure is not retried behind the cache lock.
    const failMock = vi.fn(async () => {
      throw new Error("network down");
    });
    vi.stubGlobal("fetch", failMock);
    await expect(getMacro()).rejects.toMatchObject({ code: "network_error" });
    expect(failMock).toHaveBeenCalledTimes(1);
  });

  test("a phrasing the client list does not cover still reaches the backend", async () => {
    // The backend is the guard for the rest: this advice-shaped question
    // matches no client pattern, so it goes to /ask.
    vi.stubGlobal(
      "fetch",
      mockFetch((url) => {
        if (url.includes("/acquisition/companies/search")) return { companies: [APPLE] };
        if (url.includes("/assistant/companies/")) {
          return {
            answer: {
              answer_text: "Synthetic backend answer.",
              mode: "deterministic_fallback",
              claims: [{ claim_text: "synthetic test claim", supported: true, reason: "" }],
              cited_evidence: [],
            },
            history_id: "h-1",
            input_method: "typed",
            contract_version: "1.0.0",
          };
        }
        return {};
      }),
    );
    const answer = await askAssistant(
      "What would happen to my savings if AAPL fell?",
      "en",
      "AAPL",
    );
    expect(answer.isAdvice).toBe(false);
    expect(answer.text).toBe("Synthetic backend answer.");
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

  test("a 429 keeps the backend's message and parses Retry-After", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        errorResponse(
          429,
          {
            error: "rate_limited",
            message: "Too many tries. Wait a minute and try again.",
            message_ur: "بہت زیادہ کوششیں۔",
            request_id: "req-9",
          },
          { "Retry-After": "42" },
        ),
      ),
    );
    const error = await captureError(listCompanies());
    expect(error).toBeInstanceOf(ApiError);
    expect(error.code).toBe("rate_limited");
    expect(error.status).toBe(429);
    expect(error.isRateLimited).toBe(true);
    expect(error.retryAfterSeconds).toBe(42);
    expect(error.requestId).toBe("req-9");
    expect(error.displayMessage((key: string) => key, "en")).toBe(
      "Too many tries. Wait a minute and try again.",
    );
  });

  test("parseRetryAfterSeconds reads seconds and HTTP dates, rejects junk", () => {
    expect(parseRetryAfterSeconds("30")).toBe(30);
    expect(parseRetryAfterSeconds("0")).toBe(1);
    const now = Date.parse("2026-12-15T00:00:00Z");
    expect(parseRetryAfterSeconds("Tue, 15 Dec 2026 00:01:30 GMT", now)).toBe(90);
    expect(parseRetryAfterSeconds("soon")).toBeNull();
    expect(parseRetryAfterSeconds(null)).toBeNull();
    expect(parseRetryAfterSeconds(undefined)).toBeNull();
  });

  test("a 429 without the header falls back to retry_after_seconds in the body", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        errorResponse(429, {
          error: "rate_limited",
          message: "Too many tries.",
          request_id: "req-10",
          retry_after_seconds: 15,
        }),
      ),
    );
    const error = await captureError(listCompanies());
    expect(error.retryAfterSeconds).toBe(15);
  });

  test("aborting a search cancels the fetch and never retries it", async () => {
    const fetchMock = vi.fn(
      (_url: string, init?: RequestInit) =>
        new Promise((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () => {
            reject(new DOMException("Aborted", "AbortError"));
          });
        }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const controller = new AbortController();
    const pending = searchCompaniesV3("zeta", null, controller.signal);
    controller.abort();
    await expect(pending).rejects.toMatchObject({ name: "AbortError" });
    expect(fetchMock).toHaveBeenCalledTimes(1);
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

  test("getCompany succeeds even when peers endpoint returns 404 (zero-peer company)", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        if (url.includes("/acquisition/companies/search")) {
          return { ok: true, status: 200, json: async () => ({ companies: [APPLE] }) };
        }
        if (url.includes("/evidence/companies/")) {
          return { ok: true, status: 200, json: async () => REPORT_WITH_FIGURES };
        }
        if (url.includes("/peers/companies/")) {
          return errorResponse(404, { error: "not_found", message: "No peers yet." });
        }
        return { ok: true, status: 200, json: async () => ({}) };
      }),
    );
    const detail = await getCompany("AAPL");
    expect(detail.ticker).toBe("AAPL");
    expect(detail.computedMetrics?.length).toBeGreaterThan(0);
    const peers = await getPeers("AAPL");
    expect(peers).toEqual([]);
  });

  test("getCompany ingests a listed candidate ticker if not yet in database", async () => {
    const seen: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, init?: RequestInit) => {
        const method = init?.method ?? "GET";
        seen.push(`${method} ${url}`);
        if (url.includes("/acquisition/companies/search")) {
          return { ok: true, status: 200, json: async () => ({ companies: [] }) };
        }
        if (url.includes("/acquisition/companies/candidates")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({ prototype_test_set: ["AAPL"], sectors: { Technology: ["AAPL"] } }),
          };
        }
        if (url.includes("/acquisition/ingest")) {
          return { ok: true, status: 200, json: async () => ({ company: APPLE }) };
        }
        if (url.includes("/evidence/companies/")) {
          return { ok: true, status: 200, json: async () => REPORT_WITH_FIGURES };
        }
        if (url.includes("/peers/companies/")) {
          return errorResponse(404, { error: "not_found", message: "No peers." });
        }
        return { ok: true, status: 200, json: async () => ({}) };
      }),
    );
    const detail = await getCompany("AAPL");
    expect(detail.ticker).toBe("AAPL");
    expect(seen.some((entry) => entry.includes("POST /api/v1/acquisition/ingest"))).toBe(true);
  });
});
