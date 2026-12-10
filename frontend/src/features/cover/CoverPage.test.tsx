import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import "../../i18n";
import { CoverPage } from "./CoverPage";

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

function renderCover(user: { name: string } | null = null) {
  const onGoToLogin = vi.fn();
  const onGoToRegister = vi.fn();
  const onGoToSearch = vi.fn();
  const onGoToDocs = vi.fn();
  render(
    <CoverPage
      user={user}
      onGoToLogin={onGoToLogin}
      onGoToRegister={onGoToRegister}
      onGoToSearch={onGoToSearch}
      onGoToDocs={onGoToDocs}
    />,
  );
  return { onGoToLogin, onGoToRegister, onGoToSearch, onGoToDocs };
}

describe("CoverPage", () => {
  test("shows the v3 headline, steps, one live number line and the login call to action", async () => {
    const { onGoToLogin, onGoToRegister, onGoToDocs } = renderCover();
    expect(screen.getByText("See what the numbers actually say.")).toBeDefined();
    expect(
      screen.getByText(
        "Evidence-grounded analysis of listed companies, from official filings — no advice, no predictions.",
      ),
    ).toBeDefined();
    expect(screen.getByText("Pick a company")).toBeDefined();
    expect(screen.getByText("See its figures against its peers")).toBeDefined();
    expect(screen.getByText("Read the evidence behind every number")).toBeDefined();
    expect(screen.getByText("Save it or ask the assistant")).toBeDefined();
    expect(
      screen.getByText(
        "This system gives evidence-grounded fundamental analysis for companies in any market. It reads company filings, checks the data, calculates financial metrics, applies risk rules, compares peers, and explains the results with citations for every number.",
      ),
    ).toBeDefined();
    expect(
      screen.getByText(
        "This is an educational decision-support tool. It gives no buy, sell or hold advice, no price prediction, no trading, and no personalised advice.",
      ),
    ).toBeDefined();
    expect(
      screen.getByText(
        "The cover page and the documentation are open to everyone. To search companies and view analysis, reports and the assistant, sign in or create a free account.",
      ),
    ).toBeDefined();
    expect(
      screen.getByText("Educational decision-support tool only — not regulated investment advice."),
    ).toBeDefined();

    // The one live number line: the first metric with a value. The label
    // and value each render twice — the visible line and the
    // visually-hidden peer table — so assert the heading role and both
    // value copies.
    expect(await screen.findByRole("heading", { name: "Debt-to-equity" })).toBeDefined();
    expect(screen.getAllByText("0.5")).toHaveLength(2);
    expect(screen.getByText(/Peer median: 0.6/)).toBeDefined();
    // The evidence chip is a span when no opener is passed, never a
    // dead button.
    expect(screen.getByText("SEC EDGAR")).toBeDefined();
    expect(screen.queryByRole("button", { name: "SEC EDGAR" })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(onGoToRegister).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(onGoToLogin).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Documentation" }));
    expect(onGoToDocs).toHaveBeenCalledTimes(1);
  });

  test("shows the signed-in state and offers search instead of sign-in", async () => {
    const { onGoToLogin, onGoToSearch, onGoToDocs } = renderCover({ name: "Sohail Iqbal" });
    expect(await screen.findByRole("heading", { name: "Debt-to-equity" })).toBeDefined();
    expect(screen.getByText("You are signed in as Sohail Iqbal.")).toBeDefined();
    expect(screen.queryByRole("button", { name: "Sign in" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Create account" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(onGoToSearch).toHaveBeenCalledTimes(1);
    expect(onGoToLogin).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Documentation" }));
    expect(onGoToDocs).toHaveBeenCalledTimes(1);
  });

  test("fails closed with Not available and Retry when no metric has a value", async () => {
    report = emptyReport;
    comparison = emptyComparison;
    renderCover();
    expect(await screen.findByText("Not available right now.")).toBeDefined();
    expect(screen.getByRole("button", { name: "Retry" })).toBeDefined();
    expect(screen.queryByText("Debt-to-equity")).toBeNull();
  });

  test("Retry reloads the live number line once the backend has a value", async () => {
    report = emptyReport;
    comparison = emptyComparison;
    renderCover();
    await screen.findByText("Not available right now.");
    report = valuedReport;
    comparison = () => COMPARISON;
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByRole("heading", { name: "Debt-to-equity" })).toBeDefined();
    expect(screen.getAllByText("0.5")).toHaveLength(2);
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
    renderCover();
    // The live line comes from the second candidate, not the first.
    // "0.7" renders three times: the visible value, the company row of
    // the peer table, and the MSFT peer row (the fixture's peer value).
    expect(await screen.findByRole("heading", { name: "Debt-to-equity" })).toBeDefined();
    expect(screen.getAllByText("0.7")).toHaveLength(3);
    expect(screen.queryByText("0.5")).toBeNull();
    expect(screen.queryByText("Not available right now.")).toBeNull();
  });
});
