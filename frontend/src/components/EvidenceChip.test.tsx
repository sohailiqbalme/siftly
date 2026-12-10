import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, test, vi } from "vitest";
import "../i18n";
import { EvidenceChip } from "./EvidenceChip";

describe("EvidenceChip", () => {
  test("renders a plain span, not a button, when no opener is supplied", () => {
    render(<EvidenceChip source="SEC EDGAR" filedDate="2025-11-03" />);
    expect(screen.getByText("SEC EDGAR · filed 2025-11-03")).toBeDefined();
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.getByText("SEC EDGAR · filed 2025-11-03").tagName).toBe("SPAN");
  });

  test("renders a button naming the figure when an opener is supplied", () => {
    const onOpen = vi.fn();
    render(
      <EvidenceChip
        source="SEC EDGAR"
        filedDate="2025-11-03"
        onOpen={onOpen}
        figureName="P/E"
      />,
    );
    const chip = screen.getByRole("button", { name: "P/E: SEC EDGAR · filed 2025-11-03" });
    fireEvent.click(chip);
    expect(onOpen).toHaveBeenCalledTimes(1);
  });

  test("renders a button named by the source alone when no figure name is given", () => {
    const onOpen = vi.fn();
    render(<EvidenceChip source="SEC EDGAR" filedDate={null} onOpen={onOpen} />);
    expect(screen.getByRole("button", { name: "SEC EDGAR" })).toBeDefined();
  });
});
