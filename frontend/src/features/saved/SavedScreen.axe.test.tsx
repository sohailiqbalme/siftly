import axe from "axe-core";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { SavedScreen } from "./SavedScreen";

const i18n = initI18n();

beforeEach(() => {
  // listSavedAnalyses() throws before any fetch, but the fetch stub keeps
  // the pattern of the client tests for any future backend call.
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: true, status: 200, json: async () => ({}) })),
  );
});

afterEach(async () => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  await i18n.changeLanguage("en");
});

describe("SavedScreen axe smoke test", () => {
  // axe.run takes several seconds; the default 5s test timeout flakes under
  // load, so allow 15s. The assertions are unchanged.
  test("saved screen with the not-available error has no axe violations", async () => {
    render(<SavedScreen onBrowseCompanies={() => undefined} onOpenLive={() => undefined} />);
    expect(
      await screen.findByText(
        "Not available yet — saved analyses are not stored by the backend (decision D67).",
      ),
    ).toBeDefined();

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
