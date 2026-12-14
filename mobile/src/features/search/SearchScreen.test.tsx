import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import type { Company } from "../../api/apiClient";
import { initI18n } from "@siftly/shared";
import { SearchScreen } from "./SearchScreen";

initI18n();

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
        "http://127.0.0.1:8000/api/v1/acquisition/companies/search?q=TEST",
        expect.any(Object),
      );
    });
    expect(await screen.findByText("TEST Company — TEST sector")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Open analysis TEST Company" }));
    expect(onSelect).toHaveBeenCalledWith(testCompany);
  });

  test("shows an empty state when nothing matches", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ companies: [] }), { status: 200 }),
    );
    render(<SearchScreen onSelect={() => undefined} />);
    searchFor("ZZZZ");
    expect(await screen.findByText('No companies found for "ZZZZ".')).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Clear search" }));
    expect((screen.getByLabelText("Company name or ticker") as HTMLInputElement).value).toBe("");
    expect(screen.queryByText('No companies found for "ZZZZ".')).toBeNull();
  });

  test("shows the API error message and the request ID when search fails", async () => {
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
    expect(await screen.findByText("No company matches.")).toBeDefined();
    expect(screen.getByText("Request ID: req-1")).toBeDefined();
  });

  test("search is disabled while the query is empty", () => {
    const fetchMock = vi.spyOn(globalThis, "fetch");
    render(<SearchScreen onSelect={() => undefined} />);
    expect((screen.getByRole("button", { name: "Search" }) as HTMLButtonElement).disabled).toBe(
      true,
    );
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
