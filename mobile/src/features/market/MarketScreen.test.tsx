import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { MarketScreen } from "./MarketScreen";
import { initI18n } from "@siftly/shared";

const i18n = initI18n();

/** Clearly synthetic macro fixture: never a real macro figure. */
const SYNTHETIC_MACRO = {
  indicators: [
    {
      id: "treasury_10y",
      source: "US Treasury",
      value: "4.321",
      unit: "percent",
      period: "2026-12-11",
      observed_on: "2026-12-11",
      retrieved_at: "2026-12-12T00:00:00Z",
      derived: false,
    },
  ],
  unavailable: [{ id: "real_gdp_growth", source: "BEA", reason_code: "not_configured" }],
  retrieved_at: "2026-12-12T00:00:00Z",
};

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: true, status: 200, json: async () => SYNTHETIC_MACRO })),
  );
});

afterEach(async () => {
  cleanup();
  await i18n.changeLanguage("en");
  vi.unstubAllGlobals();
});

describe("MarketScreen", () => {
  test("names the eight v6 sections and wires real macro numbers", async () => {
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
    // Macro actually loads on mobile: value, translated unit, dates,
    // translated reason code and attribution — never "could not be
    // loaded" for a section that does load.
    expect(await screen.findByText(/Treasury 10-year yield: 4\.32%/)).toBeDefined();
    expect(screen.queryByText(/4\.321/)).toBeNull();
    expect(screen.getByText(/Observed 11 Dec 2026 · Retrieved 12 Dec 2026/)).toBeDefined();
    expect(
      screen.getByText(
        "Real GDP growth (BEA): not available — the source key is not configured yet",
      ),
    ).toBeDefined();
    expect(screen.getByText(/do not endorse this product/)).toBeDefined();
    expect(screen.queryByText(/could not be loaded/)).toBeNull();
    expect(screen.queryByText(/FRED/)).toBeNull();
  });

  test("AUD-013 provider states show specific EN then UR labels, never unknown", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        ok: true,
        status: 200,
        json: async () => ({
          indicators: [],
          unavailable: [
            { id: "real_gdp_growth", source: "BEA", reason_code: "authentication_failed" },
            { id: "pce_yoy", source: "BEA", reason_code: "quota_exhausted" },
            { id: "core_pce_yoy", source: "BEA", reason_code: "rate_limited" },
          ],
          retrieved_at: "2026-12-12T00:00:00Z",
        }),
      })),
    );
    const first = render(<MarketScreen />);
    expect(await screen.findByText(/the source did not accept our access key/)).toBeDefined();
    expect(screen.getByText(/daily limit for our requests is used up/)).toBeDefined();
    expect(screen.getByText(/asked us to slow down/)).toBeDefined();
    expect(screen.queryByText(/could not be loaded from its source/)).toBeNull();
    first.unmount();
    await i18n.changeLanguage("ur");
    render(<MarketScreen />);
    expect(await screen.findByText(/ماخذ نے ہماری رسائی کلید قبول نہیں کی/)).toBeDefined();
    expect(screen.getByText(/روزانہ حد پوری ہو گئی ہے/)).toBeDefined();
    expect(screen.getByText(/رفتار کم کرنے کو کہا ہے/)).toBeDefined();
    expect(screen.queryByText(/access key|daily limit|slow down/)).toBeNull();
  });

  test("a macro failure shows the error with Retry, other sections intact", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        ok: false,
        status: 500,
        json: async () => ({ error: "server_error", message: "Synthetic macro failure." }),
      })),
    );
    render(<MarketScreen />);
    expect(await screen.findByText("Synthetic macro failure.")).toBeDefined();
    expect(screen.getByRole("button", { name: "Retry" })).toBeDefined();
    expect(screen.getByRole("heading", { name: "Index cards" })).toBeDefined();
  });
});
