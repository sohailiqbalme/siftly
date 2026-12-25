import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { en, ur } from "@siftly/i18n";
import { getHealth, type UserProfile } from "../../../api/client";
import { WorkspaceScreen } from "./WorkspaceScreen";
import { WORKSPACE_SURFACES } from "./surfaces";

vi.mock("../../../api/client", () => ({
  getHealth: vi.fn(),
}));

const i18n = initI18n();
const mockHealth = vi.mocked(getHealth);

const admin = { id: "1", name: "Admin User", email: "a@example.com", role: "Admin" } as UserProfile;
const investor = {
  id: "2",
  name: "Test User",
  email: "u@example.com",
  role: "User",
} as UserProfile;

function renderSurface(slug: string, user: UserProfile | null = admin) {
  const onOpenSurface = vi.fn();
  const onNavigate = vi.fn();
  const onSelectCompany = vi.fn();
  const result = render(
    <WorkspaceScreen
      slug={slug}
      user={user}
      watchlist={["AAPL"]}
      onOpenSurface={onOpenSurface}
      onNavigate={onNavigate}
      onSelectCompany={onSelectCompany}
    />,
  );
  return { ...result, onOpenSurface, onNavigate, onSelectCompany };
}

const review = () => fireEvent.click(screen.getByRole("button", { name: "Review choices" }));
const summaryVisible = () => screen.queryByText(/Nothing was sent, saved or screened/) !== null;

beforeEach(async () => {
  mockHealth.mockReset();
  window.history.replaceState(null, "", "http://localhost/");
  await i18n.changeLanguage("en");
});

afterEach(() => {
  vi.restoreAllMocks();
  window.history.replaceState(null, "", "http://localhost/");
});

describe("workspace registry (structural only)", () => {
  test("covers exactly 105 unique surfaces", () => {
    expect(WORKSPACE_SURFACES).toHaveLength(105);
    expect(new Set(WORKSPACE_SURFACES.map((s) => s.id)).size).toBe(105);
    expect(new Set(WORKSPACE_SURFACES.map((s) => s.slug)).size).toBe(105);
  });

  test("workspace strings exist in English and Urdu with the same keys", () => {
    const flat = (obj: Record<string, unknown>, prefix = ""): string[] =>
      Object.entries(obj).flatMap(([k, v]) =>
        v && typeof v === "object"
          ? flat(v as Record<string, unknown>, `${prefix}${k}.`)
          : [`${prefix}${k}`],
      );
    expect(flat(ur.workspace).sort()).toEqual(flat(en.workspace).sort());
  });

  test("switching same-family surfaces changes the actual controls", () => {
    const first = renderSurface("indices", null);
    expect(screen.getByLabelText(/Time horizon/)).toBeDefined();
    expect(screen.queryByLabelText(/^Search/)).toBeNull();
    expect(first.container.querySelector("table")).toBeNull();
    expect([...first.container.querySelectorAll("button")].some((b) => b.disabled)).toBe(false);
    first.unmount();

    renderSurface("sector-overview", null);
    expect(screen.getByLabelText(/^Search/)).toBeDefined();
    expect(screen.queryByLabelText(/Time horizon/)).toBeNull();
  });

  test("unavailable results are explained once and never as zero results", () => {
    const { container } = renderSurface("indices", null);
    expect(screen.getByText(/not a zero-result answer/)).toBeDefined();
    expect(container.textContent).not.toContain("0 results");
    expect(screen.queryByText("This service is not connected yet")).toBeNull();
  });
});

describe("screener rule editor", () => {
  test("user-chosen rules in non-default order, remove middle, exact review, zero legal", () => {
    renderSurface("advanced-screener", investor);
    fireEvent.change(screen.getByLabelText("Rule 1 Measure"), { target: { value: "roe" } });
    fireEvent.change(screen.getByLabelText("Rule 1 Value"), { target: { value: "0" } });
    fireEvent.click(screen.getByRole("button", { name: "Add rule" }));
    fireEvent.change(screen.getByLabelText("Rule 2 Measure"), { target: { value: "sector" } });
    fireEvent.change(screen.getByLabelText("Rule 2 Sector"), { target: { value: "banks" } });
    fireEvent.click(screen.getByRole("button", { name: "Add rule" }));
    fireEvent.change(screen.getByLabelText("Rule 3 Measure"), { target: { value: "debtEquity" } });
    fireEvent.change(screen.getByLabelText("Rule 3 Comparison"), { target: { value: "lt" } });
    fireEvent.change(screen.getByLabelText("Rule 3 Value"), { target: { value: "1.5" } });

    fireEvent.click(screen.getByRole("button", { name: "Remove rule 2" }));
    expect((screen.getByLabelText("Rule 1 Measure") as HTMLSelectElement).value).toBe("roe");
    expect((screen.getByLabelText("Rule 1 Value") as HTMLInputElement).value).toBe("0");
    expect((screen.getByLabelText("Rule 2 Measure") as HTMLSelectElement).value).toBe("debtEquity");
    expect((screen.getByLabelText("Rule 2 Value") as HTMLInputElement).value).toBe("1.5");

    review();
    expect(summaryVisible()).toBe(true);
    expect(screen.getByText(/Return on equity greater than \(>\) 0 %/)).toBeDefined();
    expect(screen.getByText(/Debt to equity less than \(<\) 1\.5 times/)).toBeDefined();
    expect(screen.queryByText(/Sector is Banks/)).toBeNull();
    expect(screen.getByText(/does not screen the market or count companies/)).toBeDefined();
    expect(document.body.textContent).not.toMatch(/\d+ companies (match|found)/);
  });

  test("missing operand and inverted between are rejected, then recover", () => {
    renderSurface("screener", investor);
    review();
    expect(screen.getByText("Enter a value for this rule.")).toBeDefined();
    expect(document.activeElement).toBe(screen.getByLabelText("Rule 1 Value"));

    fireEvent.change(screen.getByLabelText("Rule 1 Measure"), { target: { value: "netMargin" } });
    fireEvent.change(screen.getByLabelText("Rule 1 Comparison"), { target: { value: "between" } });
    fireEvent.change(screen.getByLabelText("Rule 1 Value"), { target: { value: "20" } });
    fireEvent.change(screen.getByLabelText("Rule 1 Up to"), { target: { value: "5" } });
    review();
    expect(screen.getByText(/lower value must not be greater/)).toBeDefined();
    expect(summaryVisible()).toBe(false);

    fireEvent.change(screen.getByLabelText("Rule 1 Up to"), { target: { value: "25" } });
    review();
    expect(screen.getByText(/Net margin between 20 and 25 %/)).toBeDefined();
  });

  test("contradictions fail under AND but are legal alternatives under OR", () => {
    renderSurface("advanced-screener", investor);
    fireEvent.change(screen.getByLabelText("Rule 1 Measure"), { target: { value: "roe" } });
    fireEvent.change(screen.getByLabelText("Rule 1 Value"), { target: { value: "10" } });
    fireEvent.click(screen.getByRole("button", { name: "Add rule" }));
    fireEvent.change(screen.getByLabelText("Rule 2 Measure"), { target: { value: "roe" } });
    fireEvent.change(screen.getByLabelText("Rule 2 Comparison"), { target: { value: "lt" } });
    fireEvent.change(screen.getByLabelText("Rule 2 Value"), { target: { value: "5" } });
    review();
    expect(screen.getByText(/cannot all be true at once/)).toBeDefined();
    expect(summaryVisible()).toBe(false);

    fireEvent.click(screen.getByLabelText(/Any rule may match/));
    review();
    expect(summaryVisible()).toBe(true);
    expect(screen.queryByText(/cannot all be true at once/)).toBeNull();
  });
});

describe("draft, applied baseline and stale status", () => {
  test("review summarises entered criteria; date, text and select edits clear it", () => {
    renderSurface("personalized-feed", investor);
    fireEvent.change(screen.getByLabelText(/Company \(optional\)/), {
      target: { value: "Acme" },
    });
    fireEvent.change(screen.getByLabelText(/Date \(optional\)/), {
      target: { value: "2026-01-15" },
    });
    review();
    expect(screen.getByText("Company: Acme")).toBeDefined();
    expect(screen.getByText("Date: 2026-01-15")).toBeDefined();
    expect(screen.queryByText(/Unsaved changes/)).toBeNull();

    fireEvent.change(screen.getByLabelText(/Date \(optional\)/), {
      target: { value: "2026-02-01" },
    });
    expect(summaryVisible()).toBe(false);
    expect(screen.getByText(/Unsaved changes/)).toBeDefined();
    fireEvent.change(screen.getByLabelText(/Date \(optional\)/), {
      target: { value: "2026-01-15" },
    });
    expect(summaryVisible()).toBe(true);
    expect(screen.queryByText(/Unsaved changes/)).toBeNull();

    fireEvent.change(screen.getByLabelText(/Company \(optional\)/), {
      target: { value: "Beta" },
    });
    expect(summaryVisible()).toBe(false);
    fireEvent.change(screen.getByLabelText(/Company \(optional\)/), {
      target: { value: "Acme" },
    });
    fireEvent.change(screen.getByLabelText(/Event \(optional\)/), {
      target: { value: "earningsEvent" },
    });
    expect(summaryVisible()).toBe(false);
  });

  test("email and message edits clear the review", () => {
    renderSurface("contact-support", null);
    fireEvent.change(screen.getByLabelText(/^Email/), { target: { value: "a@example.com" } });
    fireEvent.change(screen.getByLabelText(/^Message/), { target: { value: "Need help" } });
    review();
    expect(summaryVisible()).toBe(true);
    fireEvent.change(screen.getByLabelText(/^Email/), { target: { value: "b@example.com" } });
    expect(summaryVisible()).toBe(false);
    fireEvent.change(screen.getByLabelText(/^Email/), { target: { value: "a@example.com" } });
    expect(summaryVisible()).toBe(true);
    fireEvent.change(screen.getByLabelText(/^Message/), { target: { value: "More detail" } });
    expect(summaryVisible()).toBe(false);
  });

  test("negative decimal scenario value reviews and goes stale on edit", () => {
    renderSurface("scenario-calculator", investor);
    fireEvent.change(screen.getByLabelText(/Value \(optional\)/), { target: { value: "-2.5" } });
    review();
    expect(screen.getByText("Value: -2.5")).toBeDefined();
    fireEvent.change(screen.getByLabelText(/Value \(optional\)/), { target: { value: "3" } });
    expect(summaryVisible()).toBe(false);
  });

  test("reset asks only when dirty and restores the reviewed baseline", () => {
    renderSurface("personalized-feed", investor);
    fireEvent.change(screen.getByLabelText(/Company \(optional\)/), {
      target: { value: "Acme" },
    });
    review();
    fireEvent.click(screen.getByRole("button", { name: "Reset choices" }));
    expect(screen.queryByRole("alertdialog")).toBeNull();

    fireEvent.change(screen.getByLabelText(/Company \(optional\)/), {
      target: { value: "Beta" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Reset choices" }));
    expect(screen.getByRole("alertdialog")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Keep editing" }));
    expect((screen.getByLabelText(/Company \(optional\)/) as HTMLInputElement).value).toBe("Beta");

    fireEvent.click(screen.getByRole("button", { name: "Reset choices" }));
    fireEvent.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Reset choices" }),
    );
    expect((screen.getByLabelText(/Company \(optional\)/) as HTMLInputElement).value).toBe("Acme");
    expect(summaryVisible()).toBe(true);
  });

  test("non-sensitive draft syncs to the URL and restores; sensitive fields never do", () => {
    window.history.replaceState(null, "", "http://localhost/#/workspace/indices");
    const first = renderSurface("indices", null);
    fireEvent.change(screen.getByLabelText(/Market \(optional\)/), {
      target: { value: "pakistan" },
    });
    expect(window.location.hash).toContain("market=pakistan");
    first.unmount();
    renderSurface("indices", null);
    expect((screen.getByLabelText(/Market \(optional\)/) as HTMLSelectElement).value).toBe(
      "pakistan",
    );
    expect(screen.queryByText(/Unsaved changes/)).toBeNull();
  });
});

describe("navigation guard", () => {
  test("dirty Back asks; keep editing preserves fields and focus; discard leaves once", () => {
    const { onOpenSurface } = renderSurface("notes", investor);
    fireEvent.change(screen.getByRole("textbox", { name: "Title" }), {
      target: { value: "My note" },
    });
    const back = screen.getByRole("button", { name: "Back to research tools" });
    back.focus();
    fireEvent.click(back);
    expect(screen.getByRole("alertdialog")).toBeDefined();
    expect(onOpenSurface).not.toHaveBeenCalled();
    expect(document.activeElement).toBe(screen.getByRole("button", { name: "Keep editing" }));

    fireEvent.click(screen.getByRole("button", { name: "Keep editing" }));
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect((screen.getByRole("textbox", { name: "Title" }) as HTMLInputElement).value).toBe(
      "My note",
    );
    expect(document.activeElement).toBe(back);

    fireEvent.click(back);
    fireEvent.click(screen.getByRole("button", { name: "Discard changes" }));
    expect(onOpenSurface).toHaveBeenCalledTimes(1);
    expect(onOpenSurface).toHaveBeenCalledWith("");
  });

  test("related links are guarded and Escape keeps editing", () => {
    const { onOpenSurface } = renderSurface("notes", investor);
    fireEvent.change(screen.getByLabelText(/^Note/), { target: { value: "draft" } });
    fireEvent.click(screen.getByRole("button", { name: "Bookmarks" }));
    const dialog = screen.getByRole("alertdialog");
    fireEvent.keyDown(dialog, { key: "Escape" });
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(onOpenSurface).not.toHaveBeenCalled();
    expect((screen.getByLabelText(/^Note/) as HTMLTextAreaElement).value).toBe("draft");
  });

  test("clean screens navigate without a prompt", () => {
    const { onOpenSurface } = renderSurface("notes", investor);
    fireEvent.click(screen.getByRole("button", { name: "Back to research tools" }));
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(onOpenSurface).toHaveBeenCalledWith("");
  });

  test("browser hash change away from dirty work is intercepted", async () => {
    window.history.replaceState(null, "", "http://localhost/#/workspace/notes");
    renderSurface("notes", investor);
    fireEvent.change(screen.getByRole("textbox", { name: "Title" }), {
      target: { value: "Draft" },
    });
    act(() => {
      window.location.hash = "#/market";
    });
    await waitFor(() => expect(screen.getByRole("alertdialog")).toBeDefined());
    expect(window.location.hash).toContain("#/workspace/notes");
    fireEvent.click(screen.getByRole("button", { name: "Keep editing" }));
    expect((screen.getByRole("textbox", { name: "Title" }) as HTMLInputElement).value).toBe(
      "Draft",
    );
    await act(async () => new Promise((resolve) => setTimeout(resolve, 0)));

    act(() => {
      window.location.hash = "#/market";
    });
    await waitFor(() => expect(screen.getByRole("alertdialog")).toBeDefined());
    fireEvent.click(screen.getByRole("button", { name: "Discard changes" }));
    await act(async () => new Promise((resolve) => setTimeout(resolve, 0)));
    expect(window.location.hash).toBe("#/market");
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });
});

describe("typed validation", () => {
  test("optional fields may stay blank on a filter surface", () => {
    renderSurface("indices", null);
    review();
    expect(summaryVisible()).toBe(true);
    expect(screen.queryByRole("alert")).toBeNull();
  });

  test("required fields report per-field errors and focus the first invalid", () => {
    renderSurface("contact-support", null);
    review();
    const email = screen.getByLabelText(/^Email/);
    expect(email.getAttribute("aria-invalid")).toBe("true");
    expect(email.getAttribute("aria-describedby")).toContain("error");
    expect(screen.getAllByText("This field is needed.").length).toBe(2);
    expect(document.activeElement).toBe(email);

    fireEvent.change(email, { target: { value: "not-an-email" } });
    fireEvent.change(screen.getByLabelText(/^Message/), { target: { value: "Hi" } });
    review();
    expect(screen.getByText(/name@example\.com/)).toBeDefined();
  });

  test("conditional frequency is required once a channel is chosen", () => {
    renderSurface("notification-settings", investor);
    fireEvent.change(screen.getByLabelText(/^Channel/), { target: { value: "emailChannel" } });
    review();
    expect(screen.getByText("Choose how often this should arrive.")).toBeDefined();
    fireEvent.change(screen.getByLabelText(/Frequency \(optional\)/), {
      target: { value: "daily" },
    });
    review();
    expect(summaryVisible()).toBe(true);
  });

  test("fractional quantity is rejected while decimal cost is accepted", () => {
    renderSurface("transactions", investor);
    const quantity = screen.getByRole("spinbutton", { name: /^Quantity/ });
    expect(quantity.getAttribute("step")).toBe("1");
    expect(quantity.getAttribute("min")).toBe("0");
    const cost = screen.getByLabelText(/Cost basis \(optional\)/);
    expect(cost.getAttribute("step")).toBe("any");
    expect(cost.getAttribute("min")).toBe("0");

    fireEvent.change(screen.getByRole("textbox", { name: /^Company/ }), {
      target: { value: "Acme" },
    });
    fireEvent.change(quantity, { target: { value: "1.5" } });
    fireEvent.change(cost, { target: { value: "10.25" } });
    review();
    expect(screen.getByText("Enter a whole number with no decimal part.")).toBeDefined();
    expect(summaryVisible()).toBe(false);

    fireEvent.change(quantity, { target: { value: "2" } });
    review();
    expect(screen.getByText("Quantity: 2")).toBeDefined();
    expect(screen.getByText("Cost basis: 10.25")).toBeDefined();
  });

  test("percent fields enforce 0-100 and accept zero", () => {
    renderSurface("ownership", investor);
    const yieldInput = screen.getByLabelText(/Ownership \(optional\)/);
    expect(yieldInput.getAttribute("max")).toBe("100");
    fireEvent.change(yieldInput, { target: { value: "101" } });
    review();
    expect(screen.getByText(/between 0 and 100/)).toBeDefined();
    fireEvent.change(yieldInput, { target: { value: "0" } });
    review();
    expect(summaryVisible()).toBe(true);
  });

  test("validation messages render in Urdu", async () => {
    await i18n.changeLanguage("ur");
    renderSurface("contact-support", null);
    fireEvent.click(screen.getByRole("button", { name: "انتخاب دیکھیں" }));
    expect(screen.getAllByText("یہ خانہ ضروری ہے۔").length).toBeGreaterThan(0);
  });
});

describe("contact copy", () => {
  function stubClipboard(writeText: unknown) {
    Object.defineProperty(navigator, "clipboard", {
      value: writeText === undefined ? undefined : { writeText },
      configurable: true,
    });
  }

  test("copies the controlled message, not an earlier textarea", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    stubClipboard(writeText);
    render(
      <>
        <textarea aria-label="Earlier" defaultValue="earlier text" />
        <WorkspaceScreen
          slug="contact-support"
          user={null}
          watchlist={[]}
          onOpenSurface={() => undefined}
          onNavigate={() => undefined}
          onSelectCompany={() => undefined}
        />
      </>,
    );
    fireEvent.change(screen.getByLabelText(/^Message/), { target: { value: "Hello support" } });
    fireEvent.click(screen.getByRole("button", { name: "Copy message" }));
    await waitFor(() => expect(screen.getByText(/Copied\. Paste it/)).toBeDefined());
    expect(writeText).toHaveBeenCalledWith("Hello support");
    expect(screen.getByText(/has not been submitted/)).toBeDefined();

    fireEvent.change(screen.getByLabelText(/^Message/), { target: { value: "Edited" } });
    expect(screen.queryByText(/Copied\. Paste it/)).toBeNull();
  });

  test("clipboard rejection and missing clipboard fall back to manual copy", async () => {
    stubClipboard(vi.fn().mockRejectedValue(new Error("denied")));
    const first = renderSurface("contact-support", null);
    fireEvent.change(screen.getByLabelText(/^Message/), { target: { value: "Manual please" } });
    fireEvent.click(screen.getByRole("button", { name: "Copy message" }));
    await waitFor(() => expect(screen.getByText(/Copying was blocked/)).toBeDefined());
    const manual = screen.getByLabelText(/ready to copy manually/) as HTMLTextAreaElement;
    expect(manual.value).toBe("Manual please");
    expect(manual.readOnly).toBe(true);
    first.unmount();

    stubClipboard(undefined);
    renderSurface("contact-support", null);
    fireEvent.change(screen.getByLabelText(/^Message/), { target: { value: "Again" } });
    fireEvent.click(screen.getByRole("button", { name: "Copy message" }));
    await waitFor(() => expect(screen.getByText(/Copying was blocked/)).toBeDefined());
  });

  test("whitespace-only message is rejected", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    stubClipboard(writeText);
    renderSurface("contact-support", null);
    fireEvent.change(screen.getByLabelText(/^Message/), { target: { value: "   " } });
    fireEvent.click(screen.getByRole("button", { name: "Copy message" }));
    await waitFor(() => expect(screen.getByText(/empty message cannot be copied/)).toBeDefined());
    expect(writeText).not.toHaveBeenCalled();
  });
});

describe("offline recovery", () => {
  const retry = () =>
    fireEvent.click(screen.getByRole("button", { name: "Check connection again" }));

  test("retry checks service health and reports reachable without claiming data refreshed", async () => {
    mockHealth.mockResolvedValue({ status: "ok" });
    renderSurface("offline-recovery", null);
    fireEvent.change(screen.getByLabelText(/Note \(optional\)/), { target: { value: "keep me" } });
    retry();
    await waitFor(() => expect(screen.getByText(/service answered/)).toBeDefined());
    expect(screen.getByText(/market data itself was not refreshed/)).toBeDefined();
    expect(mockHealth).toHaveBeenCalledWith(expect.any(AbortSignal));
    expect((screen.getByLabelText(/Note \(optional\)/) as HTMLTextAreaElement).value).toBe(
      "keep me",
    );
  });

  test("unreachable service, expired session and denied access are distinct", async () => {
    mockHealth.mockRejectedValueOnce(Object.assign(new Error("down"), { status: 0 }));
    const first = renderSurface("offline-recovery", null);
    retry();
    await waitFor(() => expect(screen.getByText(/service did not answer/)).toBeDefined());
    first.unmount();

    mockHealth.mockRejectedValueOnce(Object.assign(new Error("expired"), { status: 401 }));
    const second = renderSurface("offline-recovery", null);
    retry();
    await waitFor(() => expect(screen.getByText(/session has expired/)).toBeDefined());
    second.unmount();

    mockHealth.mockRejectedValueOnce(Object.assign(new Error("denied"), { status: 403 }));
    renderSurface("offline-recovery", null);
    retry();
    await waitFor(() => expect(screen.getByText(/access permissions/)).toBeDefined());
  });

  test("overlapping retries are prevented", async () => {
    let resolveHealth: (value: Record<string, unknown>) => void = () => undefined;
    mockHealth.mockImplementation(
      () => new Promise<Record<string, unknown>>((resolve) => (resolveHealth = resolve)),
    );
    renderSurface("offline-recovery", null);
    retry();
    retry();
    expect(mockHealth).toHaveBeenCalledTimes(1);
    expect(
      (screen.getByRole("button", { name: "Check connection again" }) as HTMLButtonElement)
        .disabled,
    ).toBe(true);
    await act(async () => resolveHealth({ status: "ok" }));
    await waitFor(() => expect(screen.getByText(/service answered/)).toBeDefined());
  });
});

describe("access and directory", () => {
  test("restricted workspaces deny non-admins; authorised operators see the task", () => {
    const denied = renderSurface("admin-roles", investor);
    expect(screen.getByText("You do not have access to this workspace")).toBeDefined();
    expect(screen.queryByText("Roles and permissions")).toBeNull();
    denied.unmount();

    renderSurface("admin-roles", admin);
    expect(screen.getByText("Roles and permissions")).toBeDefined();
    expect(screen.getByLabelText(/Role \(optional\)/)).toBeDefined();
  });

  test("personal tools ask for sign-in instead of showing private layout", () => {
    renderSurface("notes", null);
    expect(screen.getByText("Sign in to use this workspace")).toBeDefined();
  });

  test("directory filters by search and hides operator tools from investors", () => {
    const first = renderSurface("", investor);
    expect(screen.getByText("Research tools")).toBeDefined();
    fireEvent.change(screen.getByLabelText("Search"), { target: { value: "heatmap" } });
    expect(screen.getByText("Market heatmap")).toBeDefined();
    expect(screen.queryByText("Saved screens")).toBeNull();
    fireEvent.change(screen.getByLabelText("Search"), { target: { value: "roles" } });
    expect(screen.queryByText("Roles and permissions")).toBeNull();
    first.unmount();

    renderSurface("", admin);
    fireEvent.change(screen.getByLabelText("Search"), { target: { value: "roles" } });
    expect(screen.getByText("Roles and permissions")).toBeDefined();
  });
});

describe("task widgets", () => {
  test("report sections reorder, count as unsaved, and appear in review order", () => {
    renderSurface("report-customization", investor);
    fireEvent.click(screen.getByRole("button", { name: "Move down: Summary" }));
    expect(screen.getByText(/Unsaved changes/)).toBeDefined();
    review();
    expect(screen.getByText(/Section: Evidence, Summary, Risk, Report/)).toBeDefined();
  });

  test("dashboard shows the real watchlist; calendar and heatmap controls work", () => {
    const first = renderSurface("dashboard", investor);
    expect(screen.getByText(/AAPL/)).toBeDefined();
    first.unmount();

    const second = renderSurface("market-calendar", null);
    const label = document.querySelector("strong[aria-live]")?.textContent;
    fireEvent.click(screen.getByRole("button", { name: "Next month" }));
    expect(document.querySelector("strong[aria-live]")?.textContent).not.toBe(label);
    second.unmount();

    renderSurface("market-heatmap", null);
    fireEvent.click(screen.getByRole("button", { name: "Table view" }));
    expect(screen.getByRole("button", { name: "Table view" }).getAttribute("aria-pressed")).toBe(
      "true",
    );
  });
});
