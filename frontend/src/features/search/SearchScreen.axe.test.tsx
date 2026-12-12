import axe from "axe-core";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { SearchScreen } from "./SearchScreen";

const i18n = initI18n();

const testCompany = {
  company_id: "test-company-1",
  name: "TEST Company",
  sector: "TEST sector",
  market_code: "TEST",
  fiscal_year_end_month: 12,
  external_ids: { ticker: "TEST", sec_cik: "0000000001" },
  contract_version: "1.0.0",
};

describe("SearchScreen axe smoke test", () => {
  afterEach(async () => {
    cleanup();
    vi.restoreAllMocks();
    await i18n.changeLanguage("en");
  });

  // axe.run takes several seconds; the default 5s test timeout flakes under
  // load, so allow 15s. The assertions are unchanged.
  test("search screen with results has no axe violations", async () => {
    // A fresh Response per call: the screen also fetches the candidate
    // list on mount, and a Response body can only be read once.
    vi.spyOn(globalThis, "fetch").mockImplementation((input: unknown) => {
      const url = String(input);
      if (url === "/api/v1/acquisition/companies/candidates") {
        return Promise.resolve(
          new Response(
            JSON.stringify({ prototype_test_set: ["TEST"], sectors: { "TEST sector": ["TEST"] } }),
            { status: 200 },
          ),
        );
      }
      return Promise.resolve(
        new Response(JSON.stringify({ companies: [testCompany] }), { status: 200 }),
      );
    });
    render(<SearchScreen onSelectCompany={() => undefined} />);
    fireEvent.change(screen.getByLabelText("Company name or ticker"), {
      target: { value: "TEST" },
    });
    expect(await screen.findByText("TEST Company")).toBeDefined();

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
