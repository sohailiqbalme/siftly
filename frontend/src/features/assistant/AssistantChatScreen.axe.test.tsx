import axe from "axe-core";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { AssistantChatScreen } from "./AssistantChatScreen";

const i18n = initI18n();

afterEach(async () => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  await i18n.changeLanguage("en");
});

describe("AssistantChatScreen axe smoke test", () => {
  // axe.run takes several seconds; the default 5s test timeout flakes under
  // load, so allow 15s. The assertions are unchanged.
  test("assistant screen with empty history has no axe violations", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        if (url.includes("/assistant/history")) {
          return { ok: true, status: 200, json: async () => [] };
        }
        return { ok: true, status: 200, json: async () => ({}) };
      }),
    );
    render(
      <AssistantChatScreen
        ticker="TEST"
        companyName="Test Company"
        onSelectCompany={() => undefined}
      />,
    );
    expect(await screen.findByText("No questions yet.")).toBeDefined();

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
