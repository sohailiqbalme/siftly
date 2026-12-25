import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { ApiError, getSources } from "../../api/client";
import { SourcesScreen } from "./SourcesScreen";

initI18n();

// The mock wraps the real client: the default behaviour is the real
// getSources() (cards from the i18n bundle), and individual tests override
// it for one call.
vi.mock("../../api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../../api/client")>();
  return {
    ...actual,
    getSources: vi.fn(() => actual.getSources()),
  };
});

const mockedGetSources = vi.mocked(getSources);

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: true, status: 200, json: async () => ({}) })),
  );
});

afterEach(() => {
  cleanup();
  mockedGetSources.mockClear();
  vi.unstubAllGlobals();
});

describe("SourcesScreen", () => {
  test("shows a loading skeleton first", async () => {
    render(<SourcesScreen />);
    expect(screen.getByRole("status", { name: "Loading…" })).toBeDefined();
    // Let the load settle inside act so no update leaks past the test.
    await screen.findByText("SEC EDGAR");
  });

  test("renders one card per real source with honest status, never hard-coded live", async () => {
    render(<SourcesScreen />);
    expect(await screen.findByText("SEC EDGAR")).toBeDefined();
    expect(screen.getByText("Sources")).toBeDefined();
    expect(screen.getByText("Twelve Data / Massive")).toBeDefined();
    expect(screen.getByText("BLS / BEA / Treasury")).toBeDefined();
    expect(screen.getByText("Gemini / Groq")).toBeDefined();
    expect(screen.getByText("Groq Whisper / browser voice")).toBeDefined();
    expect(screen.getByText("13F filings (EDGAR)")).toBeDefined();
    expect(screen.getByText("Form 4 insider filings (EDGAR)")).toBeDefined();
    expect(screen.getByText("News headline tone")).toBeDefined();
    // Health reports no configuration: only keyless EDGAR is Live;
    // price/macro/llm/voice are built but need keys; 13F, Form 4 and
    // headline tone are planned or not approved yet.
    expect(screen.getAllByText("Live")).toHaveLength(1);
    expect(screen.getAllByText("Built — key needed")).toHaveLength(4);
    expect(screen.getAllByText("Planned")).toHaveLength(3);
    expect(document.querySelectorAll(".status-dot")).toHaveLength(1);
    expect(document.querySelectorAll(".status-dot-delayed")).toHaveLength(7);
    // Card copy comes from the i18n bundle, not invented here.
    expect(screen.getByText("Official company filings (10-K, 10-Q, 8-K).")).toBeDefined();
    expect(screen.getByText(/Filings as published/)).toBeDefined();
    expect(screen.getByText(/Provides the figures Siftly analyses/)).toBeDefined();
    expect(screen.getByText(/EDGAR never provides market prices/)).toBeDefined();
    // Prices: free, config-selected, delayed EOD, personal/internal use.
    expect(screen.getByText(/chosen in configuration: Twelve Data Basic or Massive/)).toBeDefined();
    expect(screen.getByText(/Delayed end-of-day price data only/)).toBeDefined();
    expect(screen.getByText(/personal and internal educational use/)).toBeDefined();
    // Macro: BEA key named as the missing piece until configured.
    expect(screen.getByText(/BEA needs a free key/)).toBeDefined();
    // Explanations: Gemini free-tier disclosure, no personal data.
    expect(screen.getByText(/may be used by Google to improve its products/)).toBeDefined();
    expect(screen.getByText(/reviewed by people working for Google/)).toBeDefined();
    expect(screen.getByText(/No personal data is sent/)).toBeDefined();
    // Voice: audio disclosure and Urdu-voice honesty.
    expect(screen.getByText(/recorded audio is sent to Groq for transcription/)).toBeDefined();
    expect(screen.getByText(/browser speech recognition, to your browser/)).toBeDefined();
    expect(screen.getByText(/Urdu is read only by an Urdu voice/)).toBeDefined();
  });

  test("explains the adapter model and the local-currency rule", async () => {
    render(<SourcesScreen />);
    expect(await screen.findByText("How a new market is added")).toBeDefined();
    expect(screen.getByText(/One data adapter per market/)).toBeDefined();
    expect(screen.getByText(/never silently converted/)).toBeDefined();
    expect(screen.getByText(/Headline tone labels — not approved/)).toBeDefined();
  });

  test("ends with the what-Siftly-never-does card", async () => {
    render(<SourcesScreen />);
    expect(await screen.findByText("What Siftly never does")).toBeDefined();
    for (const item of [
      "No advice",
      "No prediction",
      "No trading",
      "No ranking",
      "No sentiment scores",
    ]) {
      expect(screen.getByText(item)).toBeDefined();
    }
  });

  test("an empty sources list shows the empty state", async () => {
    mockedGetSources.mockResolvedValueOnce([]);
    render(<SourcesScreen />);
    expect(await screen.findByText("No data sources to show yet.")).toBeDefined();
    expect(screen.queryByText("SEC EDGAR")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByText("SEC EDGAR")).toBeDefined();
  });

  test("an error shows Retry, and retry loads the cards", async () => {
    mockedGetSources.mockRejectedValueOnce(new ApiError({ code: "network_error", message: "" }, 0));
    render(<SourcesScreen />);
    expect(await screen.findByRole("alert")).toBeDefined();
    expect(screen.getByText("The server could not be reached. Please try again.")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByText("SEC EDGAR")).toBeDefined();
    expect(mockedGetSources).toHaveBeenCalledTimes(2);
  });
});
