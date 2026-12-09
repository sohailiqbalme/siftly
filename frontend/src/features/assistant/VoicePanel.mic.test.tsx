import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import type { Company } from "../../api/apiClient";
import "../../i18n";
import { VoicePanel } from "./VoicePanel";

const testCompany: Company = {
  company_id: "test-company-1",
  name: "TEST Company",
  sector: "TEST sector",
  market_code: "TEST",
  fiscal_year_end_month: 12,
  contract_version: "1.0.0",
};

describe("VoicePanel microphone rejection", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  test("shows the not-available recording message when getUserMedia rejects", async () => {
    vi.stubGlobal("MediaRecorder", class {});
    const getUserMedia = vi.fn().mockRejectedValue(new Error("Permission denied"));
    Object.defineProperty(window.navigator, "mediaDevices", {
      value: { getUserMedia },
      configurable: true,
    });
    const fetchMock = vi.spyOn(globalThis, "fetch");
    render(<VoicePanel company={testCompany} onBack={() => undefined} />);

    const recordButton = screen.getByRole("button", { name: /Record question/ });
    expect(recordButton).toHaveProperty("disabled", false);
    fireEvent.click(recordButton);

    expect(getUserMedia).toHaveBeenCalledWith({ audio: true });
    expect(
      await screen.findByText("Voice recording is not available in this browser."),
    ).toBeDefined();
    expect(screen.getByRole("alert")).toBeDefined();
    // Recording never started, so nothing was sent to the assistant.
    expect(screen.queryByText("Recording…")).toBeNull();
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
