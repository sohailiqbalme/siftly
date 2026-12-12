import axe from "axe-core";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import App from "../../App";
import { initI18n } from "@siftly/shared";

const i18n = initI18n();

describe("AuthWorkspace axe smoke test", () => {
  afterEach(async () => {
    cleanup();
    vi.restoreAllMocks();
    await i18n.changeLanguage("en");
    window.location.hash = "";
    window.localStorage.clear();
  });

  test("auth workspace has no axe violations", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ error: "unauthorized", message: "Login required" }), {
        status: 401,
      }),
    );
    render(<App />);
    fireEvent.click(within(screen.getByRole("banner")).getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeDefined();

    // jsdom cannot compute rendered colours, so colour contrast is checked
    // in a real browser, not here.
    const results = await axe.run(document.body, {
      rules: { "color-contrast": { enabled: false } },
    });
    expect(results.violations).toEqual([]);
    await waitFor(() => {
      expect(document.title).toBe("Siftly — Sign in");
    });
  });
});
