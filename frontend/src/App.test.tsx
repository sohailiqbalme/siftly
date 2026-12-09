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

  test("shows the cover page by default with universal subtitle in English and ltr direction", async () => {
    const healthPath: keyof paths = "/health";
    expect(healthPath).toBe("/health");

    render(<App />);
    expect(screen.getByRole("heading", { level: 1, name: "Investment Analysis" })).toBeDefined();
    expect(
      screen.getAllByText("Evidence-grounded fundamental analysis for companies in any market."),
    ).toHaveLength(2);
    expect(screen.getByRole("region", { name: "About this project" })).toBeDefined();
    expect(screen.getByRole("heading", { name: "How it works" })).toBeDefined();
    expect(document.documentElement.dir).toBe("ltr");
    expect(document.documentElement.lang).toBe("en");
    // Startup hydrates the session: /auth/me is fetched even before the
    // account view opens.
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith("/api/v1/auth/me", expect.any(Object));
    });
  });

  test("hydrates the signed-in user on startup and the cover offers search", async () => {
    fetchMock.mockImplementation((input: unknown) => {
      if (String(input) === "/api/v1/auth/me") {
        return Promise.resolve(new Response(JSON.stringify({ user: sampleUser }), { status: 200 }));
      }
      return Promise.resolve(new Response(JSON.stringify({ companies: [] }), { status: 200 }));
    });
    render(<App />);
    expect(await screen.findByText("You are signed in as Sohail Iqbal.")).toBeDefined();
    const cover = screen.getByRole("region", { name: "About this project" });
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
    expect(await screen.findAllByText(ur.app.subtitle)).toHaveLength(2);
  });

  test("switches to Urdu with rtl direction and universal subtitle", async () => {
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "Switch to Urdu" }));
    await waitFor(() => {
      expect(document.documentElement.dir).toBe("rtl");
      expect(document.documentElement.lang).toBe("ur");
    });
    expect(await screen.findAllByText(ur.app.subtitle)).toHaveLength(2);
  });

  test("opens the account view and checks the session when asked", async () => {
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /Account/ }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith("/api/v1/auth/me", expect.any(Object));
    });
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeDefined();
  });

  test("shows the login gate when a signed-out visitor opens search", async () => {
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /Search/ }));
    expect(await screen.findByText("Sign in required")).toBeDefined();
    expect(screen.getByText(/Deep analysis needs a login/)).toBeDefined();
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeDefined();
  });

  test("a signed-in user opens search without the gate", async () => {
    const testCompany = {
      company_id: "test-company-1",
      name: "TEST Company",
      sector: "TEST sector",
      market_code: "TEST",
      fiscal_year_end_month: 12,
      contract_version: "1.0.0",
    };
    fetchMock.mockImplementation((input: unknown) => {
      const url = String(input);
      if (url === "/api/v1/auth/me") {
        return Promise.resolve(new Response(JSON.stringify({ user: sampleUser }), { status: 200 }));
      }
      if (url.startsWith("/api/v1/acquisition/companies/search")) {
        return Promise.resolve(
          new Response(JSON.stringify({ companies: [testCompany] }), { status: 200 }),
        );
      }
      return Promise.resolve(
        new Response(JSON.stringify({ error: "not_found", message: "Not found." }), {
          status: 404,
        }),
      );
    });
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /Account/ }));
    expect(await screen.findByRole("heading", { name: "Your profile" })).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: /Search/ }));
    expect(await screen.findByText("Search companies")).toBeDefined();
    expect(screen.queryByText("Sign in required")).toBeNull();
    fireEvent.change(screen.getByLabelText("Company name or ticker"), {
      target: { value: "TEST" },
    });
    fireEvent.click(document.querySelector('form button[type="submit"]') as HTMLElement);
    expect(await screen.findByText(/TEST Company/)).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: /Open analysis/ }));
    expect(await screen.findByText(/TEST Company — TEST sector/)).toBeDefined();
  });

  test("opens the public documentation from the navigation", async () => {
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /Documentation/ }));
    expect(await screen.findByRole("heading", { name: "Documentation" })).toBeDefined();
    expect(screen.getAllByText("Formula catalogue")).toHaveLength(2);
  });

  test("en and ur translation bundles have identical keys", () => {
    expect(flattenKeys(en)).toEqual(flattenKeys(ur));
  });
});
