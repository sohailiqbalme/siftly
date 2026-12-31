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

/**
 * Round-2 journeys J2-J8 (mobile): conversation context carried by
 * conversation_id, clear/compare/last-year chips send in-thread, and
 * blocked legs (PSX/native) stay honest. Synthetic TEST fixtures.
 */
function conversationAnswer(text: string, action = "ask", label: string | null = null) {
  return {
    answer: { ...explanation, answer_text: text },
    history_id: "h-test",
    input_method: "typed",
    speak_text: null,
    audio_base64: null,
    conversation: {
      conversation_id: "conv-test",
      action,
      company_id: label ? "comp-test" : null,
      company_label: label,
      peer_company_ids: action === "compare" ? ["comp-peer"] : [],
      period_year: 2024,
      topic: "metric",
      language_kind: "en",
      expertise: "general",
      follow_ups: ["What is a screener?"],
      plan_intent: "metric",
      tools_used: ["metrics"],
    },
    follow_ups: ["What is a screener?"],
    contract_version: "1.0.0",
  };
}

function installConversationFetch() {
  const bodies: { question: string; conversation_id?: string | null }[] = [];
  const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
    const url = String(input);
    if (url.startsWith(`${API_BASE_URL}/api/v1/assistant/history`)) {
      return Promise.resolve(new Response(JSON.stringify([]), { status: 200 }));
    }
    if (url.endsWith("/ask")) {
      const body = JSON.parse(String(init?.body ?? "{}")) as {
        question: string;
        conversation_id?: string | null;
      };
      bodies.push(body);
      const q = body.question.toLowerCase();
      const payload = q.includes("clear company")
        ? conversationAnswer("Company cleared.", "clear", null)
        : q.includes("compare")
          ? conversationAnswer("Comparison with peer median.", "compare", "AAPL")
          : q.includes("last year")
            ? conversationAnswer("Last year figures.", "followup_date", "AAPL")
            : q.includes("screener")
              ? conversationAnswer("A screener filters companies; no live screen is released.")
              : q.includes("psx")
                ? conversationAnswer("Not available: no licensed PSX source is connected.")
                : q.includes("mehngai") || q.includes("inflation")
                  ? conversationAnswer("Inflation mechanism, values not available.")
                  : q.includes("meta")
                    ? conversationAnswer(
                        "That name could mean more than one thing; I will not guess.",
                        "clarify",
                      )
                    : conversationAnswer("Apple net margin, verified.", "switch", "AAPL");
      return Promise.resolve(new Response(JSON.stringify(payload), { status: 200 }));
    }
    return Promise.resolve(
      new Response(JSON.stringify({ error: "not_found", message: "Not found." }), {
        status: 404,
      }),
    );
  });
  return { fetchMock, bodies };
}

async function askMobile(question: string) {
  fireEvent.change(screen.getByLabelText("Your question"), { target: { value: question } });
  fireEvent.click(screen.getByRole("button", { name: "Ask" }));
}

describe("assistant journeys round 2 (mobile)", () => {
  afterEach(async () => {
    cleanup();
    vi.restoreAllMocks();
    await i18n.changeLanguage("en");
  });

  test("J3 switch, compare, last year and clear stay in one thread", async () => {
    const { bodies } = installConversationFetch();
    render(<AssistantScreen company={null} onBack={() => undefined} />);
    await askMobile("What is Apple net margin?");
    expect(await screen.findByText("Apple net margin, verified.")).toBeDefined();
    expect(screen.getByText(/Company: AAPL/)).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Compare with peers" }));
    expect(await screen.findByText("Comparison with peer median.")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "What about last year?" }));
    expect(await screen.findByText("Last year figures.")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Clear company" }));
    expect(await screen.findByText("Company cleared.")).toBeDefined();
    expect(bodies[0].conversation_id).toBeNull();
    expect(bodies.slice(1).every((body) => body.conversation_id === "conv-test")).toBe(true);
  });

  test("J2 screener, J5 PSX/ambiguous and J6 inflation stay honest", async () => {
    installConversationFetch();
    render(<AssistantScreen company={null} onBack={() => undefined} />);
    await askMobile("What is a screener?");
    expect(await screen.findByText(/no live screen is released/)).toBeDefined();
    await askMobile("Show the PSX filing");
    expect(await screen.findByText(/no licensed PSX source/)).toBeDefined();
    await askMobile("What about meta?");
    expect(await screen.findByText(/will not guess/)).toBeDefined();
    await askMobile("mehngai cement companies ko kaise affect karti hai?");
    expect(await screen.findByText(/Inflation mechanism/)).toBeDefined();
  });

  test("J8 new conversation resets the thread id", async () => {
    const { bodies } = installConversationFetch();
    render(<AssistantScreen company={null} onBack={() => undefined} />);
    await askMobile("What is Apple net margin?");
    expect(await screen.findByText("Apple net margin, verified.")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "New conversation" }));
    await askMobile("What is net margin?");
    expect(bodies[bodies.length - 1].conversation_id).toBeNull();
  });
});
