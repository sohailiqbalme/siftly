import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { en, ur } from "@siftly/i18n";
import type { paths } from "@siftly/api-types";
import App from "./App";
import "./i18n";
import i18n from "./i18n";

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
  beforeEach(() => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ error: "unauthorized", message: "Login required" }), {
        status: 401,
      }),
    );
  });

  afterEach(() => {
    vi.restoreAllMocks();
    void i18n.changeLanguage("en");
  });

  test("shows universal subtitle in English with ltr direction by default", () => {
    const healthPath: keyof paths = "/health";
    expect(healthPath).toBe("/health");

    render(<App />);
    expect(screen.getByRole("heading", { name: "Investment Analysis" })).toBeDefined();
    expect(
      screen.getByText("Evidence-grounded fundamental analysis for companies in any market."),
    ).toBeDefined();
    expect(document.documentElement.dir).toBe("ltr");
    expect(document.documentElement.lang).toBe("en");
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

  test("en and ur translation bundles have identical keys", () => {
    expect(flattenKeys(en)).toEqual(flattenKeys(ur));
  });
});
