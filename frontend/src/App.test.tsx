import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { en, ur } from "@siftly/i18n";
import type { paths } from "@siftly/api-types";
import App from "./App";
import "./i18n";
import i18n from "./i18n";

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
  });

  test("shows the v3 cover page by default with the nav pills and footer", async () => {
    const healthPath: keyof paths = "/health";
    expect(healthPath).toBe("/health");

    render(<App />);
    expect(screen.getByRole("heading", { level: 1, name: "Investment Analysis" })).toBeDefined();
    expect(screen.getByText("See what the numbers actually say.")).toBeDefined();
    const nav = screen.getByRole("navigation");
    for (const pill of ["Market", "Peers", "Company", "Assistant", "Sources", "Documentation"]) {
      expect(within(nav).getByRole("button", { name: new RegExp(pill) })).toBeDefined();
    }
    expect(
      within(screen.getByRole("contentinfo")).getByText(
        "Educational decision-support tool only — not regulated investment advice.",
      ),
    ).toBeDefined();
    expect(document.documentElement.dir).toBe("ltr");
    expect(document.documentElement.lang).toBe("en");
    // Startup hydrates the session: /auth/me is fetched even before the
    // account view opens.
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith("/api/v1/auth/me", expect.any(Object));
    });
  });

  test("hydrates the signed-in user on startup and the cover offers search", async () => {
    fetchMock.mockImplementation(signedInFetch);
    render(<App />);
    expect(await screen.findByText("You are signed in as Sohail Iqbal.")).toBeDefined();
    const cover = screen.getByRole("region", { name: "See what the numbers actually say." });
    fireEvent.click(within(cover).getByRole("button", { name: "Search" }));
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
    expect(screen.getByText(ur.app.subtitle)).toBeDefined();
  });

  test("switches to Urdu with rtl direction and universal subtitle", async () => {
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "Switch to Urdu" }));
    await waitFor(() => {
      expect(document.documentElement.dir).toBe("rtl");
      expect(document.documentElement.lang).toBe("ur");
    });
    expect(screen.getByText(ur.app.subtitle)).toBeDefined();
  });

  test("opens the account view and checks the session when asked", async () => {
    render(<App />);
    fireEvent.click(within(screen.getByRole("banner")).getByRole("button", { name: "Sign in" }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith("/api/v1/auth/me", expect.any(Object));
    });
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeDefined();
  });

  test("shows the login gate when a signed-out visitor opens search", async () => {
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByText("Sign in required")).toBeDefined();
    expect(screen.getByText(/Deep analysis needs a login/)).toBeDefined();
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeDefined();
  });

  test("shows the login gate when a signed-out visitor opens the company pill", async () => {
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /Company/ }));
    expect(await screen.findByText("Sign in required")).toBeDefined();
  });

  test("a signed-in user opens search and a company without the gate", async () => {
    fetchMock.mockImplementation(signedInFetch);
    render(<App />);
    expect(await screen.findByText("You are signed in as Sohail Iqbal.")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: /Account/ }));
    expect(await screen.findByRole("heading", { name: "Your profile" })).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByText("Search companies")).toBeDefined();
    expect(screen.queryByText("Sign in required")).toBeNull();
    fireEvent.change(screen.getByLabelText("Company name or ticker"), {
      target: { value: "TEST" },
    });
    expect(await screen.findByText(/TEST Company/)).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: /TEST Company/ }));
    expect(await screen.findByText("TEST", { selector: ".number" })).toBeDefined();
  });

  test("Market, Peers, Sources and Docs stay public without a login", async () => {
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /Market/ }));
    expect(await screen.findByText("Is risk building up?")).toBeDefined();
    expect(screen.queryByText("Sign in required")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /Sources/ }));
    expect(await screen.findByText("SEC EDGAR")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: /Documentation/ }));
    expect(await screen.findByRole("heading", { name: "Documentation" })).toBeDefined();
    expect(screen.getAllByText("Formula catalogue")).toHaveLength(2);
  });

  test("the Peers screen stays visible and only notes the company it shows", async () => {
    fetchMock.mockImplementation(signedInFetch);
    render(<App />);
    expect(await screen.findByText("You are signed in as Sohail Iqbal.")).toBeDefined();
    fireEvent.click(within(screen.getByRole("navigation")).getByRole("button", { name: /Peers/ }));
    // Regression: Peers used to report its first company through the
    // navigating selectCompany, which bounced straight to the Company view.
    expect(
      await screen.findByRole("heading", { name: "Where each company sits, not who's ahead." }),
    ).toBeDefined();
    // Wait for the peer lines to load: only then has Peers reported the
    // company it is showing back to the shell.
    expect(await screen.findByText("Altman Z-Score")).toBeDefined();
    fireEvent.click(
      within(screen.getByRole("navigation")).getByRole("button", { name: /Company/ }),
    );
    expect(await screen.findByText("TEST", { selector: ".number" })).toBeDefined();
  });

  test("opens the public documentation from the navigation", async () => {
    render(<App />);
    fireEvent.click(
      within(screen.getByRole("navigation")).getByRole("button", { name: /Documentation/ }),
    );
    expect(await screen.findByRole("heading", { name: "Documentation" })).toBeDefined();
    expect(screen.getAllByText("Formula catalogue")).toHaveLength(2);
  });

  test("switches between dark and light themes cleanly", async () => {
    render(<App />);
    expect(document.documentElement.dataset.theme).toBe("dark");
    fireEvent.click(screen.getByRole("button", { name: "Light theme" }));
    await waitFor(() => {
      expect(document.documentElement.dataset.theme).toBe("light");
    });
    expect(document.documentElement.style.getPropertyValue("--color-bg")).toBe("#f3effd");
    fireEvent.click(screen.getByRole("button", { name: "Dark theme" }));
    await waitFor(() => {
      expect(document.documentElement.dataset.theme).toBe("dark");
    });
  });

  test("en and ur translation bundles have identical keys", () => {
    expect(flattenKeys(en)).toEqual(flattenKeys(ur));
  });
});
