import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { en, ur } from "@siftly/i18n";
import type { paths } from "@siftly/api-types";
import App from "./App";
import "./i18n";

describe("App", () => {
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
    expect(Object.keys(en.app).sort()).toEqual(Object.keys(ur.app).sort());
  });
});
