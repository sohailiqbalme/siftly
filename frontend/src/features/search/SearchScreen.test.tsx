import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import type { Company } from "../../api/apiClient";
import "../../i18n";
import { SearchScreen } from "./SearchScreen";

const testCompany: Company = {
  company_id: "test-company-1",
  name: "TEST Company",
  sector: "TEST sector",
  market_code: "TEST",
  fiscal_year_end_month: 12,
  contract_version: "1.0.0",
};

function searchFor(query: string) {
  fireEvent.change(screen.getByLabelText("Company name or ticker"), {
    target: { value: query },
  });
  fireEvent.click(screen.getByRole("button", { name: "Search" }));
}

describe("SearchScreen", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  test("shows results and opens the selected company", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(
        new Response(JSON.stringify({ companies: [testCompany] }), { status: 200 }),
      );
    const onSelect = vi.fn();
    render(<SearchScreen onSelect={onSelect} />);
    searchFor("TEST");
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "/api/v1/acquisition/companies/search?q=TEST",
        expect.any(Object),
      );
    });
    expect(await screen.findByText("TEST Company — TEST sector (TEST)")).toBeDefined();
    // The result count is announced, and the results heading takes focus.
    expect(screen.getByText("Found 1 company.")).toBeDefined();
    expect(document.activeElement).toBe(screen.getByRole("heading", { name: "Results" }));
    fireEvent.click(screen.getByRole("button", { name: /Open analysis/ }));
    expect(onSelect).toHaveBeenCalledWith(testCompany);
  });

  test("shows an empty state when nothing matches", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ companies: [] }), { status: 200 }),
    );
    render(<SearchScreen onSelect={() => undefined} />);
    searchFor("ZZZZ");
    expect(await screen.findByText("No companies found.")).toBeDefined();
  });

  test("shows the API error message when search fails", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          error: "not_found",
          message: "No company matches.",
          message_ur: "کوئی کمپنی نہیں ملی۔",
          request_id: "req-1",
        }),
        { status: 404 },
      ),
    );
    render(<SearchScreen onSelect={() => undefined} />);
    searchFor("TEST");
    expect(await screen.findByRole("alert")).toBeDefined();
    expect(screen.getByText("No company matches.")).toBeDefined();
    expect(screen.getByText("Request ID: req-1")).toBeDefined();
  });
});
