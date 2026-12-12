import axe from "axe-core";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { AboutScreen } from "../about/AboutScreen";
import { NotFoundPage } from "./SystemPages";

initI18n();

afterEach(() => {
  cleanup();
});

describe("about and system pages axe smoke test", () => {
  // axe.run takes several seconds; the default 5s test timeout flakes under
  // load, so allow 15s. The assertions are unchanged.
  test("about page has no axe violations", async () => {
    render(<AboutScreen onNavigate={vi.fn()} />);
    expect(screen.getByText("About Siftly")).toBeDefined();

    // jsdom cannot compute rendered colours, so colour contrast is checked
    // in a real browser, not here.
    const results = await axe.run(document.body, {
      rules: {
        "color-contrast": { enabled: false },
      },
    });
    expect(results.violations).toEqual([]);
  }, 15000);

  test("404 page has no axe violations", async () => {
    render(<NotFoundPage onNavigate={vi.fn()} />);
    expect(screen.getByText("This page does not exist")).toBeDefined();

    const results = await axe.run(document.body, {
      rules: {
        "color-contrast": { enabled: false },
      },
    });
    expect(results.violations).toEqual([]);
  }, 15000);
});
