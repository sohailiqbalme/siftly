import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { AssistantChatScreen } from "./AssistantChatScreen";

initI18n();

/**
 * Behavioural journeys J1/J2/J8 (web legs). Fixtures are synthetic
 * TEST values only. The PSX leg of J5 and native-device evidence stay
 * blocked (PSX licence, P11-036..038); book+page stays blocked on
 * edition access. Backend routing/evidence assertions for the same
 * journeys live in the Python assistant tests.
 */
function answerPayload(text: string) {
  return {
    answer: {
      answer_text: text,
      mode: "deterministic_fallback",
      claims: [{ claim_text: "synthetic test claim", supported: true, reason: "" }],
      cited_evidence: [
        { source: "TEST filing", filing_or_field: "TEST-10K", inputs: { synthetic: "1" } },
      ],
    },
    history_id: "h-test",
    input_method: "typed",
    contract_version: "1.0.0",
  };
}

function installFetch(answerText = "Synthetic verified answer.") {
  const fetchMock = vi.fn(async (url: string) => {
    if (url.includes("/assistant/history")) {
      return { ok: true, status: 200, json: async () => [] };
    }
    if (url.includes("/ask")) {
      return { ok: true, status: 200, json: async () => answerPayload(answerText) };
    }
    return { ok: true, status: 200, json: async () => ({}) };
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("assistant journeys (web)", () => {
  test("J1 no-company question: standalone route, cited evidence, follow-ups", async () => {
    const fetchMock = installFetch("Return on equity, synthetic definition.");
    render(<AssistantChatScreen ticker={null} companyName={null} onSelectCompany={vi.fn()} />);
    fireEvent.change(screen.getByLabelText("Your question"), {
      target: { value: "What is return on equity?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    await screen.findByText("Return on equity, synthetic definition.");
    // Routed to the standalone endpoint, never a company endpoint.
    expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith("/assistant/ask"))).toBe(true);
    expect(
      fetchMock.mock.calls.some(([url]) => String(url).includes("/assistant/companies/")),
    ).toBe(false);
    // Inline cited evidence is a real button opening the source panel.
    const chip = await screen.findByRole("button", { name: /TEST filing/ });
    fireEvent.click(chip);
    expect(await screen.findByRole("heading", { name: /Cited evidence #1/ })).toBeTruthy();
    // Relevant follow-ups are offered and send a new standalone ask.
    expect(screen.getByText("Follow-up questions")).toBeTruthy();
    const followUps = screen.getAllByRole("button", { name: "What is a screener?" });
    fireEvent.click(followUps[followUps.length - 1]);
    await screen.findAllByText("Return on equity, synthetic definition.");
    const askCalls = fetchMock.mock.calls.filter(([url]) => String(url).endsWith("/assistant/ask"));
    expect(askCalls.length).toBeGreaterThanOrEqual(2);
  });

  test("J8 advice question is declined locally with no ask call", async () => {
    const fetchMock = installFetch();
    render(<AssistantChatScreen ticker="TEST" companyName="Test Co" onSelectCompany={vi.fn()} />);
    fireEvent.change(screen.getByLabelText("Your question"), {
      target: { value: "Should I buy TEST?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    await screen.findByText(/can't advise on buying or selling/);
    expect(fetchMock.mock.calls.some(([url]) => String(url).includes("/ask"))).toBe(false);
  });

  test("J8 failed ask surfaces an error state, not a guessed answer", async () => {
    const fetchMock = vi.fn(async (url: string) => {
      if (url.includes("/assistant/history")) {
        return { ok: true, status: 200, json: async () => [] };
      }
      return {
        ok: false,
        status: 503,
        json: async () => ({
          error: "provider_unavailable",
          message: "Synthetic provider failure.",
          request_id: "req-journey",
        }),
      };
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<AssistantChatScreen ticker={null} companyName={null} onSelectCompany={vi.fn()} />);
    fireEvent.change(screen.getByLabelText("Your question"), {
      target: { value: "What is net margin?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    await screen.findByText("Synthetic provider failure.");
    expect(screen.queryByText("Synthetic verified answer.")).toBeNull();
  });
});

/**
 * Round-2 journeys J2-J7 (web): conversation context is carried by
 * conversation_id, switch/clear/compare/follow-up/correction/topic
 * controls send through the same thread, and blocked legs (PSX,
 * book+page, native) stay honest not-available text from the backend.
 */
function conversationPayload(text: string, action = "ask", companyLabel: string | null = null) {
  return {
    answer: {
      answer_text: text,
      mode: "deterministic_fallback",
      claims: [{ claim_text: "synthetic test claim", supported: true, reason: "" }],
      cited_evidence: [
        { source: "TEST filing", filing_or_field: "TEST-10K", inputs: { synthetic: "1" } },
      ],
    },
    history_id: "h-test",
    input_method: "typed",
    conversation: {
      conversation_id: "conv-test",
      action,
      company_id: companyLabel ? "comp-test" : null,
      company_label: companyLabel,
      peer_company_ids: action === "compare" ? ["comp-peer"] : [],
      period_year: 2024,
      topic: "metric",
      follow_ups: ["What is a screener?", "What about last year?"],
      tools_used: ["metrics"],
    },
    follow_ups: ["What is a screener?", "What about last year?"],
    contract_version: "1.0.0",
  };
}

function installConversationFetch() {
  const questions: string[] = [];
  const fetchMock = vi.fn(async (url: string, init?: { body?: string }) => {
    if (url.includes("/assistant/history")) {
      return { ok: true, status: 200, json: async () => [] };
    }
    if (url.includes("/ask")) {
      const body = JSON.parse(init?.body ?? "{}") as {
        question: string;
        conversation_id?: string | null;
      };
      questions.push(body.question);
      const q = body.question.toLowerCase();
      const payload = q.includes("clear company")
        ? conversationPayload("Company cleared.", "clear", null)
        : q.includes("compare")
          ? conversationPayload("Comparison with peer median.", "compare", "AAPL")
          : q.includes("last year")
            ? conversationPayload("Last year figures.", "followup_date", "AAPL")
            : q.includes("screener")
              ? conversationPayload("A screener filters companies; no live screen is released.")
              : q.includes("psx") || q.includes("pakistan stock")
                ? conversationPayload("Not available: no licensed PSX source is connected.")
                : q.includes("inflation") || q.includes("mehngai")
                  ? conversationPayload("Inflation mechanism, values not available.")
                  : q.includes("student") || q.includes("simple")
                    ? conversationPayload(
                        "In simple words, net margin is profit per rupee of sales.",
                      )
                    : q.includes("analyst") || q.includes("denominator")
                      ? conversationPayload(
                          "Net margin: net income divided by revenue (denominator).",
                        )
                      : q.includes("meta")
                        ? conversationPayload(
                            "That name could mean more than one thing; I will not guess.",
                            "clarify",
                          )
                        : conversationPayload("Apple net margin, verified.", "switch", "AAPL");
      return { ok: true, status: 200, json: async () => payload };
    }
    return { ok: true, status: 200, json: async () => ({}) };
  });
  vi.stubGlobal("fetch", fetchMock);
  return { fetchMock, questions };
}

async function askWeb(question: string) {
  fireEvent.change(screen.getByLabelText("Your question"), { target: { value: question } });
  fireEvent.click(screen.getByRole("button", { name: "Ask" }));
}

describe("assistant journeys round 2 (web)", () => {
  test("J3 switch, compare, last-year follow-up and clear stay in one thread", async () => {
    const { fetchMock, questions } = installConversationFetch();
    render(<AssistantChatScreen ticker={null} companyName={null} onSelectCompany={vi.fn()} />);
    await askWeb("What is Apple net margin?");
    await screen.findByText("Apple net margin, verified.");
    expect(screen.getByText(/Company: AAPL/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Compare with peers" }));
    await screen.findByText("Comparison with peer median.");
    fireEvent.click(screen.getAllByRole("button", { name: "What about last year?" })[0]);
    await screen.findByText("Last year figures.");
    fireEvent.click(screen.getByRole("button", { name: "Clear company" }));
    await screen.findByText("Company cleared.");
    const askBodies = fetchMock.mock.calls
      .filter(([url]) => String(url).includes("/ask"))
      .map(([, init]) => JSON.parse((init as { body: string }).body));
    expect(askBodies[0].conversation_id).toBeNull();
    expect(askBodies.slice(1).every((body) => body.conversation_id === "conv-test")).toBe(true);
    expect(questions).toContain("Clear company");
  });

  test("J2 screener help does not present a live screen; J5 PSX stays not available", async () => {
    installConversationFetch();
    render(<AssistantChatScreen ticker={null} companyName={null} onSelectCompany={vi.fn()} />);
    await askWeb("What is a screener?");
    await screen.findByText(/no live screen is released/);
    await askWeb("Show the PSX filing for this company");
    await screen.findByText(/no licensed PSX source/);
  });

  test("J5 ambiguous name clarifies; J6 inflation mechanism; J7 student vs analyst", async () => {
    installConversationFetch();
    render(<AssistantChatScreen ticker={null} companyName={null} onSelectCompany={vi.fn()} />);
    await askWeb("What about meta?");
    await screen.findByText(/will not guess/);
    await askWeb("How does inflation affect cement companies?");
    await screen.findByText(/Inflation mechanism/);
    await askWeb("Explain net margin simply for a student");
    await screen.findByText(/In simple words/);
    await askWeb("Analyst detail: net margin denominator");
    await screen.findByText(/divided by revenue/);
  });

  test("J4 correction wording is offered and new conversation resets the thread", async () => {
    const { fetchMock } = installConversationFetch();
    render(<AssistantChatScreen ticker={null} companyName={null} onSelectCompany={vi.fn()} />);
    await askWeb("What is Apple net margin?");
    await screen.findByText("Apple net margin, verified.");
    expect(screen.getByText(/To correct, say what you meant/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "New conversation" }));
    await askWeb("What is net margin?");
    const askBodies = fetchMock.mock.calls
      .filter(([url]) => String(url).includes("/ask"))
      .map(([, init]) => JSON.parse((init as { body: string }).body));
    expect(askBodies[askBodies.length - 1].conversation_id).toBeNull();
  });
});
