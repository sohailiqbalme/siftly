import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { act } from "react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { SearchScreen } from "./SearchScreen";

const i18n = initI18n();

// Fixtures live only in this file. The tickers, names and ids are
// obviously synthetic and carry no real figures (figureLine is null).
const ZZAA = {
  company_id: "c-zzaa",
  name: "Zeta Alpha",
  sector: "Technology",
  market_code: "US",
  fiscal_year_end_month: 12,
  external_ids: { ticker: "ZZAA", sec_cik: "0000000001" },
  contract_version: "1.0.0",
};

const ZZAB = {
  company_id: "c-zzab",
  name: "Zeta Beta",
  sector: "Technology",
  market_code: "US",
  fiscal_year_end_month: 12,
  external_ids: { ticker: "ZZAB", sec_cik: "0000000002" },
  contract_version: "1.0.0",
};

const ZZEN = {
  company_id: "c-zzen",
  name: "Zeta Energy",
  sector: "Energy",
  market_code: "US",
  fiscal_year_end_month: 12,
  external_ids: { ticker: "ZZEN", sec_cik: "0000000003" },
  contract_version: "1.0.0",
};

// ZZAA and ZZEN already hold a built report; ZZAB does not.
const VERIFIED_IDS = new Set(["c-zzaa", "c-zzen"]);

type RouteHandler = (url: string, init: RequestInit | undefined) => unknown;

function mockFetch(handler: RouteHandler) {
  return vi.fn(async (url: string, init?: RequestInit) => {
    const body = handler(url, init);
    if (body instanceof Error) throw body;
    if (body !== null && typeof body === "object" && "json" in body) return body;
    return {
      ok: true,
      status: 200,
      json: async () => body,
    };
  });
}

const NOTICE_EN = "Part of the search could not be checked. Results may be incomplete.";
const NOTICE_UR = "تلاش کا کچھ حصہ جانچا نہیں جا سکا۔ نتائج نامکمل ہو سکتے ہیں۔";

function routeFetch(options?: {
  failFirstSearch?: boolean;
  failCandidates?: boolean;
  degradedNotice?: { notice: string | null; notice_ur: string | null };
}) {
  let searchCalls = 0;
  return mockFetch((url) => {
    if (url.includes("/acquisition/companies/candidates")) {
      if (options?.failCandidates) {
        return {
          ok: false,
          status: 500,
          json: async () => ({
            error: "server_error",
            message: "Candidates failed.",
            request_id: "req-cand",
          }),
        };
      }
      return {
        prototype_test_set: [],
        sectors: { Technology: ["ZZAA", "ZZAB"], Energy: ["ZZEN"] },
      };
    }
    if (url.includes("/acquisition/companies/search")) {
      searchCalls += 1;
      if (options?.failFirstSearch && searchCalls === 1) {
        return {
          ok: false,
          status: 500,
          json: async () => ({
            error: "server_error",
            message: "Something went wrong.",
            request_id: "req-500",
          }),
        };
      }
      const q = new URL(url, "http://localhost").searchParams.get("q") ?? "";
      const companies =
        q === "zz"
          ? [ZZAA, ZZAB]
          : q === "zeta"
            ? [ZZAA, ZZAB, ZZEN]
            : q === "ZZAA"
              ? [ZZAA]
              : q === "ZZAB"
                ? [ZZAB]
                : q === "ZZEN"
                  ? [ZZEN]
                  : [];
      return options?.degradedNotice
        ? { companies, degraded: true, ...options.degradedNotice }
        : { companies };
    }
    if (url.includes("/evidence/companies/")) {
      const companyId = url.split("/evidence/companies/")[1];
      if (VERIFIED_IDS.has(companyId)) {
        return { report_id: "r-test", company_id: companyId };
      }
      return {
        ok: false,
        status: 404,
        json: async () => ({ code: "not_found", message: "No report.", request_id: "req-404" }),
      };
    }
    return {};
  });
}

function typeQuery(value: string) {
  fireEvent.change(screen.getByLabelText("Company name or ticker"), {
    target: { value },
  });
}

describe("SearchScreen", () => {
  afterEach(async () => {
    await i18n.changeLanguage("en");
    cleanup();
    vi.unstubAllGlobals();
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  test("waits 300ms after typing before searching", async () => {
    vi.useFakeTimers();
    const fetchMock = routeFetch();
    vi.stubGlobal("fetch", fetchMock);
    render(<SearchScreen onSelectCompany={() => undefined} />);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });

    typeQuery("zz");
    const searchCalls = () =>
      fetchMock.mock.calls.filter(([url]) => String(url).includes("/acquisition/companies/search"));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(299);
    });
    expect(searchCalls()).toHaveLength(0);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(1);
    });
    expect(searchCalls()).toHaveLength(1);
    expect(searchCalls()[0][0]).toBe("/api/v1/acquisition/companies/search?q=zz");
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(screen.getByRole("button", { name: /ZZAA/ })).toBeDefined();
    expect(screen.getByRole("button", { name: /ZZAB/ })).toBeDefined();
  });

  test("sector pills filter the results", async () => {
    vi.stubGlobal("fetch", routeFetch());
    render(<SearchScreen onSelectCompany={() => undefined} />);
    fireEvent.click(await screen.findByRole("button", { name: "Technology" }));
    typeQuery("zeta");
    expect(await screen.findByRole("button", { name: /ZZAA/ })).toBeDefined();
    expect(screen.getByRole("button", { name: /ZZAB/ })).toBeDefined();
    expect(screen.queryByRole("button", { name: /ZZEN/ })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "All sectors" }));
    expect(await screen.findByRole("button", { name: /ZZEN/ })).toBeDefined();
  });

  test("verified-only keeps only companies with a built report", async () => {
    vi.stubGlobal("fetch", routeFetch());
    render(<SearchScreen onSelectCompany={() => undefined} />);
    typeQuery("zeta");
    expect(await screen.findByRole("button", { name: /ZZAB/ })).toBeDefined();
    fireEvent.click(screen.getByLabelText("Verified figures only"));
    await waitFor(() => {
      expect(screen.queryByRole("button", { name: /ZZAB/ })).toBeNull();
    });
    expect(screen.getByRole("button", { name: /ZZAA/ })).toBeDefined();
    expect(screen.getByRole("button", { name: /ZZEN/ })).toBeDefined();
  });

  test("empty results show the empty state and Clear resets the search", async () => {
    vi.stubGlobal("fetch", routeFetch());
    render(<SearchScreen onSelectCompany={() => undefined} />);
    fireEvent.click(await screen.findByRole("button", { name: "Technology" }));
    fireEvent.click(screen.getByLabelText("Verified figures only"));
    typeQuery("nomatch");
    expect(await screen.findByText("No company matches that search.")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Clear search" }));
    expect((screen.getByLabelText("Company name or ticker") as HTMLInputElement).value).toBe("");
    expect((screen.getByLabelText("Verified figures only") as HTMLInputElement).checked).toBe(
      false,
    );
    expect(
      (screen.getByRole("button", { name: "All sectors" }) as HTMLButtonElement).getAttribute(
        "aria-pressed",
      ),
    ).toBe("true");
    expect(screen.queryByText("No company matches that search.")).toBeNull();
  });

  test("clicking a result selects its ticker", async () => {
    vi.stubGlobal("fetch", routeFetch());
    const onSelectCompany = vi.fn();
    render(<SearchScreen onSelectCompany={onSelectCompany} />);
    typeQuery("zz");
    fireEvent.click(await screen.findByRole("button", { name: /ZZAA/ }));
    expect(onSelectCompany).toHaveBeenCalledWith("ZZAA");
  });

  test("overlapping searches show only the latest results", async () => {
    // The first search stays in flight while the second resolves; the
    // stale-response guard must drop it when it finally lands.
    let resolveFirst: (value: unknown) => void = () => undefined;
    let firstSearchStarted = false;
    const fetchMock = vi.fn(async (url: string) => {
      if (String(url).includes("/acquisition/companies/candidates")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            prototype_test_set: [],
            sectors: { Technology: ["ZZAA", "ZZAB"], Energy: ["ZZEN"] },
          }),
        };
      }
      if (String(url).includes("/acquisition/companies/search")) {
        const q = new URL(String(url), "http://localhost").searchParams.get("q") ?? "";
        if (q === "zz") {
          firstSearchStarted = true;
          return new Promise((resolve) => {
            resolveFirst = () =>
              resolve({
                ok: true,
                status: 200,
                json: async () => ({ companies: [ZZAA, ZZAB] }),
              });
          });
        }
        return {
          ok: true,
          status: 200,
          json: async () => ({ companies: [ZZAA, ZZAB, ZZEN] }),
        };
      }
      return { ok: true, status: 200, json: async () => ({}) };
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<SearchScreen onSelectCompany={() => undefined} />);
    typeQuery("zz");
    await new Promise((resolve) => setTimeout(resolve, 350));
    typeQuery("zeta");
    expect(await screen.findByRole("button", { name: /ZZEN/ })).toBeDefined();
    expect(firstSearchStarted).toBe(true);
    resolveFirst(undefined);
    await new Promise((resolve) => setTimeout(resolve, 50));
    // The stale first search must not have removed the latest results.
    expect(screen.getByRole("button", { name: /ZZEN/ })).toBeDefined();
    expect(screen.getByRole("button", { name: /ZZAA/ })).toBeDefined();
  });

  test("clearing the query clears the results", async () => {
    vi.stubGlobal("fetch", routeFetch());
    render(<SearchScreen onSelectCompany={() => undefined} />);
    typeQuery("zz");
    expect(await screen.findByRole("button", { name: /ZZAA/ })).toBeDefined();
    typeQuery("");
    await waitFor(() => {
      expect(screen.queryByRole("button", { name: /ZZAA/ })).toBeNull();
    });
  });

  test("candidates failing still allows search, with a note and no pills", async () => {
    vi.stubGlobal("fetch", routeFetch({ failCandidates: true }));
    render(<SearchScreen onSelectCompany={() => undefined} />);
    expect(
      await screen.findByText("Sector filters could not be loaded. Search still works."),
    ).toBeDefined();
    expect(screen.queryByRole("button", { name: "All sectors" })).toBeNull();
    typeQuery("zz");
    expect(await screen.findByRole("button", { name: /ZZAA/ })).toBeDefined();
  });

  test("submitting an empty query explains what to type instead of a dead button", async () => {
    vi.stubGlobal("fetch", routeFetch());
    render(<SearchScreen onSelectCompany={() => undefined} />);
    const button = screen.getByRole("button", { name: "Search" }) as HTMLButtonElement;
    expect(button.disabled).toBe(false);
    fireEvent.click(button);
    const hint = await screen.findByText("Type a company name or ticker first, then press Search.");
    expect(hint.id).toBe("search-empty-hint");
    expect(screen.getByLabelText("Company name or ticker").getAttribute("aria-describedby")).toBe(
      "search-empty-hint",
    );
    typeQuery("zz");
    expect(
      screen.queryByText("Type a company name or ticker first, then press Search."),
    ).toBeNull();
  });

  test("a 429 shows the rate-limited state with the backend message", async () => {
    const fetchMock = mockFetch((url) => {
      if (url.includes("/acquisition/companies/search")) {
        return {
          ok: false,
          status: 429,
          headers: { get: (name: string) => (name === "Retry-After" ? "30" : null) },
          json: async () => ({
            error: "rate_limited",
            message: "Too many tries. Wait a minute and try again.",
            message_ur: "",
            request_id: "req-429",
          }),
        };
      }
      if (url.includes("/acquisition/companies/candidates")) {
        return {
          prototype_test_set: [],
          sectors: { Technology: ["ZZAA", "ZZAB"], Energy: ["ZZEN"] },
        };
      }
      return {};
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<SearchScreen onSelectCompany={() => undefined} />);
    typeQuery("zeta");
    expect(await screen.findByText("Too many tries. Wait a minute and try again.")).toBeDefined();
    expect(
      screen.getByText("Too many tries. Please wait 30 seconds, then try again."),
    ).toBeDefined();
    const retry = screen.getByRole("button", { name: "Retry in 30 seconds" }) as HTMLButtonElement;
    expect(retry.disabled).toBe(true);
  });

  test("result rows say figures are not available for the result", async () => {
    vi.stubGlobal("fetch", routeFetch());
    render(<SearchScreen onSelectCompany={() => undefined} />);
    typeQuery("zz");
    expect(await screen.findByRole("button", { name: /ZZAA/ })).toBeDefined();
    expect(screen.getAllByText("Figures not available for this result.")).toHaveLength(2);
  });

  test("an API error shows Retry and retrying loads the results", async () => {
    const fetchMock = routeFetch({ failFirstSearch: true });
    vi.stubGlobal("fetch", fetchMock);
    render(<SearchScreen onSelectCompany={() => undefined} />);
    typeQuery("zeta");
    expect(await screen.findByRole("alert")).toBeDefined();
    expect(screen.getByText("Something went wrong.")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByRole("button", { name: /ZZAA/ })).toBeDefined();
    expect(
      fetchMock.mock.calls.filter(([url]) => String(url).includes("/acquisition/companies/search")),
    ).toHaveLength(2);
  });
  test("a degraded search shows the English notice as a live status", async () => {
    vi.stubGlobal(
      "fetch",
      routeFetch({ degradedNotice: { notice: NOTICE_EN, notice_ur: NOTICE_UR } }),
    );
    render(<SearchScreen onSelectCompany={() => undefined} />);
    typeQuery("zz");
    const notice = await screen.findByText(NOTICE_EN);
    expect(notice.getAttribute("role")).toBe("status");
    expect(notice.getAttribute("aria-live")).toBe("polite");
    expect(screen.queryByText(NOTICE_UR)).toBeNull();
    expect(screen.getByRole("button", { name: /ZZAA/ })).toBeDefined();
  });

  test("a degraded search shows the Urdu notice in Urdu", async () => {
    await i18n.changeLanguage("ur");
    vi.stubGlobal(
      "fetch",
      routeFetch({ degradedNotice: { notice: NOTICE_EN, notice_ur: NOTICE_UR } }),
    );
    render(<SearchScreen onSelectCompany={() => undefined} />);
    fireEvent.change(screen.getByLabelText("کمپنی کا نام یا ٹکر"), {
      target: { value: "zz" },
    });
    const notice = await screen.findByText(NOTICE_UR);
    expect(notice.getAttribute("role")).toBe("status");
    expect(screen.queryByText(NOTICE_EN)).toBeNull();
  });

  test("the notice falls back to the other language when one is missing", async () => {
    await i18n.changeLanguage("ur");
    vi.stubGlobal("fetch", routeFetch({ degradedNotice: { notice: NOTICE_EN, notice_ur: null } }));
    render(<SearchScreen onSelectCompany={() => undefined} />);
    fireEvent.change(screen.getByLabelText("کمپنی کا نام یا ٹکر"), {
      target: { value: "zz" },
    });
    expect(await screen.findByText(NOTICE_EN)).toBeDefined();
  });

  test("no notice renders when the search ran in full", async () => {
    vi.stubGlobal("fetch", routeFetch());
    render(<SearchScreen onSelectCompany={() => undefined} />);
    typeQuery("zz");
    expect(await screen.findByRole("button", { name: /ZZAA/ })).toBeDefined();
    expect(screen.queryByText(NOTICE_EN)).toBeNull();
    expect(screen.queryByText(NOTICE_UR)).toBeNull();
  });

  test("a degraded empty search shows the notice above the empty state", async () => {
    vi.stubGlobal(
      "fetch",
      routeFetch({ degradedNotice: { notice: NOTICE_EN, notice_ur: NOTICE_UR } }),
    );
    render(<SearchScreen onSelectCompany={() => undefined} />);
    typeQuery("nomatch");
    expect(await screen.findByText(NOTICE_EN)).toBeDefined();
    // QA-S3-06: degraded empty is not a true no-match.
    expect(screen.getByText(/does not mean the company does not exist/)).toBeDefined();
    expect(screen.queryByText("No company matches that search.")).toBeNull();
  });

  test("grouped results: formulas from the catalogue, lessons and filings not available", async () => {
    vi.stubGlobal("fetch", routeFetch());
    render(<SearchScreen onSelectCompany={() => undefined} />);
    typeQuery("revenue growth");
    expect(await screen.findByRole("heading", { name: "Formulas" })).toBeDefined();
    expect(screen.getByText("Revenue growth")).toBeDefined();
    expect(screen.getByRole("heading", { name: "Companies" })).toBeDefined();
    expect(screen.getByText(/lesson content is being built/)).toBeDefined();
    expect(screen.getByText(/filings search is unavailable/)).toBeDefined();
  });
});
