import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { deleteSavedAnalysis } from "../../api/client";
import { SavedScreen } from "./SavedScreen";

initI18n();

// The list endpoint has no backend yet, so the items branch is reached
// through the mocked client, with synthetic saved items only.
vi.mock("../../api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../../api/client")>();
  return {
    ...actual,
    listSavedAnalyses: vi.fn(async () => [
      {
        id: "s-1",
        ticker: "SYN1",
        companyName: "Synthetic One",
        savedAt: "2026-12-10T00:00:00Z",
        snapshotDate: "2026-12-09",
      },
      {
        id: "s-2",
        ticker: "SYN2",
        companyName: "Synthetic Two",
        savedAt: "2026-12-10T00:00:00Z",
        snapshotDate: "2026-12-09",
      },
    ]),
    deleteSavedAnalysis: vi.fn(async () => undefined),
  };
});

const mockedDelete = vi.mocked(deleteSavedAnalysis);

afterEach(() => {
  cleanup();
  mockedDelete.mockClear();
  vi.restoreAllMocks();
});

describe("SavedScreen items", () => {
  test("each item shows the immutable badge and named open, export and delete actions", async () => {
    const onOpenLive = vi.fn();
    const print = vi.spyOn(window, "print").mockImplementation(() => undefined);
    render(<SavedScreen onBrowseCompanies={() => undefined} onOpenLive={onOpenLive} />);
    expect(await screen.findByText("Synthetic One")).toBeDefined();
    expect(screen.getByText("Synthetic Two")).toBeDefined();
    expect(screen.getAllByText("Immutable snapshot")).toHaveLength(2);
    expect(
      screen.getByRole("button", { name: "Open live report — Synthetic One (SYN1)" }),
    ).toBeDefined();
    expect(screen.getByRole("button", { name: "Export PDF — Synthetic Two (SYN2)" })).toBeDefined();
    expect(screen.getByRole("button", { name: "Delete — Synthetic One (SYN1)" })).toBeDefined();
    fireEvent.click(
      screen.getByRole("button", { name: "Open live report — Synthetic Two (SYN2)" }),
    );
    expect(onOpenLive).toHaveBeenCalledWith("SYN2");
    fireEvent.click(screen.getByRole("button", { name: "Export PDF — Synthetic One (SYN1)" }));
    expect(print).toHaveBeenCalledTimes(1);
  });

  test("Delete removes the item from the list", async () => {
    render(<SavedScreen onBrowseCompanies={() => undefined} onOpenLive={() => undefined} />);
    expect(await screen.findByText("Synthetic One")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Delete — Synthetic One (SYN1)" }));
    await screen.findByText("Synthetic Two");
    expect(screen.queryByText("Synthetic One")).toBeNull();
    expect(mockedDelete).toHaveBeenCalledTimes(1);
  });
});
