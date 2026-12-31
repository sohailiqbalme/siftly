import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { API_BASE_URL } from "../../api/apiClient";
import { initI18n } from "@siftly/shared";
import { AssistantScreen } from "./AssistantScreen";

const i18n = initI18n();

/**
 * Behavioural journeys J1/J8 (mobile legs, synthetic TEST fixtures).
 * Native-device evidence stays blocked (P11-036..038) and the PSX leg
 * of J5 stays blocked on the PSX licence.
 */
const explanation = {
  answer_text: "TEST standalone answer.",
  mode: "deterministic_fallback",
  language: "en",
  claims: [{ claim_text: "TEST claim.", supported: true, reason: "" }],
  cited_evidence: [
    {
      source: "TEST filing",
      filing_or_field: "TEST-10K",
      formula: "Net income / Revenue",
      inputs: { revenue: "1000" },
      timestamp: "2026-12-09T00:00:00Z",
      version: "1.0.0",
      result: "0.100000",
      output_label: "system_calculated",
      contract_version: "1.0.0",
    },
  ],
  generated_at: "2026-12-09T00:00:00Z",
  notice_key: "app.educationalNotice",
  contract_version: "1.0.0",
};

function installFetch() {
  return vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
    const url = String(input);
    if (url.startsWith(`${API_BASE_URL}/api/v1/assistant/history`)) {
      return Promise.resolve(new Response(JSON.stringify([]), { status: 200 }));
    }
    if (url.endsWith("/ask")) {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            answer: explanation,
            history_id: "h-test",
            input_method: "typed",
            speak_text: null,
            audio_base64: null,
            contract_version: "1.0.0",
          }),
          { status: 200 },
        ),
      );
    }
    return Promise.resolve(
      new Response(JSON.stringify({ error: "not_found", message: "Not found." }), {
        status: 404,
      }),
    );
  });
}

describe("assistant journeys (mobile)", () => {
  afterEach(async () => {
    cleanup();
    vi.restoreAllMocks();
    await i18n.changeLanguage("en");
  });

  test("J1 no-company ask uses standalone route and offers follow-ups", async () => {
    const fetchMock = installFetch();
    render(<AssistantScreen company={null} onBack={() => undefined} />);
    fireEvent.change(screen.getByLabelText("Your question"), {
      target: { value: "What is return on equity?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText("TEST standalone answer.")).toBeDefined();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/assistant/ask"),
      expect.objectContaining({ method: "POST" }),
    );
    // Cited evidence and relevant follow-ups are visible; pressing a
    // follow-up loads it into the composer for review before sending.
    expect(screen.getByText(/TEST filing/)).toBeDefined();
    expect(screen.getByText("Follow-up questions")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "What is a screener?" }));
    expect((screen.getByLabelText("Your question") as HTMLInputElement).value).toBe(
      "What is a screener?",
    );
  });
});
