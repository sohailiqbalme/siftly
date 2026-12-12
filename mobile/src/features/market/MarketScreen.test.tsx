import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test } from "vitest";
import { MarketScreen } from "./MarketScreen";
import "../../i18n";

describe("MarketScreen", () => {
  afterEach(cleanup);

  test("names the eight v6 sections, each Not available naming its source", () => {
    render(<MarketScreen />);
    expect(screen.getByText("Is risk building up?")).toBeDefined();
    for (const heading of [
      "Index cards",
      "Sector moves, 1 month",
      "Market breadth",
      "Risk meter",
      "Macro numbers (BLS / BEA / Treasury)",
      "Earnings calendar",
      "Desk wire",
      "Watchlist vs S&P 500",
    ]) {
      expect(screen.getByRole("heading", { name: heading })).toBeDefined();
    }
    expect(
      screen.getByText(
        "Not available — macro numbers from BLS, BEA and the Treasury could not be loaded.",
      ),
    ).toBeDefined();
    expect(screen.queryByText(/FRED/)).toBeNull();
  });
});
