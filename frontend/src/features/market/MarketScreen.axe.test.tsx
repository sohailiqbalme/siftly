import axe from "axe-core";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import "../../i18n";
import i18n from "../../i18n";
import { getMarket } from "../../api/client";
import type { MarketData } from "../../api/types";
import { MarketScreen } from "./MarketScreen";

// The mock wraps the real client: the default behaviour is the real
// getMarket() (throws not_available — no market backend exists), and this
// test overrides it for one call.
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

afterEach(async () => {
  cleanup();
  mockedGetMarket.mockClear();
  vi.unstubAllGlobals();
  await i18n.changeLanguage("en");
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

describe("MarketScreen axe smoke test", () => {
  // axe.run takes several seconds; the default 5s test timeout flakes under
  // load, so allow 15s. The assertions are unchanged.
  test("market screen with sections loaded has no axe violations", async () => {
    mockedGetMarket.mockResolvedValueOnce(SYNTHETIC_MARKET);
    render(<MarketScreen />);
    expect(await screen.findByText("Sector moves, 1 month")).toBeDefined();

    // jsdom cannot compute rendered colours, so colour contrast is checked
    // in a real browser, not here.
    const results = await axe.run(document.body, {
      rules: {
        "color-contrast": { enabled: false },
      },
    });
    expect(results.violations).toEqual([]);
  }, 15000);
});
