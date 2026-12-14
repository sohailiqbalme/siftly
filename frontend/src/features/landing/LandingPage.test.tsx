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

beforeEach(() => {
  report = valuedReport;
  comparison = () => COMPARISON;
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
  render(<LandingPage user={user} onNavigate={onNavigate} />);
  return { onNavigate };
}

describe("LandingPage", () => {
  test("shows the serif headline, stat band, live fragment and sections, no project identity", async () => {
    const { onNavigate } = renderLanding();
    expect(
      screen.getByRole("heading", { level: 1, name: "Every figure, with its evidence trace." }),
    ).toBeDefined();
    expect(screen.getByText(/Official SEC filings · 26 published formulas/)).toBeDefined();
    for (const stat of ["30", "26", "8", "0"]) {
      expect(screen.getAllByText(stat).length).toBeGreaterThan(0);
    }
    expect(screen.getByText("candidate companies")).toBeDefined();
    expect(screen.getByRole("heading", { name: "How it works" })).toBeDefined();
    expect(screen.getByText("Official filing")).toBeDefined();
    expect(screen.getByText("Peer position")).toBeDefined();
    expect(screen.getByRole("heading", { name: "The principles" })).toBeDefined();
    expect(screen.getByText(/Targets, not results/)).toBeDefined();
    expect(screen.getByRole("heading", { name: "Learn the numbers" })).toBeDefined();
    expect(screen.getByText("Should I buy it?")).toBeDefined();
    expect(screen.getByText(/I can't advise on buying or selling/)).toBeDefined();
    expect(screen.getByText(/BLS \/ BEA \/ Treasury — macro numbers/)).toBeDefined();
    expect(screen.getByText("Is this investment advice?")).toBeDefined();
    expect(document.body.textContent).not.toMatch(/IIUI|F-23-020|FRED/);

    expect(await screen.findByRole("heading", { name: "Debt to equity" })).toBeDefined();
    expect(screen.getAllByText("0.50×")).toHaveLength(2);
    expect(screen.getByText(/Peer median 0\.60×; peer range/)).toBeDefined();
    expect(screen.getAllByText("SEC EDGAR").length).toBeGreaterThan(0);

    fireEvent.click(screen.getAllByRole("button", { name: "Create account" })[0]);
    expect(onNavigate).toHaveBeenCalledWith("register");
  });

  test("shows the signed-in state and offers search instead of sign-in", async () => {
    const { onNavigate } = renderLanding({ name: "Sohail Iqbal" });
    expect(await screen.findByRole("heading", { name: "Debt to equity" })).toBeDefined();
    expect(screen.getByText("You are signed in as Sohail Iqbal.")).toBeDefined();
    expect(screen.queryByRole("button", { name: "Sign in" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Create account" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Search companies" }));
    expect(onNavigate).toHaveBeenCalledWith("search");
    fireEvent.click(screen.getByRole("button", { name: "Documentation" }));
    expect(onNavigate).toHaveBeenCalledWith("docs");
  });

  test("fails closed with Not available and Retry when no metric has a value", async () => {
    report = emptyReport;
    comparison = emptyComparison;
    renderLanding();
    expect(await screen.findByText("Not available right now.")).toBeDefined();
    expect(screen.getByRole("button", { name: "Retry" })).toBeDefined();
    expect(screen.queryByText("Debt to equity")).toBeNull();
  });

  test("Retry reloads the live number line once the backend has a value", async () => {
    report = emptyReport;
    comparison = emptyComparison;
    renderLanding();
    await screen.findByText("Not available right now.");
    report = valuedReport;
    comparison = () => COMPARISON;
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByRole("heading", { name: "Debt to equity" })).toBeDefined();
    expect(screen.getAllByText("0.50×")).toHaveLength(2);
    expect(screen.queryByText("Not available right now.")).toBeNull();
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
    const msftReport = () => {
      const report = valuedReport();
      return {
        ...report,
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
              unit: "",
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
        if (url.includes("/evidence/companies/c-aapl")) return emptyReport();
        if (url.includes("/evidence/companies/c-msft")) return msftReport();
        if (url.includes("/peers/companies/")) return COMPARISON;
        return {};
      }),
    );
    renderLanding();
    // The live line comes from the second candidate, not the first.
    // "0.7" renders three times: the visible value, the company row of
    // the peer table, and the MSFT peer row (the fixture's peer value).
    expect(await screen.findByRole("heading", { name: "Debt to equity" })).toBeDefined();
    expect(screen.getAllByText("0.70×")).toHaveLength(3);
    expect(screen.queryByText("0.50×")).toBeNull();
    expect(screen.queryByText("Not available right now.")).toBeNull();
  });
});
