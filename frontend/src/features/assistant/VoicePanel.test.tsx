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

const testEvidence = {
  source: "TEST filing",
  filing_or_field: "TEST-10K",
  formula: "Gross profit / Revenue",
  inputs: { revenue: "1000" },
  timestamp: "2026-12-09T00:00:00Z",
  version: "1.0.0",
  result: "0.400000",
  output_label: "system_calculated",
  contract_version: "1.0.0",
};

const explanation = {
  answer_text: "TEST spoken answer with no numbers.",
  mode: "deterministic_fallback",
  language: "en",
  claims: [{ claim_text: "TEST claim.", supported: true, reason: "" }],
  cited_evidence: [testEvidence],
  generated_at: "2026-12-09T00:00:00Z",
  notice_key: "app.educationalNotice",
  contract_version: "1.0.0",
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status });
}

class MockMediaRecorder {
  static isTypeSupported = () => true;
  ondataavailable: ((event: BlobEvent) => void) | null = null;
  onstop: (() => void) | null = null;
  state = "inactive";
  mimeType = "audio/webm";

  start() {
    this.state = "recording";
    this.ondataavailable?.({ data: new Blob(["TEST audio"], { type: "audio/webm" }) } as BlobEvent);
  }

  stop() {
    this.state = "inactive";
    this.onstop?.();
  }
}

class MockFileReader {
  result: string | null = null;
  onloadend: (() => void) | null = null;
  onerror: (() => void) | null = null;

  readAsDataURL() {
    this.result = "data:audio/webm;base64,QUJD";
    queueMicrotask(() => this.onloadend?.());
  }
}

function installVoiceMocks(voiceStatus = 200) {
  vi.stubGlobal("MediaRecorder", MockMediaRecorder);
  vi.stubGlobal("FileReader", MockFileReader);
  Object.defineProperty(window.navigator, "mediaDevices", {
    value: { getUserMedia: vi.fn().mockResolvedValue({ getTracks: () => [{ stop: vi.fn() }] }) },
    configurable: true,
  });
  return vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
    const url = String(input);
    if (url.endsWith("/voice")) {
      if (voiceStatus !== 200) {
        return Promise.resolve(
          jsonResponse({ error: "not_found", message: "Company not found." }, voiceStatus),
        );
      }
      return Promise.resolve(
        jsonResponse({
          answer: explanation,
          history_id: "h-1",
          input_method: "spoken",
          speak_text: "TEST speak text.",
          audio_base64: null,
          contract_version: "1.0.0",
        }),
      );
    }
    if (url.includes("/assistant/history/h-1")) {
      return Promise.resolve(
        jsonResponse({
          id: "h-1",
          user_id: "u-1",
          company_id: "test-company-1",
          question: "TEST transcript of the spoken question",
          input_method: "spoken",
          language: "en",
          answer: explanation,
          created_at: "2026-12-09T00:00:00Z",
          contract_version: "1.0.0",
        }),
      );
    }
    return Promise.resolve(jsonResponse({ error: "not_found", message: "Not found." }, 404));
  });
}

describe("VoicePanel", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  test("shows recording as unavailable when the browser has no MediaRecorder", () => {
    render(<VoicePanel company={testCompany} onBack={() => undefined} />);
    expect(screen.getByText("Voice recording is not available in this browser.")).toBeDefined();
    expect(screen.getByRole("button", { name: /Record question/ })).toHaveProperty(
      "disabled",
      true,
    );
  });

  test("records, sends audio, shows the verified answer, transcript and speak text", async () => {
    const fetchMock = installVoiceMocks();
    render(<VoicePanel company={testCompany} onBack={() => undefined} />);
    fireEvent.click(screen.getByRole("button", { name: /Record question/ }));
    expect(await screen.findByText("Recording…")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: /Stop recording/ }));
    expect(await screen.findByText("TEST spoken answer with no numbers.")).toBeDefined();
    expect(screen.getByText("Transcript")).toBeDefined();
    expect(screen.getByText("TEST transcript of the spoken question")).toBeDefined();
    expect(screen.getByText("Spoken answer")).toBeDefined();
    expect(screen.getByText("TEST speak text.")).toBeDefined();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/assistant/companies/test-company-1/voice"),
      expect.objectContaining({ method: "POST" }),
    );
    const voiceCall = fetchMock.mock.calls.find((call) => String(call[0]).endsWith("/voice"));
    expect(JSON.parse(String((voiceCall?.[1] as RequestInit)?.body)).audio_base64).toBe("QUJD");
  });

  test("shows the read-aloud fallback when no speech is available", async () => {
    installVoiceMocks();
    render(<VoicePanel company={testCompany} onBack={() => undefined} />);
    fireEvent.click(screen.getByRole("button", { name: /Record question/ }));
    await screen.findByText("Recording…");
    fireEvent.click(screen.getByRole("button", { name: /Stop recording/ }));
    expect(await screen.findByText("TEST spoken answer with no numbers.")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: /Read answer aloud/ }));
    expect(screen.getByText("Reading aloud is not available on this device.")).toBeDefined();
  });

  test("reads the answer aloud in the current language and stops on demand", async () => {
    installVoiceMocks();
    type MockUtterance = {
      text: string;
      lang: string;
      onend: (() => void) | null;
      onerror: (() => void) | null;
    };
    class MockSpeechSynthesisUtterance implements MockUtterance {
      text: string;
      lang = "";
      onend: (() => void) | null = null;
      onerror: (() => void) | null = null;

      constructor(text: string) {
        this.text = text;
      }
    }
    const utterances: MockUtterance[] = [];
    const speak = vi.fn((utterance: unknown) => {
      utterances.push(utterance as MockUtterance);
    });
    const cancel = vi.fn();
    vi.stubGlobal("SpeechSynthesisUtterance", MockSpeechSynthesisUtterance);
    Object.defineProperty(window, "speechSynthesis", {
      value: { speak, cancel },
      configurable: true,
    });
    try {
      render(<VoicePanel company={testCompany} onBack={() => undefined} />);
      fireEvent.click(screen.getByRole("button", { name: /Record question/ }));
      await screen.findByText("Recording…");
      fireEvent.click(screen.getByRole("button", { name: /Stop recording/ }));
      expect(await screen.findByText("TEST spoken answer with no numbers.")).toBeDefined();
      fireEvent.click(screen.getByRole("button", { name: /Read answer aloud/ }));
      expect(speak).toHaveBeenCalledTimes(1);
      expect(utterances[0]?.text).toBe("TEST speak text.");
      expect(utterances[0]?.lang).toBe("en");
      // While speaking, Play is disabled and a Stop button is offered.
      expect(screen.getByRole("button", { name: /Read answer aloud/ })).toHaveProperty(
        "disabled",
        true,
      );
      expect(screen.getByRole("button", { name: /Stop reading aloud/ })).toBeDefined();
      fireEvent.click(screen.getByRole("button", { name: /Stop reading aloud/ }));
      expect(cancel).toHaveBeenCalled();
      expect(screen.getByRole("button", { name: /Read answer aloud/ })).toHaveProperty(
        "disabled",
        false,
      );
    } finally {
      Reflect.deleteProperty(window, "speechSynthesis");
    }
  });

  test("shows the API error when the voice endpoint fails", async () => {
    installVoiceMocks(404);
    render(<VoicePanel company={testCompany} onBack={() => undefined} />);
    fireEvent.click(screen.getByRole("button", { name: /Record question/ }));
    await screen.findByText("Recording…");
    fireEvent.click(screen.getByRole("button", { name: /Stop recording/ }));
    expect(await screen.findByText("Company not found.")).toBeDefined();
  });
});
