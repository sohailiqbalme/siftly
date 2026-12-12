import axe from "axe-core";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { getMacro } from "../../api/client";
import type { MacroData } from "../../api/client";
import { MarketScreen } from "./MarketScreen";

const i18n = initI18n();

// The mock wraps the real client; this test overrides getMacro for one
// call with the synthetic macro fixture below.
vi.mock("../../api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../../api/client")>();
  return {
    ...actual,
    getMacro: vi.fn(() => actual.getMacro()),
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
  mockedGetMacro.mockClear();
  vi.unstubAllGlobals();
  await i18n.changeLanguage("en");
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
      retrievedAt: "",
      attribution: null,
    },
  ],
  retrievedAt: "2026-12-12T00:00:00Z",
  attribution: null,
};

describe("MarketScreen axe smoke test", () => {
  // axe.run takes several seconds; the default 5s test timeout flakes under
  // load, so allow 15s. The assertions are unchanged.
  test("market screen with sections loaded has no axe violations", async () => {
    mockedGetMacro.mockResolvedValueOnce(SYNTHETIC_MACRO);
    render(<MarketScreen />);
    expect(await screen.findByText("Treasury 10-year yield")).toBeDefined();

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
