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
    expect(await screen.findByText(/Cited evidence #1/)).toBeTruthy();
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
