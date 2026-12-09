import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import type { Company } from "../../api/apiClient";
import "../../i18n";
import { AssistantScreen } from "./AssistantScreen";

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
  return vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
    const url = String(input);
    if (url.startsWith("/api/v1/assistant/history") && init?.method !== "POST") {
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
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  test("asks a question and shows the verified answer with citations and the notice", async () => {
    const fetchMock = installFetch();
    render(<AssistantScreen company={testCompany} onBack={() => undefined} />);
    // Ask stays disabled until there is a question to ask.
    expect(screen.getByRole("button", { name: /Ask/ })).toHaveProperty("disabled", true);
    expect(await screen.findByText(/TEST earlier question/)).toBeDefined();
    expect(screen.queryByText(/TEST other company question/)).toBeNull();
    fireEvent.change(screen.getByLabelText("Your question"), {
      target: { value: "What is the gross margin?" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Ask/ }));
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
    fireEvent.click(screen.getByRole("button", { name: /Ask/ }));
    expect(await screen.findByText("Company not found.")).toBeDefined();
  });
});
