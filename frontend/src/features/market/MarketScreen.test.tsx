import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import "../../i18n";
import { getMarket } from "../../api/client";
import type { MarketData } from "../../api/types";
import { MarketScreen } from "./MarketScreen";

// The mock wraps the real client: the default behaviour is the real
// getMarket() (throws not_available — no market backend exists), and
// individual tests override it for one call.
vi.mock("../../api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../../api/client")>();
  return {
    ...actual,
    getMarket: vi.fn(() => actual.getMarket()),
  };
});

const mockedGetMarket = vi.mocked(getMarket);

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: true, status: 200, json: async () => ({}) })),
  );
});

afterEach(() => {
  cleanup();
  mockedGetMarket.mockClear();
  vi.unstubAllGlobals();
});

/** Clearly synthetic fixture: never a real market figure. */
const SYNTHETIC_MARKET: MarketData = {
  sectorMoves: [{ sector: "Test Sector", changePct1m: 9.9 }],
  riskMeter: [
    {
      name: "Test Dial",
      value: 1,
      median: 2,
      note: "Synthetic test note.",
      source: "Test source",
    },
  ],
  fred: [{ name: "Test Rate", value: "1.1", source: "Test source" }],
  watchlistReturns: [{ period: "Test 1M", basket: 1.1, index: 2.2 }],
};

describe("MarketScreen", () => {
  test("shows a loading skeleton first", async () => {
    render(<MarketScreen />);
    expect(screen.getByRole("status", { name: "Loading" })).toBeDefined();
    // Let the rejected load settle inside act so no update leaks past the test.
    await screen.findByRole("alert");
  });

  test("names the four sections above the Not available state", async () => {
    render(<MarketScreen />);
    expect(await screen.findByRole("alert")).toBeDefined();
    expect(screen.getByText("Is risk building up?")).toBeDefined();
    expect(screen.getByText("Sector moves, 1 month")).toBeDefined();
    expect(screen.getByText("Risk meter")).toBeDefined();
    expect(screen.getByText("Macro numbers (FRED)")).toBeDefined();
    expect(screen.getByText("Watchlist vs S&P 500")).toBeDefined();
    expect(
      screen.getByText("Not available yet — no real source is connected for market data."),
    ).toBeDefined();
    expect(screen.getByRole("button", { name: "Retry" })).toBeDefined();
  });

  test("retry calls getMarket again", async () => {
    render(<MarketScreen />);
    await screen.findByRole("alert");
    expect(mockedGetMarket).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    await screen.findByRole("alert");
    expect(mockedGetMarket).toHaveBeenCalledTimes(2);
  });

  test("a successful load shows the sections with no error state", async () => {
    mockedGetMarket.mockResolvedValueOnce(SYNTHETIC_MARKET);
    render(<MarketScreen />);
    expect(await screen.findByText("Sector moves, 1 month")).toBeDefined();
    expect(screen.getByText("Risk meter")).toBeDefined();
    expect(screen.getByText("Macro numbers (FRED)")).toBeDefined();
    expect(screen.getByText("Watchlist vs S&P 500")).toBeDefined();
    expect(screen.queryByRole("alert")).toBeNull();
  });
});
