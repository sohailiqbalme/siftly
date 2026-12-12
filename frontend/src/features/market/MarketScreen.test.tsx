import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import "../../i18n";
import { ApiError, getMacro } from "../../api/client";
import type { MacroData } from "../../api/client";
import { MarketScreen } from "./MarketScreen";

// The mock wraps the real client; the default behaviour is the synthetic
// macro fixture below, and individual tests override it for one call.
vi.mock("../../api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../../api/client")>();
  return {
    ...actual,
    getMacro: vi.fn(async (): Promise<MacroData> => SYNTHETIC_MACRO),
  };
});

const mockedGetMacro = vi.mocked(getMacro);

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: true, status: 200, json: async () => ({}) })),
  );
});

afterEach(() => {
  cleanup();
  mockedGetMacro.mockClear();
  vi.unstubAllGlobals();
});

/** Clearly synthetic fixture: never a real macro figure. */
const SYNTHETIC_MACRO: MacroData = {
  indicators: [
    {
      id: "treasury_10y",
      source: "US Treasury",
      value: "4.321",
      unit: "%",
      period: "2026-12-11",
      observedOn: "2026-12-11",
      retrievedAt: "2026-12-12T00:00:00Z",
      derived: false,
    },
    {
      id: "treasury_10y_2y_spread",
      source: "US Treasury",
      value: "-0.123",
      unit: "pp",
      period: "2026-12-11",
      observedOn: "2026-12-11",
      retrievedAt: "2026-12-12T00:00:00Z",
      derived: true,
    },
    {
      id: "cpi_yoy",
      source: "BLS",
      value: "2.345",
      unit: "%",
      period: "2026-11",
      observedOn: "2026-11-30",
      retrievedAt: "2026-12-12T00:00:00Z",
      derived: true,
    },
  ],
  unavailable: [
    {
      id: "real_gdp_growth",
      source: "BEA",
      reason: "BEA key not configured (synthetic).",
    },
    { id: "pce_yoy", source: "BEA", reason: "" },
  ],
};

describe("MarketScreen", () => {
  test("shows a loading skeleton in the macro section first", async () => {
    render(<MarketScreen />);
    expect(screen.getByRole("status", { name: "Loading…" })).toBeDefined();
    expect(screen.getByText("Macro numbers (BLS / BEA / Treasury)")).toBeDefined();
    // Let the load settle inside act so no update leaks past the test.
    expect(await screen.findByText("Treasury 10-year yield")).toBeDefined();
  });

  test("renders real macro indicators with value, unit, source, date and derived labels", async () => {
    render(<MarketScreen />);
    expect(screen.getByText("Is risk building up?")).toBeDefined();
    expect(await screen.findByText("Treasury 10-year yield")).toBeDefined();
    expect(screen.getByText("4.321 %")).toBeDefined();
    expect(screen.getAllByText("US Treasury · 2026-12-11 · 2026-12-11")).toHaveLength(2);
    expect(screen.getByText("Treasury 10-year minus 2-year spread")).toBeDefined();
    expect(screen.getByText("-0.123 pp")).toBeDefined();
    expect(screen.getByText("CPI inflation, year on year")).toBeDefined();
    expect(screen.getByText("2.345 %")).toBeDefined();
    expect(screen.getByText("BLS · 2026-11 · 2026-11-30")).toBeDefined();
    // Both derived values are labelled, with the plain explanation.
    expect(screen.getAllByText("Derived")).toHaveLength(2);
    expect(screen.getByText(/Derived means calculated from the source series/)).toBeDefined();
    expect(mockedGetMacro).toHaveBeenCalledTimes(1);
  });

  test("lists unavailable indicators honestly with source and reason", async () => {
    render(<MarketScreen />);
    expect(await screen.findByText("Not available from their source right now")).toBeDefined();
    expect(
      screen.getByText(
        "Real GDP growth (BEA): not available — BEA key not configured (synthetic).",
      ),
    ).toBeDefined();
    expect(screen.getByText("PCE inflation, year on year (BEA): not available.")).toBeDefined();
  });

  test("the other seven sections stay Not available, naming their missing source", async () => {
    render(<MarketScreen />);
    expect(await screen.findByText("Treasury 10-year yield")).toBeDefined();
    for (const heading of [
      "Index cards",
      "Sector moves, 1 month",
      "Market breadth",
      "Risk meter",
      "Earnings calendar",
      "Desk wire",
      "Watchlist vs S&P 500",
    ]) {
      expect(screen.getByText(heading)).toBeDefined();
    }
    for (const note of [
      "Not available yet — no licensed index and sector price feed is connected (decision B2).",
      "Not available yet — the sector heatmap needs a licensed index and sector price feed (decision B2).",
      "Not available yet — advancer and decliner counts need a licensed index and sector price feed (decision B2).",
      "Not available yet — the risk dials need a licensed index and sector price feed (decision B2).",
      "Not available yet — no earnings-calendar source is connected.",
      "Not available yet — no dated events feed is connected.",
      "Not available yet — index comparison needs a licensed index and sector price feed (decision B2).",
    ]) {
      expect(screen.getByText(note)).toBeDefined();
    }
    // One Retry per unavailable section; the macro section loaded, so
    // it carries no Retry of its own.
    expect(screen.getAllByRole("button", { name: /^Retry:/ })).toHaveLength(7);
    expect(screen.queryByRole("alert")).toBeNull();
  });

  test("a whole-section macro failure shows the error with Retry, and Retry reloads", async () => {
    mockedGetMacro.mockRejectedValueOnce(new ApiError({ code: "network_error", message: "" }, 0));
    render(<MarketScreen />);
    expect(await screen.findByRole("alert")).toBeDefined();
    expect(screen.getByText("The server could not be reached. Please try again.")).toBeDefined();
    // The other sections still render their honest notes.
    expect(screen.getByText("Sector moves, 1 month")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByText("Treasury 10-year yield")).toBeDefined();
    expect(mockedGetMacro).toHaveBeenCalledTimes(2);
  });

  test("an empty macro response says so plainly, with no invented figure", async () => {
    mockedGetMacro.mockResolvedValueOnce({ indicators: [], unavailable: [] });
    render(<MarketScreen />);
    expect(
      await screen.findByText(
        "Not available — no macro numbers were returned by BLS, BEA or the Treasury.",
      ),
    ).toBeDefined();
    expect(screen.queryByRole("table")).toBeNull();
  });
});
