import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { initI18n } from "@siftly/shared";
import type { UserProfile } from "../../../api/client";
import { WorkspaceScreen } from "./WorkspaceScreen";
import { WORKSPACE_SURFACES } from "./surfaces";

initI18n();

const admin = { id: "1", name: "Admin User", email: "a@example.com", role: "Admin" } as UserProfile;
const investor = {
  id: "2",
  name: "Test User",
  email: "u@example.com",
  role: "User",
} as UserProfile;

function renderSurface(slug: string, user: UserProfile | null = admin) {
  return render(
    <WorkspaceScreen
      slug={slug}
      user={user}
      watchlist={["AAPL"]}
      onOpenSurface={() => undefined}
      onNavigate={() => undefined}
      onSelectCompany={() => undefined}
    />,
  );
}

describe("FE-03 workspace manifest", () => {
  test("covers exactly the 105 missing, partial and replacement surfaces", () => {
    expect(WORKSPACE_SURFACES).toHaveLength(105);
    expect(new Set(WORKSPACE_SURFACES.map((s) => s.id)).size).toBe(105);
    expect(new Set(WORKSPACE_SURFACES.map((s) => s.slug)).size).toBe(105);
    for (const surface of WORKSPACE_SURFACES) {
      expect(surface.fields.length).toBeGreaterThan(0);
      expect(surface.columns.length).toBeGreaterThan(0);
    }
  });

  test("every surface renders a distinct task layout with honest unavailable state", () => {
    const signatures = new Set<string>();
    for (const surface of WORKSPACE_SURFACES) {
      const { container, unmount } = renderSurface(surface.slug);
      const heading = container.querySelector("h1")?.textContent ?? "";
      expect(heading.length).toBeGreaterThan(2);
      expect(container.textContent).toContain("This service is not connected yet");
      expect(container.querySelector("table")).not.toBeNull();
      expect(container.querySelectorAll("input, textarea, select").length).toBeGreaterThan(0);
      const gated = [...container.querySelectorAll("button")].filter((b) => b.disabled);
      expect(gated.length).toBeGreaterThan(0);
      signatures.add(
        `${heading}|${surface.fields.join(",")}|${surface.columns.join(",")}|${surface.kind}`,
      );
      unmount();
    }
    // Distinct headings/controls: no label-swap duplicates.
    expect(signatures.size).toBe(105);
  });

  test("restricted workspaces deny non-admin users without rendering the layout", () => {
    renderSurface("admin-roles", investor);
    expect(screen.getByText("You do not have access to this workspace")).toBeDefined();
    expect(screen.queryByText("Roles and permissions")).toBeNull();
  });

  test("personal tools ask for sign-in instead of showing private layout", () => {
    renderSurface("notes", null);
    expect(screen.getByText("Sign in to use this workspace")).toBeDefined();
  });

  test("directory lists tools and filters by search", () => {
    renderSurface("");
    expect(screen.getByText("Research tools")).toBeDefined();
    fireEvent.change(screen.getByLabelText("Search"), { target: { value: "heatmap" } });
    expect(screen.getByText("Market heatmap")).toBeDefined();
    expect(screen.queryByText("Saved screens")).toBeNull();
  });

  test("screener rules can be added and removed", () => {
    renderSurface("advanced-screener", investor);
    const before = screen.getAllByText(/Rule \d/).length;
    fireEvent.click(screen.getByRole("button", { name: "Add rule" }));
    expect(screen.getAllByText(/Rule \d/).length).toBe(before + 1);
  });

  test("invalid screener range is rejected with a plain message", () => {
    renderSurface("screener", investor);
    fireEvent.change(screen.getByLabelText("Minimum"), { target: { value: "10" } });
    fireEvent.change(screen.getByLabelText("Maximum"), { target: { value: "2" } });
    expect(screen.getByRole("alert").textContent).toContain("Minimum must not be greater");
  });

  test("report sections reorder locally and stay labelled unsaved", () => {
    renderSurface("report-customization", investor);
    const items = () => [...document.querySelectorAll("ol li span")].map((el) => el.textContent);
    const before = items();
    fireEvent.click(screen.getAllByRole("button", { name: "Move down" })[0]);
    expect(items()).not.toEqual(before);
    expect(screen.getByText(/Unsaved changes/)).toBeDefined();
  });

  test("calendar month navigation works without inventing events", () => {
    renderSurface("market-calendar", null);
    const label = document.querySelector("strong[aria-live]")?.textContent;
    fireEvent.click(screen.getByRole("button", { name: "Next month" }));
    expect(document.querySelector("strong[aria-live]")?.textContent).not.toBe(label);
  });

  test("heatmap switches between map and table views", () => {
    renderSurface("market-heatmap", null);
    fireEvent.click(screen.getByRole("button", { name: "Table view" }));
    expect(screen.getByRole("button", { name: "Table view" }).getAttribute("aria-pressed")).toBe(
      "true",
    );
  });

  test("dashboard shows the real watchlist and working search entry", () => {
    renderSurface("dashboard", investor);
    expect(screen.getByText(/AAPL/)).toBeDefined();
    expect(screen.getAllByRole("button", { name: "Search companies" }).length).toBeGreaterThan(0);
  });

  test("offline recovery reports connection state and offers retry", () => {
    renderSurface("offline-recovery", null);
    expect(screen.getByRole("button", { name: "Check connection again" })).toBeDefined();
  });

  test("form validation blocks empty required fields", () => {
    renderSurface("contact-support", null);
    fireEvent.click(screen.getByRole("button", { name: "Apply" }));
    expect(screen.getByRole("alert").textContent).toContain("This field is needed");
  });
});
