import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import type { Company } from "../../api/apiClient";
import { initI18n } from "@siftly/shared";
import { SearchScreen } from "./SearchScreen";

const i18n = initI18n();

const testCompany: Company = {
  company_id: "test-company-1",
  name: "TEST Company",
  sector: "TEST sector",
  market_code: "TEST",
  fiscal_year_end_month: 12,
  contract_version: "1.0.0",
};

const NOTICE_EN = "Part of the search could not be checked. Results may be incomplete.";
const NOTICE_UR = "تلاش کا کچھ حصہ جانچا نہیں جا سکا۔ نتائج نامکمل ہو سکتے ہیں۔";

function searchFor(query: string) {
  fireEvent.change(screen.getByLabelText("Company name or ticker"), {
    target: { value: query },
  });
  fireEvent.click(screen.getByRole("button", { name: "Search" }));
}

describe("SearchScreen", () => {
  afterEach(async () => {
    await i18n.changeLanguage("en");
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

  test("a degraded search shows the English notice above the results", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          companies: [testCompany],
          degraded: true,
          notice: NOTICE_EN,
          notice_ur: NOTICE_UR,
        }),
        { status: 200 },
      ),
    );
    render(<SearchScreen onSelect={() => undefined} />);
    searchFor("TEST");
    const notice = await screen.findByText(NOTICE_EN);
    // The RN test mock maps accessibilityLiveRegion to aria-live.
    expect(notice.getAttribute("aria-live")).toBe("polite");
    expect(screen.queryByText(NOTICE_UR)).toBeNull();
    expect(screen.getByText("TEST Company — TEST sector")).toBeDefined();
  });

  test("a degraded search shows the Urdu notice in Urdu", async () => {
    await i18n.changeLanguage("ur");
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          companies: [testCompany],
          degraded: true,
          notice: NOTICE_EN,
          notice_ur: NOTICE_UR,
        }),
        { status: 200 },
      ),
    );
    render(<SearchScreen onSelect={() => undefined} />);
    fireEvent.change(screen.getByLabelText("کمپنی کا نام یا ٹکر"), {
      target: { value: "TEST" },
    });
    fireEvent.click(screen.getByRole("button", { name: "تلاش کریں" }));
    expect(await screen.findByText(NOTICE_UR)).toBeDefined();
    expect(screen.queryByText(NOTICE_EN)).toBeNull();
  });

  test("the notice falls back to the other language when one is missing", async () => {
    await i18n.changeLanguage("ur");
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          companies: [testCompany],
          degraded: true,
          notice: NOTICE_EN,
          notice_ur: null,
        }),
        { status: 200 },
      ),
    );
    render(<SearchScreen onSelect={() => undefined} />);
    fireEvent.change(screen.getByLabelText("کمپنی کا نام یا ٹکر"), {
      target: { value: "TEST" },
    });
    fireEvent.click(screen.getByRole("button", { name: "تلاش کریں" }));
    expect(await screen.findByText(NOTICE_EN)).toBeDefined();
  });

  test("no notice renders when the search ran in full", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          companies: [testCompany],
          degraded: false,
          notice: null,
          notice_ur: null,
        }),
        { status: 200 },
      ),
    );
    render(<SearchScreen onSelect={() => undefined} />);
    searchFor("TEST");
    expect(await screen.findByText("TEST Company — TEST sector")).toBeDefined();
    expect(screen.queryByText(NOTICE_EN)).toBeNull();
    expect(screen.queryByText(NOTICE_UR)).toBeNull();
  });

  test("a degraded empty search shows the notice above the empty state", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({ companies: [], degraded: true, notice: NOTICE_EN, notice_ur: NOTICE_UR }),
        { status: 200 },
      ),
    );
    render(<SearchScreen onSelect={() => undefined} />);
    searchFor("ZZZZ");
    expect(await screen.findByText(NOTICE_EN)).toBeDefined();
    // QA-S3-06: degraded empty is not a true no-match.
    expect(screen.getByText(/does not mean the company does not exist/)).toBeDefined();
    expect(screen.queryByText('No companies found for "ZZZZ".')).toBeNull();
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
