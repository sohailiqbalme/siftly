import { cleanup, render, screen } from "@testing-library/react";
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
    expect(screen.getByRole("status", { name: "Loading…" })).toBeDefined();
    // Let the rejected load settle inside act so no update leaks past the test.
    await screen.findByText("Not available yet — no sector-move source is connected.");
  });

  test("names the four sections, each with its own plain Not available note", async () => {
    render(<MarketScreen />);
    expect(screen.getByText("Is risk building up?")).toBeDefined();
    // The sections render once the load settles.
    expect(
      await screen.findByText("Not available yet — no sector-move source is connected."),
    ).toBeDefined();
    expect(screen.getByText("Sector moves, 1 month")).toBeDefined();
    expect(screen.getByText("Risk meter")).toBeDefined();
    expect(screen.getByText("Macro numbers (BLS / BEA / Treasury)")).toBeDefined();
    expect(screen.getByText("Watchlist vs S&P 500")).toBeDefined();
    // One plain status note per section — never an alert, never a Retry
    // that can never succeed on a permanently unavailable section.
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByRole("button", { name: "Retry" })).toBeNull();
    for (const note of [
      "Not available yet — no risk-meter source is connected.",
      "Not available yet — no BLS/BEA/Treasury macro source is connected.",
      "Not available yet — no index-comparison source is connected.",
    ]) {
      expect(screen.getByText(note)).toBeDefined();
    }
    expect(mockedGetMarket).toHaveBeenCalledTimes(1);
  });

  test("a successful load shows the sections with no notes and no error state", async () => {
    mockedGetMarket.mockResolvedValueOnce(SYNTHETIC_MARKET);
    render(<MarketScreen />);
    expect(await screen.findByText("Sector moves, 1 month")).toBeDefined();
    expect(screen.getByText("Risk meter")).toBeDefined();
    expect(screen.getByText("Macro numbers (BLS / BEA / Treasury)")).toBeDefined();
    expect(screen.getByText("Watchlist vs S&P 500")).toBeDefined();
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByText(/Not available yet/)).toBeNull();
  });
});
