import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { en, ur } from "@siftly/i18n";
import type { paths } from "@siftly/api-types";
import App from "./App";
import { initI18n } from "@siftly/shared";

const i18n = initI18n();

const sampleUser = {
  id: "u-1",
  name: "Sohail Iqbal",
  email: "sohail@example.com",
  role: "User",
  bio: "",
  language_preference: "en",
  email_verified: false,
  is_active: true,
  created_at: "2026-12-06T00:00:00Z",
};

const TEST_COMPANY = {
  company_id: "test-company-1",
  name: "TEST Company",
  sector: "TEST sector",
  market_code: "TEST",
  fiscal_year_end_month: 12,
  external_ids: { ticker: "TEST", sec_cik: "0000000001" },
  contract_version: "1.0.0",
};

const EMPTY_REPORT = {
  report_id: "r-test",
  company_id: "test-company-1",
  created_at: "2026-12-10T00:00:00Z",
  metrics: { status: "available", reason: "", results: [], chart_series: [] },
  findings: { status: "available", reason: "", results: [] },
  peers: { status: "available", reason: "", comparison: null },
  data_quality: { status: "available", reason: "", provenance_complete: true },
  contract_version: "1.0.0",
};

function flattenKeys(obj: Record<string, unknown>, prefix = ""): string[] {
  return Object.entries(obj)
    .flatMap(([key, value]) => {
      const fullKey = prefix ? `${prefix}.${key}` : key;
      if (value && typeof value === "object" && !Array.isArray(value)) {
        return flattenKeys(value as Record<string, unknown>, fullKey);
      }
      return [fullKey];
    })
    .sort();
}

/** Signed-in fetch: session resolves, candidates/search/report/peers
 * answer from the synthetic fixtures above. */
function signedInFetch(input: unknown) {
  const url = String(input);
  if (url === "/api/v1/auth/me") {
    return Promise.resolve(new Response(JSON.stringify({ user: sampleUser }), { status: 200 }));
  }
  if (url === "/api/v1/auth/logout") {
    return Promise.resolve(
      new Response(JSON.stringify({ message: "Signed out." }), { status: 200 }),
    );
  }
  if (url === "/api/v1/assistant/history") {
    return Promise.resolve(new Response(JSON.stringify([]), { status: 200 }));
  }
  if (url.includes("/api/v1/assistant/companies/") && url.endsWith("/ask")) {
    return Promise.resolve(
      new Response(
        JSON.stringify({
          answer: {
            answer_text: "Synthetic test answer.",
            mode: "deterministic_fallback",
            claims: [{ claim_text: "synthetic", supported: true, reason: "" }],
            cited_evidence: [],
          },
          history_id: "h-test",
        }),
        { status: 200 },
      ),
    );
  }
  if (url === "/api/v1/acquisition/companies/candidates") {
    return Promise.resolve(
      new Response(
        JSON.stringify({ prototype_test_set: ["TEST"], sectors: { "TEST sector": ["TEST"] } }),
        { status: 200 },
      ),
    );
  }
  if (url.startsWith("/api/v1/acquisition/companies/search")) {
    return Promise.resolve(
      new Response(JSON.stringify({ companies: [TEST_COMPANY] }), { status: 200 }),
    );
  }
  if (url.startsWith("/api/v1/evidence/companies/")) {
    return Promise.resolve(new Response(JSON.stringify(EMPTY_REPORT), { status: 200 }));
  }
  if (url.startsWith("/api/v1/peers/companies/")) {
    return Promise.resolve(new Response(JSON.stringify({ comparisons: [] }), { status: 200 }));
  }
  return Promise.resolve(
    new Response(JSON.stringify({ error: "not_found", message: "Not found." }), {
      status: 404,
    }),
  );
}

describe("App", () => {
  let fetchMock: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ error: "unauthorized", message: "Login required" }), {
        status: 401,
      }),
    );
  });

  afterEach(async () => {
    cleanup();
    vi.restoreAllMocks();
    await i18n.changeLanguage("en");
    window.location.hash = "";
    window.localStorage.clear();
    Object.defineProperty(window.navigator, "onLine", { value: true, configurable: true });
  });

  test("shows the landing page by default with the tape, header, and marketing footer", async () => {
    const healthPath: keyof paths = "/health";
    expect(healthPath).toBe("/health");

    render(<App />);
    expect(
      await screen.findByRole(
        "heading",
        {
          level: 1,
          name: /Trace the\s+numbers\./,
        },
        { timeout: 5000 },
      ),
    ).toBeDefined();
    expect(screen.getByRole("region", { name: "Latest reported figures" })).toBeDefined();
    expect(screen.getByRole("button", { name: "Open search" })).toBeDefined();

    // Marketing footer carries FE-06 navigation links as anchors, plus the educational disclaimer.
    const footer = screen.getByRole("contentinfo");
    for (const label of ["United States", "Peers", "Companies", "How it works", "Privacy"]) {
      expect(within(footer).getByRole("link", { name: label })).toBeDefined();
    }
    expect(
      within(footer).getByText(
        "Educational decision-support tool only — not regulated investment advice.",
      ),
    ).toBeDefined();
    expect(document.documentElement.dir).toBe("ltr");
    expect(document.documentElement.lang).toBe("en");
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith("/api/v1/auth/me", expect.any(Object));
    });
  });

  test("skip link moves keyboard focus to main content without mutating the hash", async () => {
    render(<App />);
    await screen.findByRole("heading", { level: 1, name: /Trace the\s+numbers\./ });
    window.location.hash = "#/sources";
    const skip = screen.getByRole("link", { name: "Skip to content" });
    fireEvent.click(skip);
    expect(document.activeElement?.id).toBe("main-content");
    expect(window.location.hash).toBe("#/sources");
  });

  test("hydrates the signed-in user on startup and reaches workspace or search without gate", async () => {
    fetchMock.mockImplementation(signedInFetch);
    render(<App />);
    expect(await screen.findByText("You are signed in as Sohail Iqbal.")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Open search" }));
    fireEvent.click(
      within(await screen.findByRole("dialog")).getByRole("option", { name: /^Search/ }),
    );
    expect(await screen.findByText("Search companies")).toBeDefined();
    expect(screen.queryByText("Sign in required")).toBeNull();
  });

  test("syncs a saved Urdu language preference on startup", async () => {
    fetchMock.mockImplementation((input: unknown) => {
      if (String(input) === "/api/v1/auth/me") {
        return Promise.resolve(
          new Response(JSON.stringify({ user: { ...sampleUser, language_preference: "ur" } }), {
            status: 200,
          }),
        );
      }
      return Promise.resolve(
        new Response(JSON.stringify({ error: "unauthorized", message: "Login required" }), {
          status: 401,
        }),
      );
    });
    render(<App />);
    await waitFor(() => {
      expect(document.documentElement.dir).toBe("rtl");
      expect(document.documentElement.lang).toBe("ur");
    });
    expect((await screen.findAllByText(ur.cover.fe06ConceptTitleEmphasis)).length).toBeGreaterThan(
      0,
    );
  });

  test("switches to Urdu with rtl direction and localized headline", async () => {
    render(<App />);
    fireEvent.click(screen.getAllByRole("button", { name: "اردو" })[0]);
    await waitFor(() => {
      expect(document.documentElement.dir).toBe("rtl");
      expect(document.documentElement.lang).toBe("ur");
    });
    expect((await screen.findAllByText(ur.cover.fe06ConceptTitleEmphasis)).length).toBeGreaterThan(
      0,
    );
  });

  test("opens the account view and checks the session when asked", async () => {
    render(<App />);
    fireEvent.click((await screen.findAllByRole("button", { name: "Sign in" }))[0]);
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith("/api/v1/auth/me", expect.any(Object));
    });
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeDefined();
  });

  test("shows the login gate when a signed-out visitor opens search", async () => {
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "Open search" }));
    fireEvent.click(await screen.findByRole("option", { name: /Search/ }));
    expect(await screen.findByText("Sign in required")).toBeDefined();
    expect(screen.getByText(/Deep analysis needs a login/)).toBeDefined();
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeDefined();
  });

  test("shows the login gate when a signed-out visitor opens the assistant via header Tools menu", async () => {
    render(<App />);
    const nav = screen.getByRole("navigation", { name: "Main navigation" });
    fireEvent.click(within(nav).getByRole("button", { name: "Tools" }));
    const disclosure = document.getElementById("primary-disclosure") as HTMLElement;
    fireEvent.click(within(disclosure).getByRole("button", { name: "Assistant" }));
    fireEvent.click(within(disclosure).getByRole("link", { name: "Ask a question" }));
    expect(await screen.findByText("Sign in required")).toBeDefined();
  });

  test("Escape closes open header disclosure menu cleanly", async () => {
    render(<App />);
    const nav = screen.getByRole("navigation", { name: "Main navigation" });
    const marketsBtn = within(nav).getByRole("button", { name: "Markets" });
    fireEvent.click(marketsBtn);
    const disclosure = document.getElementById("primary-disclosure") as HTMLElement;
    expect(disclosure.getAttribute("data-open")).toBe("true");
    fireEvent.keyDown(document, { key: "Escape" });
    await waitFor(() => {
      expect(disclosure.getAttribute("data-open")).toBe("false");
    });
  });

  test("a signed-in user opens profile from account menu and searches a company without the gate", async () => {
    fetchMock.mockImplementation(signedInFetch);
    render(<App />);
    expect(await screen.findByText("You are signed in as Sohail Iqbal.")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Signed in as Sohail Iqbal" }));
    const disclosure = document.getElementById("primary-disclosure") as HTMLElement;
    fireEvent.click(within(disclosure).getByRole("link", { name: "Profile" }));
    expect(await screen.findByRole("heading", { name: "Your profile" })).toBeDefined();

    fireEvent.click(screen.getByRole("button", { name: "Open search" }));
    fireEvent.click(
      within(await screen.findByRole("dialog")).getByRole("option", { name: /^Search/ }),
    );
    expect(await screen.findByText("Search companies")).toBeDefined();
    expect(screen.queryByText("Sign in required")).toBeNull();
    fireEvent.change(screen.getByLabelText("Company name or ticker"), {
      target: { value: "TEST" },
    });
    // Submit runs the search immediately (QA-S3-02): waiting on the
    // real 300ms debounce made this test flaky under parallel load.
    fireEvent.submit(
      screen.getByLabelText("Company name or ticker").closest("form") as HTMLElement,
    );
    expect(await screen.findByText(/TEST Company/)).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: /TEST Company/ }));
    expect(await screen.findByText("TEST", { selector: ".number" })).toBeDefined();
  });

  test("Market, Peers, Sources and Docs stay public without a login", async () => {
    render(<App />);
    fireEvent.click(
      within(screen.getByRole("contentinfo")).getByRole("link", { name: "United States" }),
    );
    expect(await screen.findByText("Is risk building up?")).toBeDefined();
    expect(screen.queryByText("Sign in required")).toBeNull();
    // Compact footer inside app views links directly to Sources and Documentation.
    const compactFooter = screen.getByRole("contentinfo");
    fireEvent.click(within(compactFooter).getByRole("link", { name: "Sources" }));
    expect(await screen.findByText("SEC EDGAR")).toBeDefined();
    fireEvent.click(
      within(screen.getByRole("contentinfo")).getByRole("link", { name: "Documentation" }),
    );
    expect(await screen.findByRole("heading", { name: "Documentation" })).toBeDefined();
    expect(screen.getAllByText("Formula catalogue").length).toBeGreaterThanOrEqual(1);
  });

  test("the bottom bar renders the five destinations and navigates", async () => {
    fetchMock.mockImplementation(signedInFetch);
    render(<App />);
    expect(await screen.findByText("You are signed in as Sohail Iqbal.")).toBeDefined();
    const bottomNav = screen.getByRole("navigation", { name: "Bottom navigation" });
    for (const label of ["Market", "Peers", "Companies", "Assistant", "More"]) {
      expect(within(bottomNav).getByRole("button", { name: label })).toBeDefined();
    }
    fireEvent.click(within(bottomNav).getByRole("button", { name: "Peers" }));
    expect(
      await screen.findByRole("heading", { name: "Where each company sits, not who's ahead." }),
    ).toBeDefined();
    fireEvent.click(within(bottomNav).getByRole("button", { name: "More" }));
    fireEvent.click(within(bottomNav).getByRole("menuitem", { name: "Sources" }));
    expect(await screen.findByText("SEC EDGAR")).toBeDefined();
  });

  test("the Peers screen stays visible and only notes the company it shows", async () => {
    fetchMock.mockImplementation(signedInFetch);
    render(<App />);
    expect(await screen.findByText("You are signed in as Sohail Iqbal.")).toBeDefined();
    const bottomNav = screen.getByRole("navigation", { name: "Bottom navigation" });
    fireEvent.click(within(bottomNav).getByRole("button", { name: "Peers" }));
    expect(
      await screen.findByRole("heading", { name: "Where each company sits, not who's ahead." }),
    ).toBeDefined();
    expect(await screen.findByRole("heading", { name: "Altman Z-Score" })).toBeDefined();
    fireEvent.click(within(bottomNav).getByRole("button", { name: "Companies" }));
    fireEvent.click(await screen.findByRole("button", { name: "Open TEST" }, { timeout: 5000 }));
    expect(await screen.findByText("TEST", { selector: ".number" })).toBeDefined();
  });

  test("opens the public documentation from the marketing footer", async () => {
    render(<App />);
    fireEvent.click(
      within(screen.getByRole("contentinfo")).getByRole("link", { name: "How it works" }),
    );
    expect(await screen.findByRole("heading", { name: "Documentation" })).toBeDefined();
    expect(screen.getAllByText("Formula catalogue").length).toBeGreaterThanOrEqual(1);
  });

  test("a Peers question opens the assistant and sends it", async () => {
    fetchMock.mockImplementation(signedInFetch);
    render(<App />);
    expect(await screen.findByText("You are signed in as Sohail Iqbal.")).toBeDefined();
    fireEvent.click(
      within(screen.getByRole("navigation", { name: "Bottom navigation" })).getByRole("button", {
        name: "Peers",
      }),
    );
    expect(await screen.findByRole("heading", { name: "Altman Z-Score" })).toBeDefined();
    fireEvent.change(screen.getByLabelText("Ask one question across all companies"), {
      target: { value: "How do the Altman scores compare?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText("How do the Altman scores compare?")).toBeDefined();
    expect(await screen.findByText("Synthetic test answer.")).toBeDefined();
  });

  test("the Company screen Assistant button opens the assistant for the company", async () => {
    fetchMock.mockImplementation(signedInFetch);
    render(<App />);
    expect(await screen.findByText("You are signed in as Sohail Iqbal.")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Open search" }));
    fireEvent.click(
      within(await screen.findByRole("dialog")).getByRole("option", { name: /^Search/ }),
    );
    expect(await screen.findByText("Search companies")).toBeDefined();
    fireEvent.change(screen.getByLabelText("Company name or ticker"), {
      target: { value: "TEST" },
    });
    // Submit runs the search immediately (QA-S3-02): waiting on the
    // real 300ms debounce made this test flaky under parallel load.
    fireEvent.submit(
      screen.getByLabelText("Company name or ticker").closest("form") as HTMLElement,
    );
    expect(await screen.findByText(/TEST Company/)).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: /TEST Company/ }));
    const ticker = await screen.findByText("TEST", { selector: ".number" });
    const panel = ticker.closest(".clay-card") as HTMLElement;
    fireEvent.click(within(panel).getByRole("button", { name: "Assistant" }));
    expect(await screen.findByRole("heading", { name: /Assistant/ })).toBeDefined();
    expect(screen.getByLabelText("Your question")).toBeDefined();
  });

  test("the Peers watchlist button toggles the viewed company", async () => {
    fetchMock.mockImplementation(signedInFetch);
    render(<App />);
    expect(await screen.findByText("You are signed in as Sohail Iqbal.")).toBeDefined();
    fireEvent.click(
      within(screen.getByRole("navigation", { name: "Bottom navigation" })).getByRole("button", {
        name: "Peers",
      }),
    );
    expect(await screen.findByRole("heading", { name: "Altman Z-Score" })).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Add to watchlist" }));
    expect(screen.getByRole("button", { name: "Remove from watchlist" })).toBeDefined();
  });

  test("sign-out from the More menu returns to the landing signed out", async () => {
    fetchMock.mockImplementation(signedInFetch);
    render(<App />);
    expect(await screen.findByText("You are signed in as Sohail Iqbal.")).toBeDefined();
    const bottomNav = screen.getByRole("navigation", { name: "Bottom navigation" });
    fireEvent.click(within(bottomNav).getByRole("button", { name: /More/ }));
    fireEvent.click(within(bottomNav).getByRole("menuitem", { name: "Sign out" }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith("/api/v1/auth/logout", expect.any(Object));
    });
    expect(
      await screen.findByRole(
        "heading",
        {
          level: 1,
          name: /Trace the\s+numbers\./,
        },
        { timeout: 5000 },
      ),
    ).toBeDefined();
    expect(screen.queryByRole("button", { name: "Signed in as Sohail Iqbal" })).toBeNull();
  });

  test("the shell shows one offline banner when the connection drops", async () => {
    Object.defineProperty(window.navigator, "onLine", { value: false, configurable: true });
    render(<App />);
    expect(
      await screen.findByText(
        "You're offline. Saved snapshots still open; live figures need a connection.",
      ),
    ).toBeDefined();
  });

  test("a signed-in user opening Companies sees the candidate list", async () => {
    fetchMock.mockImplementation(signedInFetch);
    render(<App />);
    expect(await screen.findByText("You are signed in as Sohail Iqbal.")).toBeDefined();
    fireEvent.click(
      within(screen.getByRole("contentinfo")).getByRole("link", { name: "Companies" }),
    );
    expect(await screen.findByRole("button", { name: "Open TEST" })).toBeDefined();
    expect(screen.queryByText("Sign in required")).toBeNull();
  });

  test("Sign in view navigates to Create account register screen", async () => {
    render(<App />);
    fireEvent.click((await screen.findAllByRole("button", { name: "Sign in" }))[0]);
    fireEvent.click(await screen.findByRole("button", { name: "Create account" }));
    expect(await screen.findByRole("heading", { name: "Create account" })).toBeDefined();
    expect(screen.getByLabelText("Confirm password")).toBeDefined();
    expect(screen.getByLabelText(/I accept the/)).toBeDefined();
    expect(screen.getByRole("img", { name: /Password strength/ })).toBeDefined();
  });

  test("an expired session routes to the account view with the gate", async () => {
    let return401 = false;
    fetchMock.mockImplementation((input: unknown) => {
      const url = String(input);
      if (url === "/api/v1/auth/me") {
        if (!return401) {
          return Promise.resolve(
            new Response(JSON.stringify({ user: sampleUser }), { status: 200 }),
          );
        }
        return Promise.resolve(
          new Response(JSON.stringify({ error: "unauthorized", message: "Login required" }), {
            status: 401,
          }),
        );
      }
      if (url === "/api/v1/acquisition/companies/candidates") {
        return Promise.resolve(
          new Response(
            JSON.stringify({ prototype_test_set: ["TEST"], sectors: { "TEST sector": ["TEST"] } }),
            { status: 200 },
          ),
        );
      }
      if (url.startsWith("/api/v1/acquisition/companies/search")) {
        if (!return401) {
          return Promise.resolve(
            new Response(JSON.stringify({ companies: [TEST_COMPANY] }), { status: 200 }),
          );
        }
        return Promise.resolve(
          new Response(JSON.stringify({ error: "unauthorized", message: "Login required" }), {
            status: 401,
          }),
        );
      }
      return Promise.resolve(
        new Response(JSON.stringify({ error: "not_found", message: "Not found." }), {
          status: 404,
        }),
      );
    });
    render(<App />);
    expect(await screen.findByText("You are signed in as Sohail Iqbal.")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Open search" }));
    fireEvent.click(
      within(await screen.findByRole("dialog")).getByRole("option", { name: /^Search/ }),
    );
    expect(await screen.findByText("Search companies")).toBeDefined();
    return401 = true;
    fireEvent.change(screen.getByLabelText("Company name or ticker"), {
      target: { value: "TEST" },
    });
    // Submit runs the search immediately (QA-S3-02): waiting on the
    // real 300ms debounce made this test flaky under parallel load.
    fireEvent.submit(
      screen.getByLabelText("Company name or ticker").closest("form") as HTMLElement,
    );
    expect(await screen.findByText("Sign in required")).toBeDefined();
    expect(screen.queryByRole("button", { name: "Signed in as Sohail Iqbal" })).toBeNull();
  });

  test("defaults to FE-06 dark theme and switches cleanly to warm stone light mode", async () => {
    render(<App />);
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(document.documentElement.style.getPropertyValue("--color-bg")).toBe("#0a0a0a");
    fireEvent.click(screen.getByRole("button", { name: "Light theme" }));
    await waitFor(() => {
      expect(document.documentElement.dataset.theme).toBe("light");
    });
    expect(document.documentElement.style.getPropertyValue("--color-bg")).toBe("#ebebe8");
    fireEvent.click(screen.getByRole("button", { name: "Dark theme" }));
    await waitFor(() => {
      expect(document.documentElement.dataset.theme).toBe("dark");
    });
    expect(document.documentElement.style.getPropertyValue("--color-bg")).toBe("#0a0a0a");
  });

  test("? opens the keyboard shortcuts sheet, Esc closes it, typing does not", async () => {
    render(<App />);
    await screen.findByRole("button", { name: "Open search" });

    fireEvent.keyDown(document.body, { key: "?" });
    const sheet = await screen.findByRole("dialog", { name: "Keyboard shortcuts" });
    expect(within(sheet).getByText("Open the quick search box")).toBeDefined();
    expect(within(sheet).getByText(/Ctrl/)).toBeDefined();
    expect(within(sheet).getByText("Esc")).toBeDefined();
    expect(within(sheet).getByText("Show this list")).toBeDefined();

    fireEvent.keyDown(document.body, { key: "Escape" });
    await waitFor(() => {
      expect(screen.queryByRole("dialog", { name: "Keyboard shortcuts" })).toBeNull();
    });

    // While typing in a field, "?" is just a character.
    const field = document.createElement("input");
    document.body.appendChild(field);
    field.focus();
    fireEvent.keyDown(field, { key: "?" });
    expect(screen.queryByRole("dialog", { name: "Keyboard shortcuts" })).toBeNull();
    field.remove();
  });

  test("en and ur translation bundles have identical keys", () => {
    expect(flattenKeys(en)).toEqual(flattenKeys(ur));
  });
});
