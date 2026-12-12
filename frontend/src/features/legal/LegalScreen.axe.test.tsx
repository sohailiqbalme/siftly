import axe from "axe-core";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { LegalScreen } from "./LegalScreen";

initI18n();

afterEach(() => {
  cleanup();
});

describe("LegalScreen axe smoke test", () => {
  // axe.run takes several seconds; the default 5s test timeout flakes under
  // load, so allow 15s. The assertions are unchanged.
  test("privacy page has no axe violations", async () => {
    render(<LegalScreen page="privacy" onNavigate={vi.fn()} />);
    expect(screen.getByText(/Last updated/)).toBeDefined();

    // jsdom cannot compute rendered colours, so colour contrast is checked
    // in a real browser, not here.
    const results = await axe.run(document.body, {
      rules: {
        "color-contrast": { enabled: false },
      },
    });
    expect(results.violations).toEqual([]);
  }, 15000);
});
