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
    // A fresh Response per call: the screen also fetches the candidate
    // list on mount, and a Response body can only be read once.
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockImplementation(() =>
        Promise.resolve(
          new Response(JSON.stringify({ companies: [testCompany] }), { status: 200 }),
        ),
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
    vi.spyOn(globalThis, "fetch").mockImplementation(() =>
      Promise.resolve(new Response(JSON.stringify({ companies: [] }), { status: 200 })),
    );
    render(<SearchScreen onSelect={() => undefined} />);
    searchFor("ZZZZ");
    expect(await screen.findByText("No companies found.")).toBeDefined();
  });

  test("shows the API error message when search fails", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(() =>
      Promise.resolve(
        new Response(
          JSON.stringify({
            error: "not_found",
            message: "No company matches.",
            message_ur: "کوئی کمپنی نہیں ملی۔",
            request_id: "req-1",
          }),
          { status: 404 },
        ),
      ),
    );
    render(<SearchScreen onSelect={() => undefined} />);
    searchFor("TEST");
    expect(await screen.findByRole("alert")).toBeDefined();
    expect(screen.getByText("No company matches.")).toBeDefined();
    expect(screen.getByText("Request ID: req-1")).toBeDefined();
  });

  function mockAcquisition(handler: (url: string, init?: RequestInit) => Response) {
    return vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = String(input);
      if (url === "/api/v1/acquisition/companies/candidates") {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              status: "proposed",
              prototype_test_set: ["AAPL", "MSFT"],
              sectors: { Technology: ["NVDA"] },
            }),
            { status: 200 },
          ),
        );
      }
      return Promise.resolve(handler(url, init));
    });
  }

  const ingestionBody = {
    company: testCompany,
    instrument: {
      instrument_id: "i-1",
      company_id: "test-company-1",
      ticker: "AAPL",
      exchange_mic: "XNAS",
      currency: "USD",
      contract_version: "1.0.0",
    },
    statements_ingested: 3,
    statements_skipped_duplicate: 0,
    price_bars_ingested: 10,
    price_bars_skipped_duplicate: 0,
    data_quality: {
      company_id: "test-company-1",
      status: "complete",
      reason: "",
      version: "1.0.0",
      contract_version: "1.0.0",
    },
  };

  test("loads the candidate list and fills the ticker from a candidate", async () => {
    mockAcquisition(() => new Response(JSON.stringify({ companies: [] }), { status: 200 }));
    render(<SearchScreen onSelect={() => undefined} />);
    expect(await screen.findByRole("heading", { name: "Candidate companies" })).toBeDefined();
    expect(screen.getByRole("heading", { name: "Prototype test set" })).toBeDefined();
    expect(screen.getByRole("heading", { name: "Technology" })).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "AAPL" }));
    expect((screen.getByLabelText("Company ticker") as HTMLInputElement).value).toBe("AAPL");
    expect(document.activeElement).toBe(screen.getByLabelText("Company ticker"));
  });

  test("ingests a company by ticker and opens it for analysis", async () => {
    const fetchMock = mockAcquisition((url) => {
      if (url === "/api/v1/acquisition/ingest") {
        return new Response(JSON.stringify(ingestionBody), { status: 200 });
      }
      return new Response(JSON.stringify({ companies: [] }), { status: 200 });
    });
    const onSelect = vi.fn();
    render(<SearchScreen onSelect={onSelect} />);
    fireEvent.change(screen.getByLabelText("Company ticker"), {
      target: { value: "aapl" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ingest" }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "/api/v1/acquisition/ingest",
        expect.objectContaining({ method: "POST" }),
      );
    });
    expect(
      await screen.findByText("Ingested TEST Company: 3 statements, 10 price bars."),
    ).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Open analysis" }));
    expect(onSelect).toHaveBeenCalledWith(testCompany);
  });

  test("shows the API error message when ingest fails", async () => {
    mockAcquisition((url) => {
      if (url === "/api/v1/acquisition/ingest") {
        return new Response(
          JSON.stringify({
            error: "invalid_ticker",
            message: "Ticker not found.",
            message_ur: "ٹکر نہیں ملا۔",
            request_id: "req-ingest-1",
          }),
          { status: 422 },
        );
      }
      return new Response(JSON.stringify({ companies: [] }), { status: 200 });
    });
    render(<SearchScreen onSelect={() => undefined} />);
    fireEvent.change(screen.getByLabelText("Company ticker"), {
      target: { value: "NOPE" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ingest" }));
    expect(await screen.findByRole("alert")).toBeDefined();
    expect(screen.getByText("Ticker not found.")).toBeDefined();
    expect(screen.getByText("Request ID: req-ingest-1")).toBeDefined();
  });
});
