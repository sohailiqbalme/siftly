import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { ApiError, getMacro } from "../../api/client";
import type { MacroData } from "../../api/client";
import { MarketScreen } from "./MarketScreen";

const i18n = initI18n();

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

afterEach(async () => {
  cleanup();
  await i18n.changeLanguage("en");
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
      unit: "percent",
      period: "2026-12-11",
      observedOn: "2026-12-11",
      retrievedAt: "2026-12-12T00:00:00Z",
      derived: false,
      attribution: null,
    },
    {
      id: "treasury_10y_2y_spread",
      source: "US Treasury",
      value: "-0.123",
      unit: "percentage_points",
      period: "2026-12-11",
      observedOn: "2026-12-11",
      retrievedAt: "2026-12-12T00:00:00Z",
      derived: true,
      attribution: null,
    },
    {
      id: "cpi_yoy",
      source: "BLS",
      value: "2.345",
      unit: "percent",
      period: "2026-11",
      observedOn: "2026-11-30",
      retrievedAt: "2026-12-12T00:00:00Z",
      derived: true,
      attribution: null,
    },
  ],
  unavailable: [
    {
      id: "real_gdp_growth",
      source: "BEA",
      reasonCode: "not_configured",
      retrievedAt: "2026-12-12T00:00:00Z",
      attribution: null,
    },
    {
      id: "pce_yoy",
      source: "BEA",
      reasonCode: "some_unrecognised_code",
      retrievedAt: "",
      attribution: null,
    },
  ],
  retrievedAt: "2026-12-12T00:00:00Z",
  attribution: null,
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
    // Values with translated units; source, period, observed and
    // retrieved dates formatted for the locale, never raw ISO runs.
    expect(screen.getByText("4.32")).toBeDefined();
    expect(screen.getAllByText("%")).toHaveLength(2);
    expect(
      screen.getAllByText(
        (_content, element) =>
          element?.tagName === "TD" &&
          (element.textContent ?? "").includes(
            "US Treasury · 11 Dec 2026 · Observed 11 Dec 2026 · Retrieved 12 Dec 2026",
          ),
      ),
    ).toHaveLength(2);
    expect(screen.getByText("Treasury 10-year minus 2-year spread")).toBeDefined();
    expect(screen.getByText("-0.12")).toBeDefined();
    expect(screen.getByText("percentage points")).toBeDefined();
    expect(screen.getByText("CPI inflation, year on year")).toBeDefined();
    expect(screen.getByText("2.35")).toBeDefined();
    expect(
      screen.getByText(
        (_content, element) =>
          element?.tagName === "TD" &&
          (element.textContent ?? "").includes(
            "BLS · Nov 2026 · Observed 30 Nov 2026 · Retrieved 12 Dec 2026",
          ),
      ),
    ).toBeDefined();
    // Both calculated values are labelled, with the plain explanation,
    // and BLS/BEA/Treasury attribution is always shown.
    expect(screen.getAllByText("Calculated")).toHaveLength(2);
    expect(screen.getByText(/Calculated means worked out from the source series/)).toBeDefined();
    expect(screen.getByText(/do not endorse this product/)).toBeDefined();
    // The table scroll region is keyboard-focusable.
    expect(screen.getByRole("region", { name: /Macro indicators with value/ }).tabIndex).toBe(0);
    expect(mockedGetMacro).toHaveBeenCalledTimes(1);
  });

  test("lists unavailable indicators with translated reason codes, unknown code generic", async () => {
    render(<MarketScreen />);
    expect(await screen.findByText("Not available from their source right now")).toBeDefined();
    expect(
      screen.getByText(
        /Real GDP growth \(BEA\): not available — the source key is not configured yet · Retrieved 12 Dec 2026/,
      ),
    ).toBeDefined();
    // An unrecognised code never renders as raw snake_case or English
    // backend prose: the generic translated message stands.
    expect(
      screen.getByText(
        "PCE inflation, year on year (BEA): not available — it could not be loaded from its source",
      ),
    ).toBeDefined();
    expect(screen.queryByText(/some_unrecognised_code/)).toBeNull();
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
      "Not available yet — no index and sector price feed is connected; the free end-of-day price providers do not supply one.",
      "Not available yet — the sector heatmap needs an index and sector price feed, which the free end-of-day price providers do not supply.",
      "Not available yet — advancer and decliner counts need an index and sector price feed, which the free end-of-day price providers do not supply.",
      "Not available yet — the risk dials need an index and sector price feed, which the free end-of-day price providers do not supply.",
      "Not available yet — no earnings-calendar source is connected.",
      "Not available yet — no dated events feed is connected.",
      "Not available yet — index comparison needs an index and sector price feed, which the free end-of-day price providers do not supply.",
    ]) {
      expect(screen.getByText(note)).toBeDefined();
    }
    // No Retry on sections with no source: retrying could not change
    // them. The macro section loaded, so it carries none either.
    expect(screen.queryAllByRole("button", { name: /Retry/ })).toHaveLength(0);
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

  test("Urdu UI: translated units/reasons/attribution, no English backend prose", async () => {
    await i18n.changeLanguage("ur");
    render(<MarketScreen />);
    expect(await screen.findByText("خزانے کے 10 سالہ بانڈ کی شرح")).toBeDefined();
    expect(screen.getByText("فیصد پوائنٹ")).toBeDefined();
    expect(screen.getByText(/ذریعے کی کلید ابھی ترتیب نہیں ہے/)).toBeDefined();
    expect(screen.getByText(/یہ ادارے اس مصنوع کی تائید نہیں کرتے/)).toBeDefined();
    expect(screen.queryByText(/not configured|percentage points|some_unrecognised/)).toBeNull();
  });

  test("AUD-013 provider states show specific EN then UR labels, never unknown", async () => {
    mockedGetMacro.mockResolvedValue({
      indicators: [],
      unavailable: [
        {
          id: "real_gdp_growth",
          source: "BEA",
          reasonCode: "authentication_failed",
          retrievedAt: "",
          attribution: null,
        },
        {
          id: "pce_yoy",
          source: "BEA",
          reasonCode: "quota_exhausted",
          retrievedAt: "",
          attribution: null,
        },
        {
          id: "core_pce_yoy",
          source: "BEA",
          reasonCode: "rate_limited",
          retrievedAt: "",
          attribution: null,
        },
      ],
      retrievedAt: "",
      attribution: null,
    });
    const { unmount } = render(<MarketScreen />);
    expect(await screen.findByText(/the source did not accept our access key/)).toBeDefined();
    expect(screen.getByText(/daily limit for our requests is used up/)).toBeDefined();
    expect(screen.getByText(/asked us to slow down/)).toBeDefined();
    expect(screen.queryByText(/could not be loaded from its source/)).toBeNull();
    unmount();
    await i18n.changeLanguage("ur");
    render(<MarketScreen />);
    expect(await screen.findByText(/ماخذ نے ہماری رسائی کلید قبول نہیں کی/)).toBeDefined();
    expect(screen.getByText(/روزانہ حد پوری ہو گئی ہے/)).toBeDefined();
    expect(screen.getByText(/رفتار کم کرنے کو کہا ہے/)).toBeDefined();
    expect(screen.queryByText(/access key|daily limit|slow down/)).toBeNull();
  });

  test("an empty macro response says so plainly, with no invented figure", async () => {
    mockedGetMacro.mockResolvedValueOnce({
      indicators: [],
      unavailable: [],
      retrievedAt: "",
      attribution: null,
    });
    render(<MarketScreen />);
    expect(
      await screen.findByText(
        "Not available — no macro numbers were returned by BLS, BEA or the Treasury.",
      ),
    ).toBeDefined();
    expect(screen.queryByRole("table")).toBeNull();
  });
});
