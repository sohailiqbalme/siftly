import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { LandingPage } from "./LandingPage";

initI18n();

// Synthetic fixtures only (never brief section-5 numbers): the same
// shapes as frontend/src/api/client.test.ts, with one valued metric.
const APPLE = {
  company_id: "c-aapl",
  name: "Apple",
  sector: "Technology",
  market_code: "US",
  fiscal_year_end_month: 9,
  external_ids: { ticker: "AAPL", sec_cik: "0000320193" },
  contract_version: "1.0.0",
};

const VALUED_METRIC = {
  metric_id: "MET-011",
  name: "Debt-to-equity",
  company_id: "c-aapl",
  period_end: "2025-09-30",
  period_type: "annual",
  status: "computed",
  value: "0.5",
  unit: "x",
  reason: "",
  version: "1",
  evidence: {
    source: "SEC EDGAR",
    filing_or_field: "10-K",
    formula: "debt / equity",
    inputs: { total_debt: "50000", total_equity: "100000" },
  },
  contract_version: "1.0.0",
};

const STATEMENTS = {
  statements: [
    {
      statement_id: "st-2025",
      filing_type: "10-K",
      period_end: "2025-09-30",
      period_type: "annual",
      currency: "USD",
      provider: "SEC EDGAR",
      filing_reference: "https://www.sec.gov/Archives/edgar/data/320193/2025-10k.htm",
      filed_at: "2025-11-01T00:00:00Z",
      supersedes_statement_id: null,
      items: { revenue: "120000", net_income: "24000", debt: "50000", equity: "100000" },
    },
    {
      statement_id: "st-2024",
      filing_type: "10-K",
      period_end: "2024-09-30",
      period_type: "annual",
      currency: "USD",
      provider: "SEC EDGAR",
      filing_reference: "https://www.sec.gov/Archives/edgar/data/320193/2024-10k.htm",
      filed_at: "2024-11-01T00:00:00Z",
      supersedes_statement_id: null,
      items: { revenue: "100000", net_income: "20000", debt: "45000", equity: "95000" },
    },
  ],
};

const COMPARISON = {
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
        {
          company_id: "c-jpm",
          ticker: "JPM",
          period_end: "2025-09-30",
          value: "0.3",
          status: "comparable",
          reason: "",
        },
        {
          company_id: "c-cat",
          ticker: "CAT",
          period_end: "2025-09-30",
          value: "0.85",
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

function valuedReport() {
  return {
    report_id: "r-1",
    company_id: "c-aapl",
    created_at: "2026-12-10T00:00:00Z",
    metrics: {
      status: "available",
      reason: "",
      results: [VALUED_METRIC],
      chart_series: [
        {
          metric_id: "MET-011",
          name: "Debt-to-equity",
          unit: "",
          values: ["0.4", "0.45", "0.5"],
        },
      ],
    },
    findings: { status: "available", reason: "", results: [] },
    peers: { status: "available", reason: "", comparison: null },
    data_quality: { status: "available", reason: "", provenance_complete: true },
    contract_version: "1.0.0",
  };
}

function emptyReport() {
  const report = valuedReport();
  return {
    ...report,
    metrics: { status: "available", reason: "", results: [], chart_series: [] },
  };
}

function emptyComparison() {
  return { ...COMPARISON, comparisons: [] };
}

type RouteHandler = (url: string) => unknown;

function mockFetch(handler: RouteHandler) {
  return vi.fn(async (url: string) => ({
    ok: true,
    status: 200,
    json: async () => handler(url),
  }));
}

let report: () => unknown = valuedReport;
let comparison: () => unknown = () => COMPARISON;
let statements: () => unknown = () => STATEMENTS;

beforeEach(() => {
  report = valuedReport;
  comparison = () => COMPARISON;
  statements = () => STATEMENTS;
  vi.stubGlobal(
    "fetch",
    mockFetch((url) => {
      if (url.includes("/acquisition/companies/candidates")) {
        return {
          prototype_test_set: ["AAPL"],
          sectors: { Technology: ["AAPL", "MSFT"] },
        };
      }
      if (url.includes("/acquisition/companies/search")) return { companies: [APPLE] };
      if (url.includes("/statements")) return statements();
      if (url.includes("/evidence/companies/")) return report();
      if (url.includes("/peers/companies/")) return comparison();
      return {};
    }),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function renderLanding(user: { name: string } | null = null) {
  const onNavigate = vi.fn();
  const onOpenSurface = vi.fn();
  render(<LandingPage user={user} onNavigate={onNavigate} onOpenSurface={onOpenSurface} />);
  return { onNavigate, onOpenSurface };
}

describe("LandingPage", () => {
  test("shows Concept A Trace the numbers hero, bento, methodology and no project identity", async () => {
    const { onNavigate, onOpenSurface } = renderLanding();
    expect(screen.getByRole("heading", { level: 1, name: /Trace the\s+numbers\./ })).toBeDefined();
    expect(screen.getByRole("button", { name: "Coverage" })).toBeDefined();
    expect(screen.getByRole("heading", { name: "Look beyond the price." })).toBeDefined();
    expect(screen.getByText("Compare peers")).toBeDefined();
    expect(screen.getByRole("heading", { name: /From filing to\s+figure\./ })).toBeDefined();
    expect(screen.getByText("Find the original record")).toBeDefined();
    expect(screen.getByText("Check the calculation")).toBeDefined();
    expect(screen.getByText("Is this investment advice?")).toBeDefined();
    expect(document.body.textContent).not.toMatch(/IIUI|F-23-020|FRED/);

    expect((await screen.findAllByText("0.50×")).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("SEC EDGAR").length).toBeGreaterThan(0);

    fireEvent.click(screen.getByRole("button", { name: "Explore tools" }));
    expect(onOpenSurface).toHaveBeenCalledWith("");

    fireEvent.click(screen.getByRole("button", { name: "See the evidence" }));
    expect(await screen.findByRole("dialog", { name: /Trace|Evidence/i })).toBeDefined();

    fireEvent.click(screen.getByRole("button", { name: "View method" }));
    expect(onNavigate).toHaveBeenCalledWith("peers");
  });

  test("shows the signed-in state and links methodology actions to docs and sources", async () => {
    const { onNavigate } = renderLanding({ name: "Sohail Iqbal" });
    expect((await screen.findAllByText("0.50×")).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("You are signed in as Sohail Iqbal.")).toBeDefined();
    expect(screen.queryByRole("button", { name: "Sign in" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Create account" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Documentation" }));
    expect(onNavigate).toHaveBeenCalledWith("docs");
  });

  test("degrades cleanly to explicit Educational guide without fabricating SEC EDGAR when empty", async () => {
    report = emptyReport;
    comparison = emptyComparison;
    statements = () => ({ statements: [] });
    renderLanding();
    expect((await screen.findAllByText("Educational guide")).length).toBeGreaterThan(0);
    expect(screen.getAllByText("How to read a filing").length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: "Retry" })).toBeDefined();
    expect(screen.queryByText("SEC EDGAR")).toBeNull();
  });

  test("Retry reloads the verified Concept A calculation once the report recovers", async () => {
    report = emptyReport;
    comparison = emptyComparison;
    statements = () => ({ statements: [] });
    renderLanding();
    await screen.findAllByText("Educational guide");
    report = valuedReport;
    comparison = () => COMPARISON;
    statements = () => STATEMENTS;
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect((await screen.findAllByText("0.50×")).length).toBeGreaterThanOrEqual(1);
    expect(screen.queryByText("Educational guide")).toBeNull();
  });

  test("tries later candidates when the first has no valued metric", async () => {
    const msft = {
      company_id: "c-msft",
      name: "Microsoft",
      sector: "Technology",
      market_code: "US",
      fiscal_year_end_month: 6,
      external_ids: { ticker: "MSFT", sec_cik: "0000789019" },
      contract_version: "1.0.0",
    };
    const msftStatements = {
      statements: [
        {
          ...STATEMENTS.statements[0],
          statement_id: "st-msft-2025",
          filing_reference: "https://www.sec.gov/Archives/edgar/data/789019/2025-10k.htm",
        },
        {
          ...STATEMENTS.statements[1],
          statement_id: "st-msft-2024",
          filing_reference: "https://www.sec.gov/Archives/edgar/data/789019/2024-10k.htm",
        },
      ],
    };
    const msftReport = () => {
      const r = valuedReport();
      return {
        ...r,
        company_id: "c-msft",
        metrics: {
          status: "available",
          reason: "",
          results: [
            {
              ...VALUED_METRIC,
              company_id: "c-msft",
              value: "0.7",
            },
          ],
          chart_series: [
            {
              metric_id: "MET-011",
              name: "Debt-to-equity",
              unit: "x",
              values: ["0.6", "0.65", "0.7"],
            },
          ],
        },
      };
    };
    vi.stubGlobal(
      "fetch",
      mockFetch((url) => {
        if (url.includes("/acquisition/companies/candidates")) {
          return {
            prototype_test_set: ["AAPL"],
            sectors: { Technology: ["AAPL", "MSFT"] },
          };
        }
        if (url.includes("/acquisition/companies/search")) {
          const q = new URL(url, "http://localhost").searchParams.get("q") ?? "";
          return { companies: q === "MSFT" ? [msft] : [APPLE] };
        }
        if (url.includes("/statements")) return msftStatements;
        if (url.includes("/evidence/companies/c-aapl")) return emptyReport();
        if (url.includes("/evidence/companies/c-msft")) return msftReport();
        if (url.includes("/peers/companies/")) return COMPARISON;
        return {};
      }),
    );
    renderLanding();
    expect((await screen.findAllByText("0.70×")).length).toBeGreaterThanOrEqual(1);
    expect(screen.queryByText("0.50×")).toBeNull();
    expect(screen.queryByText("Educational guide")).toBeNull();
  });
});
