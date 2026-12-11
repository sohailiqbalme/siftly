import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import "../../i18n";
import { ApiError, getSources } from "../../api/client";
import { SourcesScreen } from "./SourcesScreen";

// The mock wraps the real client: the default behaviour is the real
// getSources() (cards from the i18n bundle), and individual tests override
// it for one call.
vi.mock("../../api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../../api/client")>();
  return {
    ...actual,
    getSources: vi.fn(() => actual.getSources()),
  };
});

const mockedGetSources = vi.mocked(getSources);

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: true, status: 200, json: async () => ({}) })),
  );
});

afterEach(() => {
  cleanup();
  mockedGetSources.mockClear();
  vi.unstubAllGlobals();
});

describe("SourcesScreen", () => {
  test("shows a loading skeleton first", async () => {
    render(<SourcesScreen />);
    expect(screen.getByRole("status", { name: "Loading…" })).toBeDefined();
    // Let the load settle inside act so no update leaks past the test.
    await screen.findByText("SEC EDGAR");
  });

  test("renders one card per real source with its live or planned status", async () => {
    render(<SourcesScreen />);
    expect(await screen.findByText("SEC EDGAR")).toBeDefined();
    expect(screen.getByText("Sources")).toBeDefined();
    expect(screen.getByText("Licensed price provider")).toBeDefined();
    expect(screen.getByText("BLS / BEA / Treasury")).toBeDefined();
    expect(screen.getByText("13F filings (EDGAR)")).toBeDefined();
    expect(screen.getByText("Form 4 insider filings (EDGAR)")).toBeDefined();
    expect(screen.getByText("News headline tone")).toBeDefined();
    // EDGAR is the only live source today; the rest are planned or
    // not approved yet.
    expect(screen.getAllByText("Live")).toHaveLength(1);
    expect(screen.getAllByText("Planned")).toHaveLength(5);
    expect(document.querySelectorAll(".status-dot")).toHaveLength(1);
    expect(document.querySelectorAll(".status-dot-delayed")).toHaveLength(5);
    // Card copy comes from the i18n bundle, not invented here.
    expect(screen.getByText("Official company filings (10-K, 10-Q, 8-K).")).toBeDefined();
    expect(screen.getByText(/Filings as published/)).toBeDefined();
    expect(screen.getByText(/Provides the figures Siftly analyses/)).toBeDefined();
    expect(screen.getByText(/EDGAR never provides market prices/)).toBeDefined();
    expect(screen.getByText("No live source connected yet.")).toBeDefined();
  });

  test("explains the adapter model and the local-currency rule", async () => {
    render(<SourcesScreen />);
    expect(await screen.findByText("How a new market is added")).toBeDefined();
    expect(screen.getByText(/One data adapter per market/)).toBeDefined();
    expect(screen.getByText(/never silently converted/)).toBeDefined();
    expect(screen.getByText(/not approved \(decision D81\)/)).toBeDefined();
  });

  test("ends with the what-Siftly-never-does card", async () => {
    render(<SourcesScreen />);
    expect(await screen.findByText("What Siftly never does")).toBeDefined();
    for (const item of [
      "No advice",
      "No prediction",
      "No trading",
      "No ranking",
      "No sentiment scores",
    ]) {
      expect(screen.getByText(item)).toBeDefined();
    }
  });

  test("an empty sources list shows the empty state", async () => {
    mockedGetSources.mockResolvedValueOnce([]);
    render(<SourcesScreen />);
    expect(await screen.findByText("No data sources to show yet.")).toBeDefined();
    expect(screen.queryByText("SEC EDGAR")).toBeNull();
  });

  test("an error shows Retry, and retry loads the cards", async () => {
    mockedGetSources.mockRejectedValueOnce(new ApiError({ code: "network_error", message: "" }, 0));
    render(<SourcesScreen />);
    expect(await screen.findByRole("alert")).toBeDefined();
    expect(screen.getByText("The server could not be reached. Please try again.")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByText("SEC EDGAR")).toBeDefined();
    expect(mockedGetSources).toHaveBeenCalledTimes(2);
  });
});
