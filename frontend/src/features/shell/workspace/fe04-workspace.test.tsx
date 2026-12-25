import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { en } from "@siftly/i18n";
import { getHealth, type UserProfile } from "../../../api/client";
import { WorkspaceScreen } from "./WorkspaceScreen";
import { WORKSPACE_SURFACES, type WorkspaceSurface } from "./surfaces";
import { fieldSchema, isRequired, visibleFields } from "./fieldSchema";

vi.mock("../../../api/client", () => ({
  getHealth: vi.fn(),
}));

/** FE-04 per-ID behavioral cases for the 105 WORK workspace surfaces.
 * Primary: perform the surface's own task locally (its fields, rule
 * editor, columns or widget), review, and assert the exact entered
 * criteria plus honest unavailable/gated wording — never a fake
 * result. Recovery: restricted surfaces prove denial/sign-in with a
 * safe exit; public surfaces prove the dirty-navigation guard keeps
 * the entered value. Fixtures are synthetic test inputs only. */

const i18n = initI18n();
const mockHealth = vi.mocked(getHealth);
const admin = { id: "1", name: "Admin User", email: "a@example.com", role: "Admin" } as UserProfile;
const investor = {
  id: "2",
  name: "Test User",
  email: "u@example.com",
  role: "User",
} as UserProfile;

const GATED = new Set([
  "send",
  "save",
  "create",
  "download",
  "invite",
  "connect",
  "ask",
  "calculate",
  "restore",
  "compare",
]);
const RESULTS_KINDS = new Set([
  "feed",
  "table",
  "market",
  "screener",
  "compare",
  "chart",
  "detail",
  "exposure",
  "portfolio",
  "personal",
  "admin",
  "dev",
  "commercial",
  "report",
]);

function renderSurface(surface: WorkspaceSurface, user: UserProfile | null) {
  const onOpenSurface = vi.fn();
  const onNavigate = vi.fn();
  const onSelectCompany = vi.fn();
  const result = render(
    <WorkspaceScreen
      slug={surface.slug}
      user={user}
      watchlist={["AAPL"]}
      onOpenSurface={onOpenSurface}
      onNavigate={onNavigate}
      onSelectCompany={onSelectCompany}
    />,
  );
  return { ...result, onOpenSurface, onNavigate, onSelectCompany };
}

function authorizedUser(surface: WorkspaceSurface): UserProfile | null {
  return surface.access === "admin" ? admin : surface.access === "user" ? investor : null;
}

/** A valid, surface-specific value for one field, and how the review
 * summary must display it. */
function valueFor(surface: WorkspaceSurface, field: string): { input: string; shown: string } {
  const schema = fieldSchema(field);
  const label = en.workspace.fields[field as keyof typeof en.workspace.fields];
  switch (schema.kind) {
    case "select": {
      const option = (schema.options ?? [])[(schema.options ?? []).length - 1];
      const shown = en.workspace.options[option as keyof typeof en.workspace.options];
      return { input: option, shown: `${label}: ${shown}` };
    }
    case "date": {
      const input = field === "expiry" ? "2099-01-01" : "2026-03-04";
      return { input, shown: `${label}: ${input}` };
    }
    case "email":
      return { input: "person@example.com", shown: `${label}: person@example.com` };
    case "percent":
      return { input: "12.5", shown: `${label}: 12.5` };
    case "quantity":
      return { input: "3", shown: `${label}: 3` };
    case "currency":
      return { input: "10.25", shown: `${label}: 10.25` };
    case "decimal":
      return { input: "-2.5", shown: `${label}: -2.5` };
    default: {
      const input = `Acme ${surface.slug}`;
      return { input, shown: `${label}: ${input}` };
    }
  }
}

function fillField(container: HTMLElement, surface: WorkspaceSurface, field: string): string {
  const { input, shown } = valueFor(surface, field);
  const element = container.querySelector(`[data-field="${field}"]`);
  expect(element, `${surface.id} field ${field}`).not.toBeNull();
  fireEvent.change(element as HTMLElement, { target: { value: input } });
  return shown;
}

beforeEach(async () => {
  mockHealth.mockReset();
  mockHealth.mockResolvedValue({ status: "ok" });
  window.history.replaceState(null, "", "http://localhost/");
  await i18n.changeLanguage("en");
});

afterEach(() => {
  vi.restoreAllMocks();
  window.history.replaceState(null, "", "http://localhost/");
});

describe("FE-04 workspace surfaces", () => {
  for (const surface of WORKSPACE_SURFACES) {
    test(`fe04.${surface.id}.primary reviews its own entered criteria honestly`, async () => {
      const { container, onSelectCompany } = renderSurface(surface, authorizedUser(surface));
      const expectedLines: string[] = [];

      // Task-specific widget interaction where the surface has one.
      if (surface.slug === "dashboard") {
        fireEvent.click(screen.getByRole("button", { name: /AAPL/ }));
        expect(onSelectCompany).toHaveBeenCalledWith("AAPL");
      } else if (surface.slug === "market-calendar") {
        const before = container.querySelector("strong[aria-live]")?.textContent;
        fireEvent.click(screen.getByRole("button", { name: "Next month" }));
        expect(container.querySelector("strong[aria-live]")?.textContent).not.toBe(before);
      } else if (surface.slug === "market-heatmap" || surface.slug === "price-volume") {
        expect(
          screen.getByRole("button", { name: "Table view" }).getAttribute("aria-pressed"),
        ).toBe("true");
        fireEvent.click(screen.getByRole("button", { name: "Map view" }));
        expect(screen.getByRole("button", { name: "Map view" }).getAttribute("aria-pressed")).toBe(
          "true",
        );
      } else if (surface.slug === "exposure-map") {
        fireEvent.click(screen.getByRole("button", { name: "Graph view" }));
        expect(
          screen.getByRole("button", { name: "Graph view" }).getAttribute("aria-pressed"),
        ).toBe("true");
      } else if (surface.slug === "movers") {
        expect(screen.getByRole("button", { name: "Gainers" }).getAttribute("aria-pressed")).toBe(
          "true",
        );
        fireEvent.click(screen.getByRole("button", { name: "Losers" }));
        expect(screen.getByRole("button", { name: "Losers" }).getAttribute("aria-pressed")).toBe(
          "true",
        );
      } else if (surface.slug === "document-viewer") {
        fireEvent.click(screen.getByRole("button", { name: "Next page" }));
        fireEvent.click(screen.getByRole("button", { name: "Zoom in" }));
        expect(screen.getByText(/Page 2 · 125%/)).toBeDefined();
      } else if (surface.slug === "report-customization" || surface.slug === "report-builder") {
        fireEvent.click(screen.getByRole("button", { name: "Move down: Summary" }));
        expectedLines.push("Section: Evidence, Summary, Risk, Report");
      } else if (surface.slug === "offline-recovery") {
        fireEvent.click(screen.getByRole("button", { name: "Check connection again" }));
        await waitFor(() => expect(screen.getByText(/service answered/)).toBeDefined());
        expect(mockHealth).toHaveBeenCalledWith(expect.any(AbortSignal));
      }

      // Fill every required field plus the first visible field, so the
      // review must echo this surface's own criteria.
      const fields = visibleFields(surface);
      const toFill = [
        ...new Set([
          ...fields.filter((f) => isRequired(surface, f)),
          fields[0],
          // Conditional requirement: a channel/event needs a frequency.
          ...(fields.includes("frequency") ? ["frequency"] : []),
        ]),
      ].filter(Boolean) as string[];
      for (const field of toFill) expectedLines.push(fillField(container, surface, field));

      if (surface.kind === "screener") {
        fireEvent.change(screen.getByLabelText("Rule 1 Value"), { target: { value: "7.5" } });
        expectedLines.push("Revenue growth greater than (>) 7.5 %");
      }

      // Column choice is part of the reviewed criteria on result-like
      // surfaces: drop the last column and prove it leaves the summary.
      let expectedColumns: string | null = null;
      if (RESULTS_KINDS.has(surface.kind) && surface.columns.length > 1) {
        const boxes = container.querySelectorAll<HTMLInputElement>("[data-column-checkbox]");
        fireEvent.click(boxes[boxes.length - 1]);
        const kept = surface.columns
          .slice(0, -1)
          .map((c) => en.workspace.fields[c as keyof typeof en.workspace.fields]);
        expectedColumns = `${en.workspace.columnsToShow}: ${kept.join(", ")}`;
      }

      fireEvent.click(screen.getByRole("button", { name: "Review choices" }));

      expect(screen.queryByRole("alert")).toBeNull();
      expect(screen.getByText(/Nothing was sent, saved or screened/)).toBeDefined();
      for (const line of expectedLines) {
        expect(screen.getByText(line), `${surface.id} review line`).toBeDefined();
      }
      if (expectedColumns) expect(screen.getByText(expectedColumns)).toBeDefined();
      // Honest unavailable state, never zero results or fake success.
      expect(container.textContent).toMatch(
        /not connected yet|not a zero-result|needs the connected service/,
      );
      expect(container.textContent).not.toMatch(/\b0 results\b|successfully (saved|sent)/i);
      if (GATED.has(surface.primary)) {
        const action = en.workspace.fields[surface.primary as keyof typeof en.workspace.fields];
        expect(screen.getByText(new RegExp(`${action} needs the connected service`))).toBeDefined();
      }
      // Editing after review makes the summary stale on every surface.
      if (toFill.length > 0) {
        const field = toFill[0];
        const element = container.querySelector(`[data-field="${field}"]`) as HTMLElement;
        const schema = fieldSchema(field);
        fireEvent.change(element, {
          target: { value: schema.kind === "select" ? "" : "changed value" },
        });
        expect(screen.queryByText(/Nothing was sent, saved or screened/)).toBeNull();
        expect(screen.getByText(/Unsaved changes/)).toBeDefined();
      }
    });
  }

  for (const surface of WORKSPACE_SURFACES) {
    test(`fe04.${surface.id}.recovery restriction or dirty guard protects the task`, () => {
      if (surface.access === "admin") {
        const { container, onOpenSurface } = renderSurface(surface, investor);
        expect(screen.getByText("You do not have access to this workspace")).toBeDefined();
        // The restricted layout itself never renders for a non-admin.
        expect(container.querySelector("[data-surface]")).toBeNull();
        expect(screen.queryByRole("button", { name: "Review choices" })).toBeNull();
        fireEvent.click(screen.getByRole("button", { name: "Back to research tools" }));
        expect(onOpenSurface).toHaveBeenCalledWith("");
        return;
      }
      if (surface.access === "user") {
        const { container, onNavigate } = renderSurface(surface, null);
        expect(screen.getByText("Sign in to use this workspace")).toBeDefined();
        expect(container.querySelector("[data-surface]")).toBeNull();
        fireEvent.click(screen.getByRole("button", { name: en.workspace.signIn }));
        expect(onNavigate).toHaveBeenCalledWith("login");
        return;
      }
      // Public surface: dirty work cannot be lost silently.
      const { container, onOpenSurface } = renderSurface(surface, null);
      const fields = visibleFields(surface);
      const field = fields[0];
      const { input } = valueFor(surface, field);
      fireEvent.change(container.querySelector(`[data-field="${field}"]`) as HTMLElement, {
        target: { value: input },
      });
      fireEvent.click(screen.getByRole("button", { name: "Back to research tools" }));
      expect(screen.getByRole("alertdialog")).toBeDefined();
      expect(onOpenSurface).not.toHaveBeenCalled();
      fireEvent.click(screen.getByRole("button", { name: "Keep editing" }));
      expect(screen.queryByRole("alertdialog")).toBeNull();
      expect((container.querySelector(`[data-field="${field}"]`) as HTMLInputElement).value).toBe(
        input,
      );
    });
  }
});
