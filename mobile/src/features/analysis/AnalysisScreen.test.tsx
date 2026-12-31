import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { API_BASE_URL, type Company } from "../../api/apiClient";
import { initI18n } from "@siftly/shared";
import { AnalysisScreen } from "./AnalysisScreen";

initI18n();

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
    // Synthetic T10A entry: no limit set, so no distance is shown.
    threshold_distances: [
      {
        metric_id: "MET-009",
        threshold_key: "min_current_ratio",
        limit_kind: "minimum",
        value_kind: "multiple",
        status: "limit_not_set",
        value: "2",
        threshold: null,
        difference: null,
        percent_of_limit: null,
        direction: null,
      },
    ],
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
    if (url.startsWith(`${API_BASE_URL}/api/v1/analysis/companies/`)) {
      return Promise.resolve(jsonResponse(metrics));
    }
    if (url.startsWith(`${API_BASE_URL}/api/v1/risk/companies/`)) {
      return Promise.resolve(jsonResponse(findings));
    }
    if (url.endsWith("/suggestions")) {
      return Promise.resolve(jsonResponse([{ ...testCompany, company_id: "test-company-2" }]));
    }
    if (url.startsWith(`${API_BASE_URL}/api/v1/peers/companies/`)) {
      return Promise.resolve(jsonResponse(comparison));
    }
    if (url.startsWith(`${API_BASE_URL}/api/v1/evidence/companies/`)) {
      return Promise.resolve(jsonResponse(report));
    }
    if (url.startsWith(`${API_BASE_URL}/api/v1/explain/`)) {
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
    installFetch();
    render(
      <AnalysisScreen
        company={testCompany}
        onOpenReport={noop}
        onOpenEvidence={noop}
        onOpenAssistant={noop}
      />,
    );
    expect(await screen.findByText("TEST Company — TEST sector")).toBeDefined();
    // Figures read as plain percents with meaning and a human date,
    // never as stored decimals or ISO dates.
    expect(screen.getAllByText(/40\.0%/)).toHaveLength(3); // metric list + trend label + chart data table
    expect(screen.queryByText(/0\.400000/)).toBeNull();
    expect(screen.getAllByText(/How much of each unit of sales is left/)).toHaveLength(2);
    expect(screen.getAllByText(/How to read:/)).toHaveLength(3);
    expect(screen.getAllByText(/Period ended 31 Dec 2025/)).toHaveLength(3);
    expect(screen.getByText(/Insufficient data/)).toBeDefined();
    expect(screen.getByText(/TEST reason: no data for this period/)).toBeDefined();
    expect(screen.getAllByText(/TEST filing — Gross profit \/ Revenue/)).toHaveLength(3);
    expect(screen.getByText(/Liquidity risk/)).toBeDefined();
    expect(screen.getByText("What would have to change?")).toBeDefined();
    expect(
      screen.getByText(/Current ratio: the limit for this check is not set yet/),
    ).toBeDefined();
    expect(screen.getAllByText(/35\.0%/)).toHaveLength(3); // peer figure + trend label + chart data table
    expect(screen.queryByText(/0\.350000/)).toBeNull();
    expect(screen.getByText("Provenance complete")).toBeDefined();
    expect(screen.getByLabelText("Gross margin")).toBeDefined();
    expect(screen.getAllByText("TEST Company — TEST sector")).toHaveLength(2); // heading + suggested peer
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
    await screen.findByText("TEST Company — TEST sector");
    fireEvent.click(screen.getByRole("button", { name: "Explain this report" }));
    expect(await screen.findByText("TEST explanation with no numbers.")).toBeDefined();
    expect(
      screen.getByText("Educational decision-support tool only — not regulated investment advice."),
    ).toBeDefined();
  });

  test("a failed metrics load does not hide the peer comparison", async () => {
    installFetch({
      [`${API_BASE_URL}/api/v1/analysis/companies/test-company-1`]: jsonResponse(
        { error: "not_found", message: "No metrics stored yet.", request_id: "req-1" },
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
      expect(screen.getByText("No metrics stored yet.")).toBeDefined();
    });
    expect(screen.getAllByText(/35\.0%/)).toHaveLength(3); // peer figure + trend label + chart data table
    expect(screen.queryByText(/0\.350000/)).toBeNull();
  });
});
