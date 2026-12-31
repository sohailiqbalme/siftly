import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { EvidenceDrawer, type EvidenceTraceDetail } from "./EvidenceDrawer";

const i18n = initI18n();

const DETAIL: EvidenceTraceDetail = {
  title: "Net margin",
  plainMeaning: "Profit left from each unit of sales.",
  valueText: "12.0%",
  unitText: "%",
  statusLabel: "System-calculated value",
  periodEnd: "2024-09-30",
  filingDate: "2024-11-01",
  source: "SEC EDGAR",
  publisher: "SEC EDGAR",
  filingOrField: "10-K, Consolidated Statements of Operations",
  exactLocation: "Consolidated Statements of Operations, Net income",
  sourceUrl: "https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/doc.htm",
  formula: "net income / revenue",
  substitution: "120 / 1000",
  transformations: "None; reported lines only.",
  inputs: { net_income: "120", revenue: "1000" },
};

afterEach(async () => {
  await i18n.changeLanguage("en");
});

describe("EvidenceDrawer source panel", () => {
  test("shows the complete panel: meaning, publisher, dates, period, units, location, formula, substitution, transformations, result, rounding, assumptions, applicability, freshness, limits", () => {
    render(<EvidenceDrawer detail={DETAIL} onClose={() => undefined} />);
    for (const text of [
      "What this means",
      "Profit left from each unit of sales.",
      "Publisher",
      "Exact location in the document",
      "Consolidated Statements of Operations, Net income",
      "Observation period",
      "Unit",
      "How fresh this is",
      "Formula",
      "net income / revenue",
      "120 / 1000",
      "Transformations applied",
      "Result",
      "Rounding",
      "Assumptions",
      "Where this applies",
      "Limitations",
    ]) {
      expect(screen.getAllByText(text).length, text).toBeGreaterThan(0);
    }
    const link = screen.getByRole("link");
    expect(link.getAttribute("href")).toContain("sec.gov/Archives");
    expect(document.body.textContent).not.toMatch(/MET-\d{3}|RULE-\d{3}|FR-\d/);
  });

  test("missing fields read as not available, never blank or guessed", () => {
    render(
      <EvidenceDrawer
        detail={{ title: "Figure", source: "", filingOrField: "" }}
        onClose={() => undefined}
      />,
    );
    expect(screen.getAllByText("Not available").length).toBeGreaterThan(3);
  });

  test("keyboard: Escape closes, focus starts inside the dialog", () => {
    const onClose = vi.fn();
    render(<EvidenceDrawer detail={DETAIL} onClose={onClose} />);
    const dialog = screen.getByRole("dialog");
    expect(dialog.contains(document.activeElement)).toBe(true);
    fireEvent.keyDown(document, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  test("unsafe deep link falls back to the canonical document with a note", () => {
    render(
      <EvidenceDrawer
        detail={{
          ...DETAIL,
          sourceUrl: "https://evil.example/doc.htm?token=secret",
          fallbackUrl:
            "https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/0000320193-24-000123-index.html",
          linkLabel: "access_restricted",
        }}
        onClose={() => undefined}
      />,
    );
    const link = screen.getByRole("link");
    expect(link.getAttribute("href")).toContain("-index.html");
    expect(link.getAttribute("href")).not.toContain("token");
    expect(screen.getByText(/Access to the direct document is restricted/)).toBeDefined();
  });

  test("announces figure, value and source politely on open and after loading", () => {
    const { rerender } = render(
      <EvidenceDrawer detail={{ ...DETAIL, loading: true }} onClose={() => undefined} />,
    );
    const region = screen.getByTestId("evidence-announcement");
    expect(region.getAttribute("aria-live")).toBe("polite");
    expect(region.getAttribute("aria-atomic")).toBe("true");
    expect(region.textContent).toContain("Loading evidence");
    rerender(<EvidenceDrawer detail={DETAIL} onClose={() => undefined} />);
    expect(screen.getByTestId("evidence-announcement").textContent).toContain(
      "Evidence for Net margin: 12.0% from SEC EDGAR.",
    );
  });

  test("Urdu panel is right-to-left with localised labels", async () => {
    await i18n.changeLanguage("ur");
    render(<EvidenceDrawer detail={DETAIL} onClose={() => undefined} />);
    const dialog = screen.getByRole("dialog");
    expect(dialog.getAttribute("dir")).toBe("rtl");
    expect(screen.getByText("ناشر")).toBeDefined();
    expect(screen.getByText("اس کا مطلب")).toBeDefined();
  });
});
