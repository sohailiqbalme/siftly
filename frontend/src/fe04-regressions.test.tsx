import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { downloadEvidenceBundle, getHealth, getMacro, getSources } from "./api/client";
import { WorkspaceScreen } from "./features/shell/workspace/WorkspaceScreen";
import { decodeRules, validateField } from "./features/shell/workspace/fieldSchema";
import { surfaceBySlug } from "./features/shell/workspace/surfaces";
import { SourcesScreen } from "./features/sources/SourcesScreen";
import { MarketScreen } from "./features/market/MarketScreen";

/** FE-04 regression tests for defects found during verification
 * closure (F01–F11 audit). Each test fails on the pre-fix code. */

vi.mock("./api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./api/client")>();
  return {
    ...actual,
    getHealth: vi.fn(async () => ({ status: "ok" })),
    getSources: vi.fn(() => actual.getSources()),
    getMacro: vi.fn(),
  };
});

const i18n = initI18n();
const mockHealth = vi.mocked(getHealth);
const mockSources = vi.mocked(getSources);
const mockMacro = vi.mocked(getMacro);
const investor = { id: "2", name: "Test User", email: "u@example.com", role: "User" } as never;

function renderSurface(slug: string, user: never = investor) {
  return render(
    <WorkspaceScreen
      slug={slug}
      user={user}
      watchlist={[]}
      onOpenSurface={() => undefined}
      onNavigate={() => undefined}
      onSelectCompany={() => undefined}
    />,
  );
}

beforeEach(async () => {
  vi.clearAllMocks();
  mockHealth.mockResolvedValue({ status: "ok" });
  window.history.replaceState(null, "", "http://localhost/");
  await i18n.changeLanguage("en");
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  window.history.replaceState(null, "", "http://localhost/");
});

describe("FE-04 regressions", () => {
  test("F06/F10 rollover dates such as 2026-02-31 are rejected", () => {
    const surface = surfaceBySlug("personalized-feed");
    expect(surface).not.toBeNull();
    expect(validateField(surface!, "date", "2026-02-31", {})).toBe("workspace.errors.invalidDate");
    expect(validateField(surface!, "date", "2026-02-28", {})).toBeNull();
    expect(validateField(surface!, "date", "2024-02-29", {})).toBeNull();
  });

  test("F02 unchecking every column blocks review with a named error", () => {
    const { container } = renderSurface("indices", null as never);
    const boxes = container.querySelectorAll<HTMLInputElement>("[data-column-checkbox]");
    expect(boxes.length).toBeGreaterThan(1);
    boxes.forEach((box) => fireEvent.click(box));
    fireEvent.click(screen.getByRole("button", { name: "Review choices" }));
    expect(screen.getByText("Choose at least one column to show.")).toBeDefined();
    expect(screen.queryByText(/Nothing was sent, saved or screened/)).toBeNull();
    fireEvent.click(boxes[0]);
    fireEvent.click(screen.getByRole("button", { name: "Review choices" }));
    expect(screen.getByText(/Nothing was sent, saved or screened/)).toBeDefined();
  });

  test("F01 view toggles report a truthful pressed state on first render", () => {
    const first = renderSurface("movers", null as never);
    expect(screen.getByRole("button", { name: "Gainers" }).getAttribute("aria-pressed")).toBe(
      "true",
    );
    first.unmount();
    renderSurface("market-heatmap", null as never);
    expect(screen.getByRole("button", { name: "Table view" }).getAttribute("aria-pressed")).toBe(
      "true",
    );
  });

  test("F08 hand-edited link values the form would reject are not restored", () => {
    window.history.replaceState(
      null,
      "",
      "http://localhost/#/workspace/indices?market=not-a-market&horizon=year",
    );
    const { container } = renderSurface("indices", null as never);
    expect((container.querySelector('[data-field="market"]') as HTMLSelectElement).value).toBe("");
    expect((container.querySelector('[data-field="horizon"]') as HTMLSelectElement).value).toBe(
      "year",
    );
    expect(document.body.textContent).not.toContain("not-a-market");
  });

  test("F03 decoded screener rules blank invalid operands from edited links", () => {
    const decoded = decodeRules("and|roe:gt:abc:;sector:equals:atlantis:");
    expect(decoded).not.toBeNull();
    expect(decoded!.rules[0].value).toBe("");
    expect(decoded!.rules[1].value).toBe("");
    const valid = decodeRules("or|roe:between:-5:10");
    expect(valid!.rules[0].value).toBe("-5");
    expect(valid!.rules[0].valueTo).toBe("10");
  });

  test("F09 editing during an async copy cannot claim the new text was copied", async () => {
    let resolveCopy: () => void = () => undefined;
    const writeText = vi.fn(() => new Promise<void>((resolve) => (resolveCopy = resolve)));
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText },
      configurable: true,
    });
    renderSurface("contact-support", null as never);
    fireEvent.change(screen.getByLabelText(/^Message/), { target: { value: "First text" } });
    fireEvent.click(screen.getByRole("button", { name: "Copy message" }));
    fireEvent.change(screen.getByLabelText(/^Message/), { target: { value: "Edited text" } });
    resolveCopy();
    await waitFor(() => expect(writeText).toHaveBeenCalledWith("First text"));
    expect(screen.queryByText(/Copied\. Paste it/)).toBeNull();
  });

  test("F11 sources failure that is not an ApiError still shows retry", async () => {
    mockSources.mockRejectedValueOnce(new TypeError("boom"));
    render(<SourcesScreen />);
    expect(await screen.findByRole("button", { name: "Retry" })).toBeDefined();
  });

  test("F11 macro failure that is not an ApiError still shows retry", async () => {
    mockMacro.mockRejectedValueOnce(new TypeError("boom"));
    render(<MarketScreen />);
    expect(await screen.findByRole("button", { name: "Retry" })).toBeDefined();
    expect(screen.getByText(/No live session feed/)).toBeDefined();
  });

  test("F04 a deliberately wrong review expectation fails", () => {
    renderSurface("indices", null as never);
    fireEvent.change(screen.getByLabelText(/Market \(optional\)/), {
      target: { value: "pakistan" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Review choices" }));
    expect(screen.getByText("Market: Pakistan")).toBeDefined();
    expect(() => screen.getByText("Market: United States")).toThrow();
  });

  test("112 download filename cannot carry path separators", async () => {
    const anchorClick = vi
      .spyOn(HTMLAnchorElement.prototype, "click")
      .mockImplementation(() => undefined);
    vi.stubGlobal("URL", {
      ...URL,
      createObjectURL: vi.fn(() => "blob:test"),
      revokeObjectURL: vi.fn(),
    });
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        ok: true,
        status: 200,
        blob: async () => new Blob(["{}"]),
        headers: {
          get: () => 'attachment; filename="../../evil.json"',
        },
      })),
    );
    await downloadEvidenceBundle("c-1", "r-1", "json");
    expect(anchorClick).toHaveBeenCalled();
    const anchor = document.querySelector("a[download]") as HTMLAnchorElement | null;
    // The anchor is removed after click; assert via the click target.
    const clicked = anchorClick.mock.instances[0] as HTMLAnchorElement;
    expect(clicked.download).toBe("evil.json");
    expect(anchor).toBeNull();
  });
});
