import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { PeersScreen } from "./PeersScreen";

initI18n();

/**
 * Fixtures are synthetic test numbers only — invented here for the test,
 * never real data and never brief section-5 numbers. Tickers are plainly
 * made up (SYN1/SYN2/SYN3, PEER-A/B/C).
 */

type RouteHandler = (url: string, init: RequestInit | undefined) => unknown;

function mockFetch(handler: RouteHandler) {
  return vi.fn(async (url: string, init?: RequestInit) => {
    const body = handler(url, init);
    if (body instanceof Error) throw body;
    // A handler may return a Response-like object (e.g. errorResponse);
    // pass it through as-is instead of wrapping it as a JSON body.
    if (typeof body === "object" && body !== null && "ok" in body) return body;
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

const SECTORS = {
  "Synthetic Sector": ["SYN1", "SYN2"],
  "Other Sector": ["SYN3"],
};

function companyFor(ticker: string) {
  const sector =
    Object.entries(SECTORS).find(([, tickers]) => tickers.includes(ticker))?.[0] ??
    "Synthetic Sector";
  return {
    company_id: `c-${ticker.toLowerCase()}`,
    name: `Synthetic ${ticker}`,
    sector,
    market_code: "US",
    fiscal_year_end_month: 12,
    external_ids: { ticker, sec_cik: "0000000001" },
    contract_version: "1.0.0",
  };
}

/** Synthetic company value per ticker per metric. */
const COMPANY_VALUES: Record<string, Record<string, number>> = {
  SYN1: { "MET-025": 2.5, "MET-008": 0.35, "MET-020": 12.5, "MET-001": 0.07, "MET-011": 0.9 },
  SYN2: { "MET-025": 3.3, "MET-008": 0.28, "MET-020": 9.9, "MET-001": 0.11, "MET-011": 1.2 },
  SYN3: { "MET-025": 4.4, "MET-008": 0.41, "MET-020": 15.5, "MET-001": 0.05, "MET-011": 0.6 },
};

/** Synthetic peer band per metric (three peers, so the median renders). */
const PEER_DATA: Record<
  string,
  { peers: { ticker: string; value: number }[]; median: number; min: number; max: number }
> = {
  "MET-025": {
    peers: [
      { ticker: "PEER-A", value: 1.1 },
      { ticker: "PEER-B", value: 2.2 },
      { ticker: "PEER-C", value: 3.3 },
    ],
    median: 2.2,
    min: 1.1,
    max: 3.3,
  },
  "MET-008": {
    peers: [
      { ticker: "PEER-A", value: 0.2 },
      { ticker: "PEER-B", value: 0.3 },
      { ticker: "PEER-C", value: 0.4 },
    ],
    median: 0.3,
    min: 0.2,
    max: 0.4,
  },
  "MET-020": {
    peers: [
      { ticker: "PEER-A", value: 8.8 },
      { ticker: "PEER-B", value: 11.6 },
      { ticker: "PEER-C", value: 14.4 },
    ],
    median: 11.6,
    min: 8.8,
    max: 14.4,
  },
  "MET-001": {
    peers: [
      { ticker: "PEER-A", value: 0.03 },
      { ticker: "PEER-B", value: 0.06 },
      { ticker: "PEER-C", value: 0.09 },
    ],
    median: 0.06,
    min: 0.03,
    max: 0.09,
  },
  "MET-011": {
    peers: [
      { ticker: "PEER-A", value: 0.5 },
      { ticker: "PEER-B", value: 1.0 },
      { ticker: "PEER-C", value: 1.5 },
    ],
    median: 1.0,
    min: 0.5,
    max: 1.5,
  },
};

const METRIC_NAMES: Record<string, string> = {
  "MET-025": "Altman Z-Score",
  "MET-008": "Return on invested capital (ROIC)",
  "MET-020": "Price to earnings (P/E)",
  "MET-001": "Revenue growth",
  "MET-011": "Debt to equity",
};

function reportFor(ticker: string) {
  const values = COMPANY_VALUES[ticker] ?? {};
  return {
    report_id: `r-${ticker.toLowerCase()}`,
    company_id: `c-${ticker.toLowerCase()}`,
    created_at: "2026-12-10T00:00:00Z",
    metrics: {
      status: "available",
      reason: "",
      results: Object.entries(values).map(([metric_id, value]) => ({
        metric_id,
        status: "computed",
        value,
      })),
      chart_series: Object.entries(values).map(([metric_id, value]) => ({
        metric_id,
        values: [null, null, null, null, value],
      })),
    },
    findings: { status: "available", reason: "", results: [] },
    peers: { status: "available", reason: "", comparison: null },
    data_quality: { status: "available", reason: "", provenance_complete: true },
    contract_version: "1.0.0",
  };
}

function comparisonsFor(omit: string[] = []) {
  return {
    comparisons: Object.keys(METRIC_NAMES)
      .filter((metric_id) => !omit.includes(metric_id))
      .map((metric_id) => ({
        metric_id,
        name: METRIC_NAMES[metric_id],
        peer_values: PEER_DATA[metric_id].peers,
        peer_median: PEER_DATA[metric_id].median,
        peer_min: PEER_DATA[metric_id].min,
        peer_max: PEER_DATA[metric_id].max,
      })),
  };
}

function mockBackend(omitFor: (ticker: string) => string[] = () => []) {
  return vi.stubGlobal(
    "fetch",
    mockFetch((url) => {
      if (url === "/api/v1/acquisition/companies/candidates") {
        return { prototype_test_set: ["SYN1"], sectors: SECTORS };
      }
      if (url.startsWith("/api/v1/acquisition/companies/search")) {
        const query = new URL(url, "http://localhost").searchParams.get("q") ?? "";
        const ticker = query.toUpperCase();
        return { companies: [companyFor(ticker)] };
      }
      if (url.startsWith("/api/v1/evidence/companies/")) {
        const id = url.split("/").pop() ?? "";
        return reportFor(id.replace(/^c-/, "").toUpperCase());
      }
      if (url.startsWith("/api/v1/peers/companies/")) {
        const id = url.split("/").pop() ?? "";
        const ticker = id.replace(/^c-/, "").toUpperCase();
        return comparisonsFor(omitFor(ticker));
      }
      throw new Error(`Unexpected fetch: ${url}`);
    }),
  );
}

function renderPeers(
  props: {
    watchlist?: string[];
    onToggleWatchlist?: (ticker: string) => void;
    onAskQuestion?: (question: string) => void;
    onSelectCompany?: (ticker: string) => void;
  } = {},
) {
  return render(
    <PeersScreen
      watchlist={props.watchlist ?? []}
      onToggleWatchlist={props.onToggleWatchlist ?? (() => undefined)}
      onAskQuestion={props.onAskQuestion ?? (() => undefined)}
      onSelectCompany={props.onSelectCompany ?? (() => undefined)}
    />,
  );
}

beforeEach(() => {
  mockBackend();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  Object.defineProperty(window.navigator, "onLine", { value: true, configurable: true });
});

describe("PeersScreen", () => {
  test("renders the five number lines in fixed order from the backend", async () => {
    const onSelectCompany = vi.fn();
    renderPeers({ onSelectCompany });
    expect(screen.getByRole("heading", { name: /Where each company sits/ })).toBeDefined();
    await screen.findByRole("heading", { name: "Altman Z-Score" });
    expect(screen.getByRole("button", { name: "All sectors" })).toBeDefined();
    expect(screen.getByRole("button", { name: "Synthetic Sector" })).toBeDefined();
    expect(screen.getByRole("button", { name: "Other Sector" })).toBeDefined();
    const select = screen.getByLabelText("Choose a company") as HTMLSelectElement;
    expect(select.value).toBe("SYN1");
    expect(onSelectCompany).toHaveBeenCalledWith("SYN1");
    const headings = screen
      .getAllByRole("heading", { level: 2 })
      .map((heading) => heading.textContent);
    // v6: company-rows heading first, median/range summary last; the
    // five number lines keep their fixed order between them.
    expect(headings).toEqual([
      "Choose peers yourself",
      "Companies",
      "Altman Z-Score",
      "Return on invested capital (ROIC)",
      "Price to earnings (P/E)",
      "Revenue growth",
      "Debt to equity",
      "Median and range summary",
    ]);
    // Synthetic SYN1 values, formatted with one decimal.
    expect(screen.getAllByText("2.50").length).toBeGreaterThan(0);
    expect(screen.getAllByText("12.50×").length).toBeGreaterThan(0);
    expect(
      screen.getAllByText(/Peer median 2\.20; peer range 1\.10 to 3\.30\./).length,
    ).toBeGreaterThan(0);
  });

  test("a metric missing from the comparison still renders as Not available", async () => {
    vi.unstubAllGlobals();
    mockBackend((ticker) => (ticker === "SYN1" ? ["MET-020"] : []));
    renderPeers();
    await screen.findByRole("heading", { name: "Altman Z-Score" });
    const headings = screen
      .getAllByRole("heading", { level: 2 })
      .map((heading) => heading.textContent);
    // v6: company-rows heading first, median/range summary last; the
    // five number lines keep their fixed order between them.
    expect(headings).toEqual([
      "Choose peers yourself",
      "Companies",
      "Altman Z-Score",
      "Return on invested capital (ROIC)",
      "Price to earnings (P/E)",
      "Revenue growth",
      "Debt to equity",
      "Median and range summary",
    ]);
    // 1 number line + 3 price cells + 3 median/range cells for the
    // missing metric.
    expect(screen.getAllByText("Not available")).toHaveLength(7);
  });

  test("a sector pill changes the viewed company and loads its peers", async () => {
    const onSelectCompany = vi.fn();
    renderPeers({ onSelectCompany });
    await screen.findByRole("heading", { name: "Altman Z-Score" });
    fireEvent.click(screen.getByRole("button", { name: "Other Sector" }));
    const select = screen.getByLabelText("Choose a company") as HTMLSelectElement;
    await waitFor(() => expect(select.value).toBe("SYN3"));
    expect(onSelectCompany).toHaveBeenCalledWith("SYN3");
    await waitFor(() => {
      expect(screen.getAllByText("4.40").length).toBeGreaterThan(0);
    });
  });

  test("changing the company select loads that company's peers", async () => {
    const onSelectCompany = vi.fn();
    renderPeers({ onSelectCompany });
    await screen.findByRole("heading", { name: "Altman Z-Score" });
    fireEvent.change(screen.getByLabelText("Choose a company"), {
      target: { value: "SYN2" },
    });
    expect(onSelectCompany).toHaveBeenCalledWith("SYN2");
    await waitFor(() => {
      expect(screen.getAllByText("3.30").length).toBeGreaterThan(0);
    });
  });

  test("watchlist button toggles the viewed company", async () => {
    const onToggleWatchlist = vi.fn();
    renderPeers({ watchlist: [], onToggleWatchlist });
    await screen.findByRole("heading", { name: "Altman Z-Score" });
    const addButton = screen.getByRole("button", { name: "Add to watchlist" });
    fireEvent.click(addButton);
    expect(onToggleWatchlist).toHaveBeenCalledWith("SYN1");
  });

  test("watchlist button offers removal when the company is watched", async () => {
    const onToggleWatchlist = vi.fn();
    renderPeers({ watchlist: ["SYN1"], onToggleWatchlist });
    await screen.findByRole("heading", { name: "Altman Z-Score" });
    fireEvent.click(screen.getByRole("button", { name: "Remove from watchlist" }));
    expect(onToggleWatchlist).toHaveBeenCalledWith("SYN1");
  });

  test("watchlist-only with an empty watchlist shows the empty state", async () => {
    renderPeers({ watchlist: [] });
    await screen.findByRole("heading", { name: "Altman Z-Score" });
    fireEvent.click(screen.getByLabelText("Show my watchlist only"));
    expect(
      await screen.findByText(
        "No company matches this choice. Clear the filters to see all companies.",
      ),
    ).toBeDefined();
    expect(screen.queryByRole("heading", { name: "Altman Z-Score" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Show all companies" }));
    expect(await screen.findByRole("heading", { name: "Altman Z-Score" })).toBeDefined();
  });

  test("watchlist-only limits the company select to watched companies", async () => {
    renderPeers({ watchlist: ["SYN2"] });
    await screen.findByRole("heading", { name: "Altman Z-Score" });
    fireEvent.click(screen.getByLabelText("Show my watchlist only"));
    const select = screen.getByLabelText("Choose a company") as HTMLSelectElement;
    await waitFor(() => expect(select.value).toBe("SYN2"));
    expect(select.options).toHaveLength(1);
  });

  test("the question bar calls onAskQuestion with the typed question", async () => {
    const onAskQuestion = vi.fn();
    renderPeers({ onAskQuestion });
    await screen.findByRole("heading", { name: "Altman Z-Score" });
    fireEvent.change(screen.getByLabelText("Ask one question across all companies"), {
      target: { value: "How do the Altman scores compare?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(onAskQuestion).toHaveBeenCalledWith("How do the Altman scores compare?");
  });

  test("getPeers failing after candidates succeed shows ErrorState and Retry reloads", async () => {
    vi.unstubAllGlobals();
    let peersCalls = 0;
    vi.stubGlobal(
      "fetch",
      mockFetch((url) => {
        if (url === "/api/v1/acquisition/companies/candidates") {
          return { prototype_test_set: ["SYN1"], sectors: SECTORS };
        }
        if (url.startsWith("/api/v1/acquisition/companies/search")) {
          const query = new URL(url, "http://localhost").searchParams.get("q") ?? "";
          return { companies: [companyFor(query.toUpperCase())] };
        }
        if (url.startsWith("/api/v1/evidence/companies/")) {
          const id = url.split("/").pop() ?? "";
          return reportFor(id.replace(/^c-/, "").toUpperCase());
        }
        if (url.startsWith("/api/v1/peers/companies/")) {
          peersCalls += 1;
          if (peersCalls === 1) {
            return errorResponse(500, {
              error: "internal_error",
              message: "Peers unavailable.",
              message_ur: "",
              request_id: "req-test-peers",
            });
          }
          return comparisonsFor();
        }
        throw new Error(`Unexpected fetch: ${url}`);
      }),
    );
    renderPeers();
    expect(await screen.findByText("Peers unavailable.")).toBeDefined();
    expect(screen.getByText("req-test-peers")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByRole("heading", { name: "Altman Z-Score" })).toBeDefined();
  });

  test("empty candidates show the empty state, not five Not available lines", async () => {
    vi.unstubAllGlobals();
    vi.stubGlobal(
      "fetch",
      mockFetch((url) => {
        if (url === "/api/v1/acquisition/companies/candidates") {
          return { prototype_test_set: [], sectors: {} };
        }
        throw new Error(`Unexpected fetch: ${url}`);
      }),
    );
    renderPeers();
    expect(await screen.findByText("No companies to show yet.")).toBeDefined();
    expect(screen.getByRole("button", { name: "Retry" })).toBeDefined();
    expect(screen.queryByText("Not available")).toBeNull();
  });

  test("all five metrics missing renders five Not available lines", async () => {
    vi.unstubAllGlobals();
    mockBackend(() => ["MET-025", "MET-008", "MET-020", "MET-001", "MET-011"]);
    renderPeers();
    await screen.findByRole("heading", { name: "Altman Z-Score" });
    // 5 number lines + 3 price cells + 15 median/range cells.
    expect(screen.getAllByText("Not available")).toHaveLength(23);
  });

  test("an API error shows ErrorState and Retry re-runs the load", async () => {
    vi.unstubAllGlobals();
    let calls = 0;
    vi.stubGlobal(
      "fetch",
      mockFetch((url) => {
        if (url === "/api/v1/acquisition/companies/candidates") {
          calls += 1;
          if (calls === 1) {
            return errorResponse(500, {
              error: "internal_error",
              message: "Candidates unavailable.",
              message_ur: "امیدوار دستیاب نہیں۔",
              request_id: "req-test-1",
            });
          }
          return { prototype_test_set: ["SYN1"], sectors: SECTORS };
        }
        if (url.startsWith("/api/v1/acquisition/companies/search")) {
          const query = new URL(url, "http://localhost").searchParams.get("q") ?? "";
          return { companies: [companyFor(query.toUpperCase())] };
        }
        if (url.startsWith("/api/v1/evidence/companies/")) {
          const id = url.split("/").pop() ?? "";
          return reportFor(id.replace(/^c-/, "").toUpperCase());
        }
        if (url.startsWith("/api/v1/peers/companies/")) {
          return comparisonsFor();
        }
        throw new Error(`Unexpected fetch: ${url}`);
      }),
    );
    renderPeers();
    expect(await screen.findByText("Candidates unavailable.")).toBeDefined();
    expect(screen.getByText("req-test-1")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByRole("heading", { name: "Altman Z-Score" })).toBeDefined();
  });
  test("company rows are alphabetical by default, user-sortable, starred, price not available, no rank column", async () => {
    const onToggleWatchlist = vi.fn();
    renderPeers({ onToggleWatchlist });
    await screen.findByRole("heading", { name: "Altman Z-Score" });
    const table = within(screen.getByLabelText("Companies")).getByRole("table") as HTMLTableElement;
    const rowTickers = () =>
      Array.from(table.querySelectorAll("tbody tr")).map(
        (row) => row.querySelector("td")?.textContent,
      );
    expect(rowTickers()).toEqual(["SYN1", "SYN2", "SYN3"]);
    expect(within(table).queryByText(/rank/i)).toBeNull();
    expect(screen.getByText(/Prices are not shown here/)).toBeDefined();
    // User-chosen sort: by sector puts Other Sector (SYN3) first.
    fireEvent.click(screen.getByRole("button", { name: "Sort by Sector" }));
    expect(rowTickers()).toEqual(["SYN3", "SYN1", "SYN2"]);
    fireEvent.click(screen.getByRole("button", { name: "Add SYN2 to watchlist" }));
    expect(onToggleWatchlist).toHaveBeenCalledWith("SYN2");
    // Median/range summary from the real comparison.
    expect(screen.getByRole("heading", { name: "Median and range summary" })).toBeDefined();
    expect(screen.getByText("Peer median")).toBeDefined();
  });
  test("manual peer selection offers checkboxes and requires a choice", async () => {
    renderPeers();
    await screen.findByRole("heading", { name: "Altman Z-Score" });
    expect(screen.getByRole("heading", { name: "Choose peers yourself" })).toBeDefined();
    // Target SYN1 is never offered as its own peer; SYN2/SYN3 are.
    const checkboxes = screen.getAllByRole("checkbox");
    expect(checkboxes.length).toBeGreaterThanOrEqual(2);
    fireEvent.click(screen.getByRole("button", { name: "Compare selected peers" }));
    expect(await screen.findByText("Select at least one peer company.")).toBeDefined();
    expect(screen.getByRole("button", { name: "Use automatic peers" })).toBeDefined();
    expect(screen.getByRole("button", { name: "Professional view" })).toBeDefined();
  });
});
