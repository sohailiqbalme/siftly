import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { SourcesScreen } from "./SourcesScreen";
import { initI18n } from "@siftly/shared";

initI18n();

describe("SourcesScreen", () => {
  beforeEach(() => {
    // Health reports no per-source configuration.
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({ ok: true, status: 200, json: async () => ({ status: "ok" }) })),
    );
  });
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  test("shows truthful source cards, adapter explainer and never list", () => {
    render(<SourcesScreen />);
    expect(screen.getByRole("heading", { name: "SEC EDGAR" })).toBeDefined();
    expect(screen.getByRole("heading", { name: "BLS / BEA / Treasury" })).toBeDefined();
    expect(screen.getByRole("heading", { name: "How a new market is added" })).toBeDefined();
    expect(screen.getByText("• No advice")).toBeDefined();
    // Honest status: only keyless EDGAR Live, key-dependent sources
    // built-key-needed, unapproved planned — never hard-coded Live.
    expect(screen.getAllByText("Live")).toHaveLength(1);
    expect(screen.getAllByText("Built — key needed")).toHaveLength(4);
    expect(screen.getAllByText("Planned")).toHaveLength(3);
    expect(screen.queryByText(/FRED/)).toBeNull();
  });
});
