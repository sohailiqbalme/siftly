import axe from "axe-core";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import type { Company } from "../../api/apiClient";
import "../../i18n";
import i18n from "../../i18n";
import { VoicePanel } from "./VoicePanel";

const testCompany: Company = {
  company_id: "test-company-1",
  name: "TEST Company",
  sector: "TEST sector",
  market_code: "TEST",
  fiscal_year_end_month: 12,
  contract_version: "1.0.0",
};

class MockMediaRecorder {
  static isTypeSupported = () => true;
  ondataavailable: ((event: BlobEvent) => void) | null = null;
  onstop: (() => void) | null = null;
  state = "inactive";
  mimeType = "audio/webm";

  start() {
    this.state = "recording";
  }

  stop() {
    this.state = "inactive";
    this.onstop?.();
  }
}

async function runAxe() {
  // jsdom cannot compute rendered colours, so colour contrast is checked
  // in a real browser, not here.
  const results = await axe.run(document.body, {
    rules: { "color-contrast": { enabled: false } },
  });
  expect(results.violations).toEqual([]);
}

describe("VoicePanel axe smoke test", () => {
  afterEach(async () => {
    cleanup();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    await i18n.changeLanguage("en");
  });

  // axe.run takes several seconds; the default 5s test timeout flakes under
  // load, so allow 15s. The assertions are unchanged.
  test("voice panel with recording unavailable has no axe violations", async () => {
    render(<VoicePanel company={testCompany} onBack={() => undefined} />);
    expect(screen.getByText("Voice recording is not available in this browser.")).toBeDefined();
    await runAxe();
  }, 15000);

  test("voice panel while recording has no axe violations", async () => {
    vi.stubGlobal("MediaRecorder", MockMediaRecorder);
    Object.defineProperty(window.navigator, "mediaDevices", {
      value: { getUserMedia: vi.fn().mockResolvedValue({ getTracks: () => [] }) },
      configurable: true,
    });
    render(<VoicePanel company={testCompany} onBack={() => undefined} />);
    fireEvent.click(screen.getByRole("button", { name: /Record question/ }));
    expect(await screen.findByText("Recording…")).toBeDefined();
    await runAxe();
  }, 15000);
});
