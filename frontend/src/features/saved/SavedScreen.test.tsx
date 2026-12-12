import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { SavedScreen } from "./SavedScreen";

initI18n();

const NOT_AVAILABLE_MESSAGE =
  "Not available yet — saved analyses are not stored by the backend (decision D67).";

beforeEach(() => {
  // listSavedAnalyses() throws before any fetch, but the fetch stub keeps
  // the pattern of the client tests for any future backend call.
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: true, status: 200, json: async () => ({}) })),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("SavedScreen", () => {
  test("shows the heading and the not-available error with Retry", async () => {
    render(<SavedScreen onBrowseCompanies={() => undefined} onOpenLive={() => undefined} />);
    expect(screen.getByText("Saved analyses")).toBeDefined();
    expect(await screen.findByText(NOT_AVAILABLE_MESSAGE)).toBeDefined();
    expect(screen.getByRole("button", { name: "Retry" })).toBeDefined();
    // The empty state must not appear: no empty list was returned.
    expect(screen.queryByText("You have no saved analyses yet.")).toBeNull();
  });

  test("Retry re-calls the backend and still shows not available", async () => {
    render(<SavedScreen onBrowseCompanies={() => undefined} onOpenLive={() => undefined} />);
    await screen.findByText(NOT_AVAILABLE_MESSAGE);
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByText(NOT_AVAILABLE_MESSAGE)).toBeDefined();
    expect(screen.getByRole("button", { name: "Retry" })).toBeDefined();
  });
});
