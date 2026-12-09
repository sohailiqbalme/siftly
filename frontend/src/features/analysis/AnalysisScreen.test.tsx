import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import type { Company } from "../../api/apiClient";
import "../../i18n";
import { AnalysisScreen } from "./AnalysisScreen";

const testCompany: Company = {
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
  formula: "Gross profit / Revenue",
  inputs: { revenue: "1000" },
  timestamp: "2026-12-09T00:00:00Z",
  version: "1.0.0",
  result: "0.400000",
  output_label: "system_calculated",
  contract_version: "1.0.0",
};

const metrics = [
  {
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
  },
  {
    metric_id: "altman_z_score",
    name: "Altman Z-Score",
    company_id: "test-company-1",
    period_end: "2025-12-31",
    status: "insufficient_data",
    value: null,
    unit: "",
    reason: "TEST reason: no data for this period.",
    version: "1.0.0",
    evidence: testEvidence,
    contract_version: "1.0.0",
  },
];

const findings = [
  {
    finding_id: "f-1",
    rule_id: "RULE-001",
    name: "Liquidity risk",
    company_id: "test-company-1",
    period_end: "2025-12-31",
    label: "risk_finding",
    triggered: true,
    threshold_version: "1.0.0",
    reason: "TEST reason: current ratio below threshold.",
    evidence: testEvidence,
    contract_version: "1.0.0",
  },
];

const comparison = {
  comparison_id: "c-1",
  target_company_id: "test-company-1",
  peer_company_ids: ["test-company-2"],
  comparisons: [
    {
      metric_id: "gross_margin",
      name: "Gross margin",
      target_company_id: "test-company-1",
      target_position: "above_median",
      peer_median: "0.350000",
      peer_min: "0.200000",
      peer_max: "0.500000",
      status: "comparable",
      reason: "",
      fiscal_year_mismatch_flagged: false,
      peer_values: [],
      evidence: testEvidence,
      contract_version: "1.0.0",
    },
  ],
  created_at: "2026-12-09T00:00:00Z",
  contract_version: "1.0.0",
};

const report = {
  report_id: "r-1",
  company_id: "test-company-1",
  created_at: "2026-12-09T00:00:00Z",
  metrics: {
    status: "available",
    reason: "",
    results: metrics,
    chart_series: [
      {
        metric_id: "gross_margin",
        name: "Gross margin",
        unit: "ratio",
        periods: ["2024", "2025"],
        values: ["0.350000", "0.400000"],
        labels: ["2024", "2025"],
      },
    ],
  },
  findings: { status: "available", reason: "", findings },
  peers: { status: "available", reason: "", comparison },
  data_quality: {
    status: "available",
    reason: "",
    report: null,
    provenance_gaps: [],
    provenance_complete: true,
  },
  contract_version: "1.0.0",
};

const explanation = {
  answer_text: "TEST explanation with no numbers.",
  mode: "deterministic_fallback",
  language: "en",
  claims: [{ claim_text: "TEST claim.", supported: true, reason: "" }],
  cited_evidence: [testEvidence],
  generated_at: "2026-12-09T00:00:00Z",
  notice_key: "app.educationalNotice",
  contract_version: "1.0.0",
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status });
}

function installFetch(overrides: Record<string, Response> = {}) {
  return vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
    const url = String(input);
    if (overrides[url]) {
      return Promise.resolve(overrides[url] as Response);
    }
    if (url.startsWith("/api/v1/analysis/companies/")) {
      return Promise.resolve(jsonResponse(metrics));
    }
    if (url.startsWith("/api/v1/risk/companies/")) {
      return Promise.resolve(jsonResponse(findings));
    }
    if (url.endsWith("/suggestions")) {
      return Promise.resolve(jsonResponse([{ ...testCompany, company_id: "test-company-2" }]));
    }
    if (url.startsWith("/api/v1/peers/companies/")) {
      return Promise.resolve(jsonResponse(comparison));
    }
    if (url.startsWith("/api/v1/evidence/companies/")) {
      return Promise.resolve(jsonResponse(report));
    }
    if (url.startsWith("/api/v1/explain/")) {
      return Promise.resolve(jsonResponse(explanation));
    }
    return Promise.resolve(jsonResponse({ error: "not_found", message: "Not found." }, 404));
  });
}

const noop = () => undefined;

describe("AnalysisScreen", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  test("renders metrics, findings, peers, data quality and the trend chart", async () => {
    const fetchMock = installFetch();
    render(
      <AnalysisScreen
        company={testCompany}
        onOpenReport={noop}
        onOpenEvidence={noop}
        onOpenAssistant={noop}
      />,
    );
    expect(await screen.findByText("TEST Company — TEST sector (TEST)")).toBeDefined();
    // Metrics, findings and peers all come from the single report fetch;
    // the separate metrics/findings/peer endpoints are never called.
    const calledUrls = fetchMock.mock.calls.map(([input]) => String(input));
    expect(
      calledUrls.filter(
        (url) =>
          url.startsWith("/api/v1/analysis/") ||
          url.startsWith("/api/v1/risk/") ||
          (url.startsWith("/api/v1/peers/") && !url.endsWith("/suggestions")),
      ),
    ).toEqual([]);
    expect(calledUrls).toContain("/api/v1/evidence/companies/test-company-1");
    // Metric values are shown exactly as the API returned them (table +
    // chart value label + chart y-axis label).
    expect(screen.getAllByText("0.400000")).toHaveLength(3);
    // "Gross margin" appears in the metrics table, the peers table and the chart heading.
    expect(screen.getAllByText("Gross margin")).toHaveLength(3);
    // A non-computed metric shows its status and reason, never a number.
    expect(screen.getByText(/Insufficient data/)).toBeDefined();
    expect(screen.getByText(/TEST reason: no data for this period/)).toBeDefined();
    // Evidence citation under the metric (both fixture metrics and the finding share the test evidence).
    expect(screen.getAllByText(/TEST filing — Gross profit \/ Revenue/)).toHaveLength(3);
    // Findings, peers (median/range) and data quality.
    expect(screen.getByText(/Liquidity risk/)).toBeDefined();
    // A triggered finding is bold with a side border, not colour alone;
    // the triggered/not-triggered text label stays.
    const findingRow = screen.getByText(/Liquidity risk/).closest("li");
    expect(findingRow?.classList.contains("finding-triggered")).toBe(true);
    expect(screen.getByText("Triggered").className).toContain("finding-triggered-label");
    expect(screen.getAllByText("0.350000")).toHaveLength(3);
    expect(screen.getByText("Provenance complete")).toBeDefined();
    // The trend chart renders from chart_series.
    expect(screen.getByRole("img", { name: "Gross margin" })).toBeDefined();
    // Suggested peers are listed.
    expect(screen.getByText("TEST Company — TEST sector")).toBeDefined();
  });

  test("explain report shows the verified text and the educational notice", async () => {
    installFetch();
    render(
      <AnalysisScreen
        company={testCompany}
        onOpenReport={noop}
        onOpenEvidence={noop}
        onOpenAssistant={noop}
      />,
    );
    await screen.findByText("TEST Company — TEST sector (TEST)");
    fireEvent.click(screen.getByRole("button", { name: "Explain this report" }));
    expect(await screen.findByText("TEST explanation with no numbers.")).toBeDefined();
    // The explanation panel takes focus when it appears.
    expect(document.activeElement).toBe(screen.getByRole("heading", { name: "Explanation" }));
    expect(
      screen.getByText("Educational decision-support tool only — not regulated investment advice."),
    ).toBeDefined();
  });

  test("a failed report load shows the error and hides the sections", async () => {
    installFetch({
      "/api/v1/evidence/companies/test-company-1": jsonResponse(
        { error: "not_found", message: "No report stored yet.", request_id: "req-1" },
        404,
      ),
    });
    render(
      <AnalysisScreen
        company={testCompany}
        onOpenReport={noop}
        onOpenEvidence={noop}
        onOpenAssistant={noop}
      />,
    );
    await waitFor(() => {
      expect(screen.getByText("No report stored yet.")).toBeDefined();
    });
    // Metrics, findings and peers all derive from the report, so none show.
    expect(screen.queryByText("0.350000")).toBeNull();
    expect(screen.queryByText(/Liquidity risk/)).toBeNull();
  });

  test("bootstraps ingest -> validate -> analyze -> risk -> report when search result has no stored report", async () => {
    const searchCompany: Company = {
      company_id: "sec:0001318605",
      name: "Tesla, Inc.",
      sector: "Unknown",
      market_code: "US",
      fiscal_year_end_month: 12,
      external_ids: { sec_cik: "0001318605", ticker: "TSLA" },
      contract_version: "1.0.0",
    };
    const ingestedCompany: Company = {
      ...searchCompany,
      sector: "Motor Vehicles & Passenger Car Bodies",
    };
    const tslaReport = { ...report, company_id: "sec:0001318605" };
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";
      if (url === "/api/v1/evidence/companies/sec%3A0001318605" && method === "GET") {
        return Promise.resolve(
          jsonResponse({ error: "not_found", message: "Not found.", request_id: "r1" }, 404),
        );
      }
      if (url === "/api/v1/acquisition/ingest" && method === "POST") {
        return Promise.resolve(
          jsonResponse({
            company: ingestedCompany,
            instrument: {
              instrument_id: "us:XNAS:TSLA",
              company_id: "sec:0001318605",
              ticker: "TSLA",
              exchange_mic: "XNAS",
              currency: "USD",
              contract_version: "1.0.0",
            },
            statements_ingested: 20,
            statements_skipped_duplicate: 0,
            price_bars_ingested: 0,
            price_bars_skipped_duplicate: 0,
            data_quality: {
              company_id: "sec:0001318605",
              passed: true,
              flags: [],
              missing_inputs: [],
              stale_inputs: [],
              contract_version: "1.0.0",
            },
          }),
        );
      }
      if (url === "/api/v1/validation/companies/sec%3A0001318605" && method === "POST") {
        return Promise.resolve(jsonResponse({ company_id: "sec:0001318605", passed: true }));
      }
      if (url === "/api/v1/analysis/companies/sec%3A0001318605" && method === "POST") {
        return Promise.resolve(jsonResponse(metrics, 201));
      }
      if (url === "/api/v1/risk/companies/sec%3A0001318605" && method === "POST") {
        return Promise.resolve(jsonResponse(findings, 201));
      }
      if (url === "/api/v1/peers/companies/sec%3A0001318605/suggestions") {
        return Promise.resolve(jsonResponse([]));
      }
      if (url === "/api/v1/evidence/companies/sec%3A0001318605" && method === "POST") {
        return Promise.resolve(jsonResponse({ snapshot_id: "s1", report: tslaReport }, 201));
      }
      return Promise.resolve(jsonResponse({ error: "not_found", message: "Not found." }, 404));
    });

    render(
      <AnalysisScreen
        company={searchCompany}
        onOpenReport={noop}
        onOpenEvidence={noop}
        onOpenAssistant={noop}
      />,
    );

    expect(
      await screen.findByText("Tesla, Inc. — Motor Vehicles & Passenger Car Bodies (US)"),
    ).toBeDefined();
    expect(screen.getAllByText("0.400000").length).toBeGreaterThan(0);
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/acquisition/ingest",
      expect.objectContaining({ method: "POST" }),
    );
  });
});
