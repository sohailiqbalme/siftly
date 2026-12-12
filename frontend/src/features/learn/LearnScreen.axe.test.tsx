import axe from "axe-core";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test } from "vitest";
import { initI18n } from "@siftly/shared";
import { LearnScreen } from "./LearnScreen";

initI18n();

afterEach(() => {
  cleanup();
  window.localStorage.clear();
});

describe("LearnScreen axe smoke test", () => {
  // axe.run takes several seconds; the default 5s test timeout flakes under
  // load, so allow 15s. The assertions are unchanged.
  test("learn path has no axe violations", async () => {
    render(<LearnScreen />);
    expect(screen.getByText("Learn path")).toBeDefined();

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
