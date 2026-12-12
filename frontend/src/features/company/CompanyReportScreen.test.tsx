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

function emptyReportFixture() {
  return {
    report_id: "r-syn",
    company_id: "c-syn",
    created_at: "2026-12-10T00:00:00Z",
    metrics: { status: "available", reason: "", results: [], chart_series: [] },
    findings: { status: "available", reason: "", findings: [] },
    peers: { status: "available", reason: "", comparison: null },
    data_quality: { status: "available", reason: "", provenance_complete: true },
    contract_version: "1.0.0",
  };
}

type RouteHandler = (url: string, init: RequestInit | undefined) => unknown;

function mockFetch(handler: RouteHandler) {
  return vi.fn(async (url: string, init?: RequestInit) => {
    const body = handler(url, init);
    if (body instanceof Error) throw body;
    // A handler may return routeError(...) to fail that one route.
    if (
      body !== null &&
      typeof body === "object" &&
      (body as { __routeError?: unknown }).__routeError === true
    ) {
      return body as ReturnType<typeof errorResponse>;
    }
    return {
      ok: true,
      status: 200,
      json: async () => body,
    };
  });
}

/** Fail one route with an HTTP error response (see mockFetch). */
function routeError(status: number, body: unknown) {
  return { ...errorResponse(status, body), __routeError: true };
}

/** No stored price bar: the price endpoint answers the standard 404. */
function noStoredPrice() {
  return routeError(404, {
    code: "not_available",
    message: "No stored price bar for this company.",
    message_ur: "اس کمپنی کی محفوظ قیمت نہیں ہے۔",
    request_id: "req-syn",
  });
}

function errorResponse(status: number, body: unknown) {
  return {
    ok: false,
    status,
    json: async () => body,
  };
}

/** Success routes: the real client calls search, evidence, peers and
 * the latest-price endpoint (404: no stored bar) — the summary is built
 * from the fetched report, never from an /explain call. */
function successHandler() {
  return (url: string) => {
    if (url.includes("/acquisition/companies/search")) return { companies: [SYN_COMPANY] };
    if (url.endsWith("/price")) return noStoredPrice();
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
    // Header only on Overview; the number line lives on the Peers tab.
    expect(screen.getAllByText("Synthetic Test Company")).toHaveLength(1);
    expect(screen.getByText("Synthetic Sector")).toBeDefined();

    // The real client never invents a price: all four key figures are
    // Not available, each with its source chip.
    expect(screen.getByText("Key figures")).toBeDefined();
    expect(screen.getAllByText("Not available")).toHaveLength(4);
    expect(screen.getAllByText("Free EOD price provider")).toHaveLength(4); // 3 key figures + header price chip
    // One chip on the EPS-growth figure (number line is on Peers tab).
    expect(screen.getAllByText("SEC EDGAR")).toHaveLength(1);

    // Scores are all null today.
    expect(screen.getByText("Scores by area")).toBeDefined();
    expect(
      screen.getAllByText(
        "Not available yet — Value, Quality and Growth scores are not defined in the backend (decision D69).",
      ),
    ).toHaveLength(3);
  });

  test("renders number lines, the chart, and the verified summary", async () => {
    vi.stubGlobal("fetch", mockFetch(successHandler()));
    render(<CompanyReportScreen ticker="SYN" onOpenAssistant={() => {}} />);

    expect(await screen.findByText("SYN")).toBeDefined();
    fireEvent.click(screen.getByRole("tab", { name: "Peers" }));
    expect(screen.getByText("Where it sits")).toBeDefined();
    // Once as the number-line heading, once as the table caption.
    expect(screen.getAllByText("Debt-to-equity")).toHaveLength(2);
    // Once in the value line, once in the text-alternative table.
    expect(screen.getAllByText("12.5")).toHaveLength(2);

    fireEvent.click(screen.getByRole("tab", { name: "Overview" }));
    // Chart: first metric with a trail value, five annual points.
    expect(screen.getByText("Debt-to-equity: 5-year trail")).toBeDefined();
    expect(screen.getByRole("img", { name: "Debt-to-equity, 5-year trail" })).toBeDefined();
    expect(
      screen.getByText(
        "Debt-to-equity — 5-year trail: 1: Not available, 2: Not available, 3: 10.0, 4: 11.0, 5: 12.0.",
      ),
    ).toBeDefined();
    // The chart's text alternative is linked from the chart.
    expect(document.querySelector("[aria-describedby='company-chart-text']")).not.toBeNull();
    // No price-history note under a rendered chart.
    expect(screen.queryByText(/no price-history chart is connected/)).toBeNull();

    // Verified summary with the verifier badge: one line per computed
    // figure in the fetched report, quoted verbatim.
    expect(screen.getByText("What the verified figures say")).toBeDefined();
    expect(screen.getByText("Metric Debt-to-equity (MET-SYN): 12.5.")).toBeDefined();
    expect(screen.getByText("Verifier: all figures matched")).toBeDefined();
  });

  test("renders the not-available sections for fair value, analysts, ownership and insiders", async () => {
    vi.stubGlobal("fetch", mockFetch(successHandler()));
    render(<CompanyReportScreen ticker="SYN" onOpenAssistant={() => {}} />);

    // Fair value is in the right rail on load.
    expect(await screen.findByText("Fair value")).toBeDefined();
    expect(
      screen.getByText(
        "Not available yet — fair value is not one of the published formulas and no fair-value model is approved (decision D69).",
      ),
    ).toBeDefined();
    fireEvent.click(screen.getByRole("tab", { name: "Valuation" }));
    expect(screen.getByText("Analyst ratings")).toBeDefined();
    expect(
      screen.getByText("Not available yet — no analyst-ratings source is connected."),
    ).toBeDefined();
    fireEvent.click(screen.getByRole("tab", { name: "Ownership" }));
    expect(screen.getByRole("heading", { name: "Ownership" })).toBeDefined();
    expect(
      screen.getByText("Not available yet — no 13F ownership source is connected."),
    ).toBeDefined();
    expect(screen.getByText("Insider activity")).toBeDefined();
    expect(
      screen.getByText("Not available yet — no Form 4 insider-filings source is connected."),
    ).toBeDefined();
  });

  test("shows a named empty-summary message with Retry when the report has no figures", async () => {
    // A report with no computed metrics and no findings yields an empty
    // summary: the section names the missing explanation and offers Retry.
    // (The verifier-failed branch is unreachable from the mount now: the
    // summary is built verbatim from the fetched report's own figures, so
    // its figures match by construction whenever it is non-empty.)
    vi.stubGlobal(
      "fetch",
      mockFetch((url: string) => {
        if (url.includes("/acquisition/companies/search")) return { companies: [SYN_COMPANY] };
        if (url.includes("/peers/companies/")) return PEERS_FIXTURE;
        if (url.includes("/evidence/companies/")) return emptyReportFixture();
        if (url.endsWith("/price")) return noStoredPrice();
        return {};
      }),
    );
    render(<CompanyReportScreen ticker="SYN" onOpenAssistant={() => {}} />);

    expect(await screen.findByText("What the verified figures say")).toBeDefined();
    expect(screen.getByText("Explanation: Not available")).toBeDefined();
    const summarySection = screen.getByText("What the verified figures say").closest("section");
    expect(summarySection?.querySelector("button")).not.toBeNull();
  });

  test("shows the chart error state when no metric trail has a value", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch((url: string) => {
        if (url.includes("/acquisition/companies/search")) return { companies: [SYN_COMPANY] };
        if (url.includes("/peers/companies/")) return PEERS_FIXTURE;
        if (url.includes("/evidence/companies/")) {
          return reportFixture([null, null, null]);
        }
        if (url.endsWith("/price")) return noStoredPrice();
        return {};
      }),
    );
    render(<CompanyReportScreen ticker="SYN" onOpenAssistant={() => {}} />);

    expect(await screen.findByText("5-year trail")).toBeDefined();
    expect(screen.getByText(/no price-history chart is connected/)).toBeDefined();
    expect(screen.queryByRole("img", { name: "Debt-to-equity, 5-year trail" })).toBeNull();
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

  test("fair-value section shows a plain note naming D69, with Retry", async () => {
    vi.stubGlobal("fetch", mockFetch(successHandler()));
    render(<CompanyReportScreen ticker="SYN" onOpenAssistant={() => {}} />);

    expect(await screen.findByText("Fair value")).toBeDefined();
    expect(screen.getByText(/no fair-value model is approved \(decision D69\)/)).toBeDefined();
    const fairValueSection = screen.getByText("Fair value").closest("section");
    expect(fairValueSection?.querySelector("button")).not.toBeNull();
    // The same holds for the other no-source sections, on their tabs.
    fireEvent.click(screen.getByRole("tab", { name: "Valuation" }));
    expect(
      screen.getByText("Analyst ratings").closest("section")?.querySelector("button"),
    ).not.toBeNull();
    fireEvent.click(screen.getByRole("tab", { name: "Ownership" }));
    for (const heading of ["Ownership", "Insider activity"]) {
      const section = screen.getByRole("heading", { name: heading }).closest("section");
      expect(section?.querySelector("button")).not.toBeNull();
    }
  });

  test("shows the empty-comparisons note when the company has no metrics", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch((url: string) => {
        if (url.includes("/acquisition/companies/search")) return { companies: [SYN_COMPANY] };
        if (url.includes("/peers/companies/")) return { ...PEERS_FIXTURE, comparisons: [] };
        if (url.includes("/evidence/companies/")) {
          return reportFixture(["10.0", "11.0", "12.0"]);
        }
        if (url.endsWith("/price")) return noStoredPrice();
        return {};
      }),
    );
    render(<CompanyReportScreen ticker="SYN" onOpenAssistant={() => {}} />);

    expect(await screen.findByText("SYN")).toBeDefined();
    fireEvent.click(screen.getByRole("tab", { name: "Peers" }));
    expect(screen.getByText("Where it sits")).toBeDefined();
    expect(screen.getByText("No peer comparison for this company yet.")).toBeDefined();
  });

  test("Save shows the not-available message inline", async () => {
    vi.stubGlobal("fetch", mockFetch(successHandler()));
    render(<CompanyReportScreen ticker="SYN" onOpenAssistant={() => {}} />);

    expect(await screen.findByText("SYN")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Save this analysis" }));
    expect(
      await screen.findByText(/saved analyses are not stored by the backend \(decision D67\)/),
    ).toBeDefined();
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
    fireEvent.click(screen.getByRole("tab", { name: "Peers" }));
    expect(screen.getByText("No peer comparison for this company yet.")).toBeDefined();
    fireEvent.click(screen.getByRole("tab", { name: "Overview" }));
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
  test("financials, filings and evidence tabs list report figures with traces", async () => {
    vi.stubGlobal("fetch", mockFetch(successHandler()));
    render(<CompanyReportScreen ticker="SYN" onOpenAssistant={() => {}} />);
    expect(await screen.findByText("SYN")).toBeDefined();
    // Header price and ranges name the missing stored close.
    expect(screen.getByText(/Price: not available/)).toBeDefined();
    expect(screen.getByText(/52-week range: Not available/)).toBeDefined();
    fireEvent.click(screen.getByRole("tab", { name: "Financials" }));
    expect(screen.getByText("Financials from the report")).toBeDefined();
    fireEvent.click(screen.getByRole("tab", { name: "Filings" }));
    expect(screen.getByText("Filings behind these figures")).toBeDefined();
    fireEvent.click(screen.getByRole("tab", { name: "Evidence" }));
    expect(screen.getByText("Every figure, with its trace")).toBeDefined();
  });

  test("shows the real stored close with currency, date and provider chip when a bar exists", async () => {
    const baseHandler = successHandler();
    vi.stubGlobal(
      "fetch",
      mockFetch((url: string) => {
        if (url.endsWith("/price")) {
          return {
            close: "123.456",
            trade_date: "2026-12-11",
            provider: "twelve_data",
            currency: "USD",
          };
        }
        return baseHandler(url);
      }),
    );
    render(<CompanyReportScreen ticker="SYN" onOpenAssistant={() => {}} />);

    // Header: close + currency + as-of trade date, labelled delayed EOD.
    expect(
      await screen.findByText(
        "Price: 123.456 USD as of 2026-12-11 (end-of-day close, delayed — not a live price).",
      ),
    ).toBeDefined();
    // Provider source chip in the header and on the price key figure.
    expect(screen.getAllByText("twelve_data · 2026-12-11")).toHaveLength(2);
    // Key figure shows the close verbatim with its currency.
    expect(screen.getByText("123.456 USD")).toBeDefined();
    expect(screen.queryByText(/Price: not available/)).toBeNull();
    // Ranges and fair value stay Not available (no invented history, D69).
    expect(screen.getByText(/52-week range: Not available/)).toBeDefined();
    expect(screen.getByText(/Day and 52-week ranges are not available/)).toBeDefined();
    expect(
      screen.getByText(
        "Not available yet — fair value is not one of the published formulas and no fair-value model is approved (decision D69).",
      ),
    ).toBeDefined();
  });

  test("a failed price lookup keeps the Not available note and the report intact", async () => {
    const baseHandler = successHandler();
    vi.stubGlobal(
      "fetch",
      mockFetch((url: string) => {
        if (url.endsWith("/price")) {
          return routeError(500, { error: "server_error", message: "Price failed." });
        }
        return baseHandler(url);
      }),
    );
    render(<CompanyReportScreen ticker="SYN" onOpenAssistant={() => {}} />);

    expect(await screen.findByText("SYN")).toBeDefined();
    expect(screen.getByText(/Price: not available — no stored end-of-day close/)).toBeDefined();
    expect(screen.getByText("Key figures")).toBeDefined();
  });
});
