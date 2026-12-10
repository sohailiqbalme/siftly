import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import "../../i18n";
import { CompanyReportScreen } from "./CompanyReportScreen";

// All fixtures below are synthetic test data only (fictional company
// "SYN", invented figures). They never stand in for real backend values.

const SYN_COMPANY = {
  company_id: "c-syn",
  name: "Synthetic Test Company",
  sector: "Synthetic Sector",
  market_code: "US",
  fiscal_year_end_month: 12,
  external_ids: { ticker: "SYN", sec_cik: "0000000000" },
  contract_version: "1.0.0",
};

function reportFixture(chartValues: (string | null)[]) {
  return {
    report_id: "r-syn",
    company_id: "c-syn",
    created_at: "2026-12-10T00:00:00Z",
    metrics: {
      status: "available",
      reason: "",
      results: [
        {
          metric_id: "MET-SYN",
          name: "Debt-to-equity",
          company_id: "c-syn",
          period_end: "2025-12-31",
          status: "computed",
          value: "12.5",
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
          metric_id: "MET-SYN",
          name: "Debt-to-equity",
          unit: "",
          values: chartValues,
        },
      ],
    },
    findings: { status: "available", reason: "", results: [] },
    peers: { status: "available", reason: "", comparison: null },
    data_quality: { status: "available", reason: "", provenance_complete: true },
    contract_version: "1.0.0",
  };
}

const PEERS_FIXTURE = {
  comparison_id: "p-syn",
  target_company_id: "c-syn",
  peer_company_ids: ["c-peer1", "c-peer2"],
  comparisons: [
    {
      metric_id: "MET-SYN",
      name: "Debt-to-equity",
      target_company_id: "c-syn",
      target_position: "above_median",
      peer_median: "11.0",
      peer_min: "8.0",
      peer_max: "15.0",
      status: "comparable",
      reason: "",
      fiscal_year_mismatch_flagged: false,
      peer_values: [
        {
          company_id: "c-peer1",
          ticker: "PEER1",
          period_end: "2025-12-31",
          value: "9.5",
          status: "comparable",
          reason: "",
        },
        {
          company_id: "c-peer2",
          ticker: "PEER2",
          period_end: "2025-12-31",
          value: "13.5",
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

function explainFixture(answerText: string, supported: boolean) {
  return {
    answer_text: answerText,
    mode: "deterministic_fallback",
    claims: [{ claim_text: "synthetic claim", supported, reason: "" }],
  };
}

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

/** Success routes: the real client calls search, evidence, explain, peers. */
function successHandler(options?: { summary?: string; supported?: boolean }) {
  const summary = options?.summary ?? "Synthetic summary: the debt-to-equity ratio is 12.5.";
  const supported = options?.supported ?? true;
  return (url: string) => {
    if (url.includes("/acquisition/companies/search")) return { companies: [SYN_COMPANY] };
    if (url.includes("/explain/companies/")) return explainFixture(summary, supported);
    if (url.includes("/peers/companies/")) return PEERS_FIXTURE;
    if (url.includes("/evidence/companies/")) {
      return reportFixture(["10.0", "11.0", "12.0"]);
    }
    return {};
  };
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("CompanyReportScreen", () => {
  test("renders the header, key figures and scores as Not available with evidence chips", async () => {
    vi.stubGlobal("fetch", mockFetch(successHandler()));
    render(<CompanyReportScreen ticker="SYN" onOpenAssistant={() => {}} />);

    expect(await screen.findByText("SYN")).toBeDefined();
    // Once in the header, once in the number-line legend.
    expect(screen.getAllByText("Synthetic Test Company")).toHaveLength(2);
    expect(screen.getByText("Synthetic Sector")).toBeDefined();

    // The real client never invents a price: all four key figures are
    // Not available, each with its source chip.
    expect(screen.getByText("Key figures")).toBeDefined();
    expect(screen.getAllByText("Not available")).toHaveLength(4);
    expect(screen.getAllByText("Licensed price provider")).toHaveLength(3);
    // One chip on the EPS-growth figure, one on the number line.
    expect(screen.getAllByText("SEC EDGAR")).toHaveLength(2);

    // Scores are all null today.
    expect(screen.getByText("Scores by area")).toBeDefined();
    expect(
      screen.getAllByText(
        "Not available yet — the per-area scores are not defined in the backend.",
      ),
    ).toHaveLength(3);
  });

  test("renders number lines, the chart, and the verified summary", async () => {
    vi.stubGlobal("fetch", mockFetch(successHandler()));
    render(<CompanyReportScreen ticker="SYN" onOpenAssistant={() => {}} />);

    expect(await screen.findByText("Where it sits")).toBeDefined();
    expect(screen.getByText("Debt-to-equity")).toBeDefined();
    expect(screen.getByText("12.5")).toBeDefined();

    // Chart: first metric with a trail value, five annual points.
    expect(screen.getByText("One-year trend")).toBeDefined();
    expect(screen.getByRole("img", { name: "Debt-to-equity" })).toBeDefined();
    expect(
      screen.getByText("Debt-to-equity: Not available, Not available, 10.0, 11.0, 12.0."),
    ).toBeDefined();

    // Verified summary with the verifier badge.
    expect(screen.getByText("What the verified figures say")).toBeDefined();
    expect(screen.getByText("Synthetic summary: the debt-to-equity ratio is 12.5.")).toBeDefined();
    expect(screen.getByText("Verifier: all figures matched")).toBeDefined();
  });

  test("renders the not-available sections for fair value, analysts, ownership and insiders", async () => {
    vi.stubGlobal("fetch", mockFetch(successHandler()));
    render(<CompanyReportScreen ticker="SYN" onOpenAssistant={() => {}} />);

    expect(await screen.findByText("Fair value")).toBeDefined();
    expect(screen.getByText("Not available yet — no fair-value model is connected.")).toBeDefined();
    expect(screen.getByText("Analyst ratings")).toBeDefined();
    expect(
      screen.getByText("Not available yet — no analyst-ratings source is connected."),
    ).toBeDefined();
    expect(screen.getByText("Ownership")).toBeDefined();
    expect(screen.getByText("Not available yet — no ownership source is connected.")).toBeDefined();
    expect(screen.getByText("Insider activity")).toBeDefined();
    expect(
      screen.getByText("Not available yet — no insider-filings source is connected."),
    ).toBeDefined();
  });

  test("shows the verifier-failed badge with the verified figures list", async () => {
    vi.stubGlobal("fetch", mockFetch(successHandler({ supported: false })));
    render(<CompanyReportScreen ticker="SYN" onOpenAssistant={() => {}} />);

    expect(
      await screen.findByText("I can't verify that — here's what is verified instead"),
    ).toBeDefined();
    // The verified figure (debt-to-equity 12.5) is listed instead — once
    // on the number line, once in the verified figures list.
    expect(screen.getAllByText("Debt-to-equity")).toHaveLength(2);
    expect(screen.getAllByText("12.5")).toHaveLength(2);
  });

  test("shows an error state when the summary is empty", async () => {
    vi.stubGlobal("fetch", mockFetch(successHandler({ summary: "" })));
    render(<CompanyReportScreen ticker="SYN" onOpenAssistant={() => {}} />);

    expect(await screen.findByText("What the verified figures say")).toBeDefined();
    expect(screen.getByText("Not available right now.")).toBeDefined();
  });

  test("shows the chart error state when no metric trail has a value", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch((url: string) => {
        if (url.includes("/acquisition/companies/search")) return { companies: [SYN_COMPANY] };
        if (url.includes("/explain/companies/")) {
          return explainFixture("Synthetic summary.", true);
        }
        if (url.includes("/peers/companies/")) return PEERS_FIXTURE;
        if (url.includes("/evidence/companies/")) {
          return reportFixture([null, null, null]);
        }
        return {};
      }),
    );
    render(<CompanyReportScreen ticker="SYN" onOpenAssistant={() => {}} />);

    expect(await screen.findByText("One-year trend")).toBeDefined();
    expect(screen.getByText("Not available yet — no price history is connected.")).toBeDefined();
    expect(screen.queryByRole("img", { name: "Debt-to-equity" })).toBeNull();
  });

  test("load failure shows an error state and Retry reloads", async () => {
    const fetchMock = vi.fn(async () =>
      errorResponse(500, { error: "server_error", message: "Synthetic server failure." }),
    );
    vi.stubGlobal("fetch", fetchMock);
    render(<CompanyReportScreen ticker="SYN" onOpenAssistant={() => {}} />);

    expect(await screen.findByText("Synthetic server failure.")).toBeDefined();
    vi.stubGlobal("fetch", mockFetch(successHandler()));
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByText("SYN")).toBeDefined();
  });

  test("fair-value Retry re-runs the load", async () => {
    const fetchMock = mockFetch(successHandler());
    vi.stubGlobal("fetch", fetchMock);
    render(<CompanyReportScreen ticker="SYN" onOpenAssistant={() => {}} />);

    expect(await screen.findByText("Fair value")).toBeDefined();
    const callsBefore = fetchMock.mock.calls.length;
    const fairValueSection = screen.getByText("Fair value").closest("section");
    const retry = fairValueSection?.querySelector("button");
    expect(retry).toBeDefined();
    fireEvent.click(retry as HTMLButtonElement);
    await screen.findByText("SYN");
    expect(fetchMock.mock.calls.length).toBeGreaterThan(callsBefore);
  });

  test("Save shows the not-available message inline", async () => {
    vi.stubGlobal("fetch", mockFetch(successHandler()));
    render(<CompanyReportScreen ticker="SYN" onOpenAssistant={() => {}} />);

    expect(await screen.findByText("SYN")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Save this analysis" }));
    expect(await screen.findByText("Not available right now.")).toBeDefined();
  });

  test("Export PDF calls window.print and the assistant button opens the assistant", async () => {
    const printSpy = vi.spyOn(window, "print").mockImplementation(() => {});
    const onOpenAssistant = vi.fn();
    vi.stubGlobal("fetch", mockFetch(successHandler()));
    render(<CompanyReportScreen ticker="SYN" onOpenAssistant={onOpenAssistant} />);

    expect(await screen.findByText("SYN")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Export PDF report" }));
    expect(printSpy).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Assistant" }));
    expect(onOpenAssistant).toHaveBeenCalledWith("SYN");
  });

  test("degrades gracefully on a 404 peers response and shows SEC EDGAR fundamentals + evidence modal", async () => {
    const baseHandler = successHandler();
    vi.stubGlobal(
      "fetch",
      mockFetch((url) => {
        if (url.includes("/peers/companies/")) {
          return errorResponse(404, { error: "not_found", message: "No peers yet." });
        }
        if (url.includes("/figures/metric%3AMET-003%3A2025-09-30")) {
          return {
            source: "SEC EDGAR",
            filing_or_field: "10-K FY2025 GrossProfit / Revenue",
            formula: "GrossProfit / Revenue",
            inputs: { GrossProfit: "180000", Revenue: "390000" },
          };
        }
        if (url.includes("/evidence/companies/")) {
          const base = baseHandler(url) as Record<string, unknown>;
          return {
            ...base,
            metrics: {
              status: "available",
              reason: "",
              results: [
                {
                  metric_id: "MET-003",
                  name: "Gross margin",
                  company_id: "c-syn",
                  period_end: "2025-09-30",
                  status: "computed",
                  value: "0.4615",
                  unit: "ratio",
                  reason: "",
                  version: "1",
                  evidence: {
                    source: "SEC EDGAR",
                    filing_or_field: "10-K FY2025",
                    formula: "GrossProfit / Revenue",
                    inputs: { Revenue: "390000" },
                  },
                  contract_version: "1.0.0",
                },
              ],
              chart_series: [],
            },
            findings: {
              status: "available",
              reason: "",
              findings: [
                {
                  finding_id: "F-1",
                  rule_id: "RULE-001",
                  name: "Leverage check",
                  company_id: "c-syn",
                  period_end: "2025-09-30",
                  label: "neutral_observation",
                  triggered: false,
                  threshold_version: "1",
                  affected_periods: ["2025-09-30"],
                  reason: "Leverage within normal bounds.",
                  evidence: {
                    source: "SEC EDGAR",
                    filing_or_field: "10-K FY2025",
                    formula: "Debt / Equity",
                    inputs: { DebtToEquity: "0.5" },
                  },
                },
              ],
            },
          };
        }
        return baseHandler(url);
      }),
    );

    render(<CompanyReportScreen ticker="SYN" onOpenAssistant={() => {}} />);
    expect(await screen.findByText("SEC EDGAR Computed Fundamentals")).toBeDefined();
    expect(screen.getByText("Gross margin")).toBeDefined();
    expect(screen.getByText("No peer comparison for this company yet.")).toBeDefined();
    expect(screen.getByText("Deterministic Risk Audit Rules")).toBeDefined();
    expect(screen.getByText("Leverage check")).toBeDefined();

    const evidenceButtons = screen.getAllByRole("button", { name: "View evidence" });
    fireEvent.click(evidenceButtons[0]);
    expect(
      await screen.findByRole("dialog", { name: "Figure Evidence & Provenance" }),
    ).toBeDefined();
    expect(await screen.findByText("180000")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});
