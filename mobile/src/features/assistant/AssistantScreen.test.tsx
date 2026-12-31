import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { API_BASE_URL, type Company } from "../../api/apiClient";
import { initI18n } from "@siftly/shared";
import { AssistantScreen } from "./AssistantScreen";

const i18n = initI18n();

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
  answer_text: "TEST answer with no numbers.",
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
    if (url.startsWith(`${API_BASE_URL}/api/v1/assistant/history`)) {
      return Promise.resolve(
        jsonResponse([
          {
            id: "h-1",
            user_id: "u-1",
            company_id: "test-company-1",
            question: "TEST earlier question",
            input_method: "typed",
            language: "en",
            answer: explanation,
            created_at: "2026-12-09T00:00:00Z",
            contract_version: "1.0.0",
          },
          {
            id: "h-2",
            user_id: "u-1",
            company_id: "test-company-2",
            question: "TEST other company question",
            input_method: "typed",
            language: "en",
            answer: explanation,
            created_at: "2026-12-09T00:00:00Z",
            contract_version: "1.0.0",
          },
        ]),
      );
    }
    if (url.endsWith("/ask")) {
      return Promise.resolve(
        jsonResponse({
          answer: explanation,
          history_id: "h-3",
          input_method: "typed",
          speak_text: null,
          audio_base64: null,
          contract_version: "1.0.0",
        }),
      );
    }
    return Promise.resolve(jsonResponse({ error: "not_found", message: "Not found." }, 404));
  });
}

describe("AssistantScreen", () => {
  afterEach(async () => {
    cleanup();
    vi.restoreAllMocks();
    await i18n.changeLanguage("en");
  });

  test("asks a question and shows the verified answer with citations and the notice", async () => {
    const fetchMock = installFetch();
    render(<AssistantScreen company={testCompany} onBack={() => undefined} />);
    expect(await screen.findByText(/TEST earlier question/)).toBeDefined();
    expect(screen.queryByText(/TEST other company question/)).toBeNull();
    fireEvent.change(screen.getByLabelText("Your question"), {
      target: { value: "What is the gross margin?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText("TEST answer with no numbers.")).toBeDefined();
    expect(screen.getByText("TEST claim.")).toBeDefined();
    expect(screen.getByText(/TEST filing/)).toBeDefined();
    expect(
      screen.getAllByText(
        "Educational decision-support tool only — not regulated investment advice.",
      ),
    ).toHaveLength(2);
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/assistant/companies/test-company-1/ask"),
      expect.objectContaining({ method: "POST" }),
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
    render(<AssistantScreen company={testCompany} onBack={() => undefined} />);
    await screen.findByText("No questions yet.");
    fireEvent.change(screen.getByLabelText("Your question"), {
      target: { value: "What is the gross margin?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText("Company not found.")).toBeDefined();
    expect(screen.getByRole("button", { name: "Retry" })).toBeDefined();
  });

  test("Ask is disabled with a reason while the question is empty", async () => {
    installFetch();
    render(<AssistantScreen company={testCompany} onBack={() => undefined} />);
    expect(screen.getByText("Type a question first.")).toBeDefined();
    expect((screen.getByRole("button", { name: "Ask" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("Your question"), {
      target: { value: "What is the gross margin?" },
    });
    expect((screen.getByRole("button", { name: "Ask" }) as HTMLButtonElement).disabled).toBe(false);
  });

  test("a failed re-ask keeps the previous answer on screen", async () => {
    let asks = 0;
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.endsWith("/ask")) {
        asks += 1;
        return Promise.resolve(
          asks === 1
            ? jsonResponse({
                answer: explanation,
                history_id: "h-3",
                input_method: "typed",
                speak_text: null,
                audio_base64: null,
                contract_version: "1.0.0",
              })
            : jsonResponse({ error: "not_found", message: "Company not found." }, 404),
        );
      }
      return Promise.resolve(jsonResponse([]));
    });
    render(<AssistantScreen company={testCompany} onBack={() => undefined} />);
    await screen.findByText("No questions yet.");
    fireEvent.change(screen.getByLabelText("Your question"), {
      target: { value: "What is the gross margin?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText("TEST answer with no numbers.")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText("Company not found.")).toBeDefined();
    expect(screen.getByText("TEST answer with no numbers.")).toBeDefined();
  });

  test("standalone (no company) asks via /assistant/ask, shows only standalone history (P09-007)", async () => {
    const bodies: Record<string, unknown>[] = [];
    const urls: string[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = String(input);
      urls.push(url);
      if (url.startsWith(`${API_BASE_URL}/api/v1/assistant/history`)) {
        return Promise.resolve(
          jsonResponse([
            {
              id: "h-standalone",
              user_id: "u-1",
              company_id: null,
              question: "TEST standalone earlier question",
              input_method: "typed",
              language: "en",
              answer: explanation,
              created_at: "2026-12-09T00:00:00Z",
              contract_version: "1.0.0",
            },
            {
              id: "h-company",
              user_id: "u-1",
              company_id: "test-company-1",
              question: "TEST company question",
              input_method: "typed",
              language: "en",
              answer: explanation,
              created_at: "2026-12-09T00:00:00Z",
              contract_version: "1.0.0",
            },
          ]),
        );
      }
      if (url.endsWith("/api/v1/assistant/ask")) {
        const body = JSON.parse(String(init?.body)) as Record<string, unknown>;
        bodies.push(body);
        const question = String(body.question);
        // Mirror the backend contract: educational answers, an honest
        // needs-company reply, and a scope_declined advice refusal.
        const answerText = question.includes("TEST Company")
          ? "That needs a company first. Choose a company, then ask again."
          : question.toLowerCase().includes("should i buy")
            ? "I cannot give buy or sell advice. I only explain figures and methods."
            : "Net margin is profit after all costs, divided by revenue.";
        return Promise.resolve(
          jsonResponse({
            answer: {
              ...explanation,
              answer_text: answerText,
              mode: question.toLowerCase().includes("should i buy")
                ? "scope_declined"
                : "deterministic_fallback",
              claims: [],
              cited_evidence: [],
            },
            history_id: "h-new",
            input_method: "typed",
            speak_text: null,
            audio_base64: null,
            contract_version: "1.0.0",
          }),
        );
      }
      return Promise.resolve(jsonResponse({ error: "not_found", message: "Not found." }, 404));
    });
    const onChooseCompany = vi.fn();
    render(
      <AssistantScreen company={null} onBack={() => undefined} onChooseCompany={onChooseCompany} />,
    );
    expect(await screen.findByText(/TEST standalone earlier question/)).toBeDefined();
    expect(screen.queryByText(/TEST company question/)).toBeNull();
    expect(screen.getByText(/No company selected\. Ask what a figure means/)).toBeDefined();
    expect(
      screen.getByText("I can't advise on buying or selling. I only explain verified figures."),
    ).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Choose a company" }));
    expect(onChooseCompany).toHaveBeenCalledTimes(1);

    fireEvent.change(screen.getByLabelText("Your question"), {
      target: { value: "What is net margin?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(
      await screen.findByText("Net margin is profit after all costs, divided by revenue."),
    ).toBeDefined();
    expect(urls).toContain(`${API_BASE_URL}/api/v1/assistant/ask`);
    expect(urls.some((url) => url.includes("/assistant/companies/"))).toBe(false);
    expect(bodies[0]).toEqual({
      question: "What is net margin?",
      language: "en",
      company_id: null,
      peer_company_ids: null,
      speak_answer: false,
      conversation_id: null,
    });

    fireEvent.change(screen.getByLabelText("Your question"), {
      target: { value: "What is TEST Company net margin?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(
      await screen.findByText("That needs a company first. Choose a company, then ask again."),
    ).toBeDefined();

    fireEvent.change(screen.getByLabelText("Your question"), {
      target: { value: "Should I buy this stock?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(
      await screen.findByText(
        "I cannot give buy or sell advice. I only explain figures and methods.",
      ),
    ).toBeDefined();
  });

  test("standalone ask sends language ur and shows Urdu labels (P09-007)", async () => {
    await i18n.changeLanguage("ur");
    const bodies: Record<string, unknown>[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = String(input);
      if (url.endsWith("/api/v1/assistant/ask")) {
        bodies.push(JSON.parse(String(init?.body)) as Record<string, unknown>);
        return Promise.resolve(
          jsonResponse({
            answer: {
              ...explanation,
              answer_text: "خالص منافع تمام اخراجات کے بعد کا منافع ہے۔",
              language: "ur",
              claims: [],
              cited_evidence: [],
            },
            history_id: "h-ur",
            input_method: "typed",
            speak_text: null,
            audio_base64: null,
            contract_version: "1.0.0",
          }),
        );
      }
      return Promise.resolve(jsonResponse([]));
    });
    render(<AssistantScreen company={null} onBack={() => undefined} />);
    expect(screen.getByText(/کوئی کمپنی منتخب نہیں/)).toBeDefined();
    fireEvent.change(screen.getByLabelText("آپ کا سوال"), {
      target: { value: "خالص منافع کا تناسب کیا ہے؟" },
    });
    fireEvent.click(screen.getByRole("button", { name: "پوچھیں" }));
    expect(await screen.findByText("خالص منافع تمام اخراجات کے بعد کا منافع ہے۔")).toBeDefined();
    expect(bodies[0]).toEqual({
      question: "خالص منافع کا تناسب کیا ہے؟",
      language: "ur",
      company_id: null,
      peer_company_ids: null,
      speak_answer: false,
      conversation_id: null,
    });
  });
});
