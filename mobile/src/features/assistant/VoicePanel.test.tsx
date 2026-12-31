import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { type Company } from "../../api/apiClient";
import { initI18n } from "@siftly/shared";
import { VoicePanel } from "./VoicePanel";

initI18n();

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

function installFetch() {
  return vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
    const url = String(input);
    if (url.endsWith("/ask")) {
      return Promise.resolve(
        jsonResponse({
          answer: explanation,
          history_id: "h-1",
          input_method: "typed",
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
          question: "TEST transcript of the typed question",
          input_method: "typed",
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
  });

  test("says recording is not available and asks a typed question with a spoken answer", async () => {
    const fetchMock = installFetch();
    render(<VoicePanel company={testCompany} onBack={() => undefined} />);
    expect(screen.getByText("Voice recording is not available in this build yet.")).toBeDefined();
    fireEvent.change(screen.getByLabelText("Your question"), {
      target: { value: "What is the gross margin?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText("TEST spoken answer with no numbers.")).toBeDefined();
    expect(screen.getByText("TEST speak text.")).toBeDefined();
    expect((screen.getByLabelText("Transcript") as HTMLInputElement).value).toBe(
      "TEST transcript of the typed question",
    );
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/assistant/companies/test-company-1/ask"),
      expect.objectContaining({ method: "POST" }),
    );
    const askCall = fetchMock.mock.calls.find((call) => String(call[0]).endsWith("/ask"));
    expect(JSON.parse(String((askCall?.[1] as RequestInit)?.body)).speak_answer).toBe(true);
  });

  test("play is disabled and labelled as unavailable until native playback exists", async () => {
    installFetch();
    render(<VoicePanel company={testCompany} onBack={() => undefined} />);
    fireEvent.change(screen.getByLabelText("Your question"), {
      target: { value: "What is the gross margin?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText("TEST spoken answer with no numbers.")).toBeDefined();
    const playButton = screen.getByRole("button", {
      name: "Reading aloud is not available on this device.",
    }) as HTMLButtonElement;
    expect(playButton.disabled).toBe(true);
    fireEvent.click(playButton);
    expect(screen.getByText("Reading aloud is not available on this device.")).toBeDefined();
  });

  test("transcript is editable and re-asks only when tapped", async () => {
    const fetchMock = installFetch();
    render(<VoicePanel company={testCompany} onBack={() => undefined} />);
    fireEvent.change(screen.getByLabelText("Your question"), {
      target: { value: "What is the gross margin?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    const transcriptInput = await screen.findByLabelText("Transcript");
    const asksBefore = fetchMock.mock.calls.filter(([url]) => String(url).endsWith("/ask")).length;
    fireEvent.change(transcriptInput, { target: { value: "Edited transcript question?" } });
    // Editing alone sends nothing.
    expect(fetchMock.mock.calls.filter(([url]) => String(url).endsWith("/ask")).length).toBe(
      asksBefore,
    );
    fireEvent.click(screen.getByRole("button", { name: "Ask edited transcript" }));
    await screen.findByText("TEST spoken answer with no numbers.");
    const askCalls = fetchMock.mock.calls.filter(([url]) => String(url).endsWith("/ask"));
    expect(askCalls.length).toBe(asksBefore + 1);
    expect(JSON.parse(String((askCalls.at(-1)?.[1] as RequestInit)?.body)).question).toBe(
      "Edited transcript question?",
    );
  });

  test("shows the API error when the assistant is unavailable", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.endsWith("/ask")) {
        return Promise.resolve(
          jsonResponse({ error: "not_found", message: "Company not found." }, 404),
        );
      }
      return Promise.resolve(jsonResponse([]));
    });
    render(<VoicePanel company={testCompany} onBack={() => undefined} />);
    fireEvent.change(screen.getByLabelText("Your question"), {
      target: { value: "What is the gross margin?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText("Company not found.")).toBeDefined();
  });
});
