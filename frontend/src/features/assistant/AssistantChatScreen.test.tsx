import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { AssistantChatScreen } from "./AssistantChatScreen";

const i18n = initI18n();

/**
 * Fixtures are synthetic test values only (absurd magnitudes such as 42.4
 * for a Z-score) — never real company figures, never brief section-5
 * numbers.
 */
const TEST_COMPANY = {
  company_id: "c-test",
  name: "Test Company",
  sector: "Technology",
  market_code: "US",
  fiscal_year_end_month: 12,
  external_ids: { ticker: "TEST", sec_cik: "0000000000" },
  contract_version: "1.0.0",
};

const TEST_REPORT = {
  report_id: "r-test",
  company_id: "c-test",
  created_at: "2026-12-10T00:00:00Z",
  metrics: {
    status: "available",
    reason: "",
    results: [{ metric_id: "altman_z", status: "computed", value: 42.4 }],
    chart_series: [{ metric_id: "altman_z", values: [42.0, 42.1, 42.2, 42.3, 42.4] }],
  },
  findings: { status: "available", reason: "", results: [] },
  peers: { status: "available", reason: "", comparison: null },
  data_quality: { status: "available", reason: "", provenance_complete: true },
  contract_version: "1.0.0",
};

const TEST_COMPARISON = {
  comparisons: [
    {
      metric_id: "altman_z",
      name: "Altman Z-Score",
      peer_values: [{ ticker: "PEER", value: 41.1 }],
      peer_median: 41.1,
      peer_min: 40.0,
      peer_max: 43.0,
    },
    {
      metric_id: "debt_ratio",
      name: "Debt ratio",
      peer_values: [],
      peer_median: null,
      peer_min: null,
      peer_max: null,
    },
  ],
};

const TEST_HISTORY = [
  {
    id: "h-1",
    question: "Synthetic history question one",
    created_at: "2026-12-10T10:00:00Z",
  },
  {
    id: "h-2",
    question: "Synthetic history question two",
    created_at: "2026-12-10T11:00:00Z",
  },
];

function answerPayload(text: string, supported: boolean, figureInput: string | null) {
  return {
    answer: {
      answer_text: text,
      mode: "deterministic_fallback",
      claims: [{ claim_text: "synthetic test claim", supported, reason: "" }],
      cited_evidence:
        figureInput === null
          ? []
          : [
              {
                source: "SEC EDGAR",
                filing_or_field: "10-K",
                inputs: { synthetic_metric: figureInput },
              },
            ],
    },
    history_id: "h-test-1",
    input_method: "typed",
    contract_version: "1.0.0",
  };
}

function okResponse(body: unknown) {
  return { ok: true, status: 200, json: async () => body };
}

function errorResponse(status: number, body: unknown) {
  return { ok: false, status, json: async () => body };
}

interface FetchConfig {
  historyEntries?: typeof TEST_HISTORY;
  historyFailTimes?: number;
  askFailTimes?: number;
  answerText?: string;
  answerSupported?: boolean;
  answerFigure?: string | null;
}

function createFetch(config: FetchConfig = {}) {
  const historyEntries = config.historyEntries ?? TEST_HISTORY;
  let historyCalls = 0;
  let askCalls = 0;
  const fetchMock = vi.fn(async (url: string) => {
    if (url.includes("/assistant/history")) {
      historyCalls += 1;
      if (historyCalls <= (config.historyFailTimes ?? 0)) {
        return errorResponse(500, {
          error: "invalid_response",
          message: "Synthetic history failure.",
          request_id: "req-test-history",
        });
      }
      return okResponse(historyEntries);
    }
    if (url.includes("/acquisition/companies/search")) {
      return okResponse({ companies: [TEST_COMPANY] });
    }
    if (
      url.endsWith("/assistant/ask") ||
      (url.includes("/assistant/companies/") && url.endsWith("/ask"))
    ) {
      askCalls += 1;
      if (askCalls <= (config.askFailTimes ?? 0)) {
        return errorResponse(500, {
          error: "invalid_response",
          message: "Synthetic ask failure.",
          request_id: "req-test-ask",
        });
      }
      return okResponse(
        answerPayload(
          config.answerText ?? "Synthetic answer text.",
          config.answerSupported ?? true,
          config.answerFigure ?? "42.5",
        ),
      );
    }
    if (url.endsWith("/assistant/transcribe")) {
      return okResponse({ transcript: "Synthetic transcribed question?" });
    }
    if (url.includes("/evidence/companies/")) return okResponse(TEST_REPORT);
    if (url.includes("/peers/companies/")) return okResponse(TEST_COMPARISON);
    return okResponse({});
  });
  return fetchMock;
}

class MockSpeechRecognition {
  static last: MockSpeechRecognition | null = null;
  lang = "";
  continuous = false;
  interimResults = false;
  onresult: ((event: unknown) => void) | null = null;
  onend: (() => void) | null = null;
  onerror: (() => void) | null = null;
  start = vi.fn();
  stop = vi.fn(() => {
    this.onend?.();
  });

  constructor() {
    MockSpeechRecognition.last = this;
  }
}

class MockMediaRecorder {
  static last: MockMediaRecorder | null = null;
  state = "inactive";
  ondataavailable: ((event: { data: Blob }) => void) | null = null;
  onstop: (() => void) | null = null;
  start = vi.fn(() => {
    this.state = "recording";
  });
  stop = vi.fn(() => {
    this.state = "inactive";
    this.ondataavailable?.({ data: new Blob(["synthetic audio"], { type: "audio/webm" }) });
    this.onstop?.();
  });

  constructor(public stream: MediaStream) {
    MockMediaRecorder.last = this;
  }
}

class MockUtterance {
  text: string;
  lang = "";
  voice: { lang: string } | null = null;
  onend: (() => void) | null = null;
  onerror: (() => void) | null = null;

  constructor(text: string) {
    this.text = text;
  }
}

function renderScreen(onSelectCompany: () => void = vi.fn(), initialQuestion?: string) {
  render(
    <AssistantChatScreen
      ticker="TEST"
      companyName="Test Company"
      onSelectCompany={onSelectCompany}
      initialQuestion={initialQuestion}
    />,
  );
  return { onSelectCompany };
}

beforeEach(() => {
  MockSpeechRecognition.last = null;
  MockMediaRecorder.last = null;
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  const navigatorWithMedia = window.navigator as unknown as Record<string, unknown>;
  if ("mediaDevices" in window.navigator) {
    delete navigatorWithMedia["mediaDevices"];
  }
});

describe("AssistantChatScreen", () => {
  test("without a company the composer is enabled for standalone questions", async () => {
    const fetchMock = createFetch();
    vi.stubGlobal("fetch", fetchMock);
    const onSelectCompany = vi.fn();
    render(
      <AssistantChatScreen ticker={null} companyName={null} onSelectCompany={onSelectCompany} />,
    );
    expect(
      screen.getByText(
        "No company selected. Ask what a figure means or how the checks work — or choose a company for its own verified figures.",
      ),
    ).toBeTruthy();
    expect(screen.getByRole("heading", { level: 1, name: /Assistant/ })).toBeTruthy();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    // History loads without a company too (standalone asks are saved).
    await screen.findByText("Synthetic history question one");
    // Educational starters, not company-specific ones.
    fireEvent.click(screen.getByRole("button", { name: "What is net margin?" }));
    await screen.findByText("Synthetic answer text.");
    const askCalls = fetchMock.mock.calls.filter(([url]) =>
      (url as string).endsWith("/assistant/ask"),
    );
    expect(askCalls).toHaveLength(1);
    expect(
      fetchMock.mock.calls.some(([url]) => String(url).includes("/assistant/companies/")),
    ).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(onSelectCompany).toHaveBeenCalledTimes(1);
  });

  test("without a company a typed question asks the standalone endpoint", async () => {
    const fetchMock = createFetch();
    vi.stubGlobal("fetch", fetchMock);
    render(<AssistantChatScreen ticker={null} companyName={null} onSelectCompany={vi.fn()} />);
    fireEvent.change(screen.getByLabelText("Your question"), {
      target: { value: "How does peer comparison work?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    await screen.findByText("Synthetic answer text.");
    const askCall = fetchMock.mock.calls.find(([url]) =>
      (url as string).endsWith("/assistant/ask"),
    );
    expect(askCall).toBeTruthy();
    const init = (askCall as unknown as [string, { body?: string }] | undefined)?.[1];
    const body = JSON.parse(String(init?.body ?? "{}")) as {
      company_id?: unknown;
      question?: unknown;
    };
    expect(body.company_id).toBeNull();
    expect(body.question).toBe("How does peer comparison work?");
  });

  test("history loads and clicking an item fills the question", async () => {
    vi.stubGlobal("fetch", createFetch());
    renderScreen();
    await screen.findByText("Synthetic history question one");
    expect(screen.getByText("Synthetic history question two")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Synthetic history question one" }));
    expect((screen.getByLabelText("Your question") as HTMLInputElement).value).toBe(
      "Synthetic history question one",
    );
  });

  test("empty history shows the empty message", async () => {
    vi.stubGlobal("fetch", createFetch({ historyEntries: [] }));
    renderScreen();
    await screen.findByText("No questions yet.");
  });

  test("history error shows Retry and reloads", async () => {
    vi.stubGlobal("fetch", createFetch({ historyFailTimes: 1 }));
    renderScreen();
    await screen.findByText("Synthetic history failure.");
    expect(screen.getByText("req-test-history")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    await screen.findByText("Synthetic history question one");
  });

  test("an initial question from another screen is sent once", async () => {
    const fetchMock = createFetch();
    vi.stubGlobal("fetch", fetchMock);
    renderScreen(vi.fn(), "Synthetic carried-in question?");
    await screen.findByText("Synthetic answer text.");
    expect(screen.getByText("Synthetic carried-in question?")).toBeTruthy();
    const askCalls = fetchMock.mock.calls.filter(([url]) =>
      (url as string).includes("/assistant/companies/"),
    );
    expect(askCalls).toHaveLength(1);
  });

  test("a starter chip sends and shows the verified answer with evidence", async () => {
    vi.stubGlobal("fetch", createFetch());
    renderScreen();
    fireEvent.click(screen.getByRole("button", { name: "What is the Altman Z-Score?" }));
    expect(screen.getByText("Thinking…")).toBeTruthy();
    await screen.findByText("Synthetic answer text.");
    expect(screen.getByText("SEC EDGAR · 10-K")).toBeTruthy();
    expect(screen.getByText("Verifier: all figures matched")).toBeTruthy();
  });

  test("a failed verifier shows the verified peer figures only", async () => {
    vi.stubGlobal("fetch", createFetch({ answerSupported: false, answerFigure: null }));
    renderScreen();
    fireEvent.click(screen.getByRole("button", { name: "What is the Altman Z-Score?" }));
    await screen.findByText("I can't verify that — here's what is verified instead");
    await screen.findByText(/Altman Z-Score:/);
    expect(screen.getByText("42.40")).toBeTruthy();
    expect(screen.queryByText(/Debt ratio:/)).toBeNull();
  });

  test("an advice question shows the fixed reply and verified figures without an ask call", async () => {
    const fetchMock = createFetch();
    vi.stubGlobal("fetch", fetchMock);
    renderScreen();
    fireEvent.change(screen.getByLabelText("Your question"), {
      target: { value: "Should I buy TEST?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    await screen.findByText(
      "I can't advise on buying or selling. Here is what the verified figures say…",
    );
    await screen.findByText(/Altman Z-Score:/);
    // The fixed advice reply verified no figures, so it never shows the
    // verifier badge.
    expect(screen.queryByText("Verifier: all figures matched")).toBeNull();
    expect(fetchMock.mock.calls.some(([url]) => String(url).includes("/ask"))).toBe(false);
  });

  test("a failed ask shows Retry and the retry succeeds", async () => {
    vi.stubGlobal("fetch", createFetch({ askFailTimes: 1 }));
    renderScreen();
    fireEvent.change(screen.getByLabelText("Your question"), {
      target: { value: "Synthetic question" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    await screen.findByText("Synthetic ask failure.");
    expect(screen.getByText("req-test-ask")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    await screen.findByText("Synthetic answer text.");
  });

  test("SpeechRecognition transcript is editable before sending", async () => {
    const fetchMock = createFetch();
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("SpeechRecognition", MockSpeechRecognition);
    renderScreen();
    fireEvent.click(screen.getByRole("button", { name: "Record question" }));
    const recognition = MockSpeechRecognition.last;
    expect(recognition).not.toBeNull();
    expect(recognition?.start).toHaveBeenCalledTimes(1);
    expect(recognition?.lang).toBe("en-US");
    act(() => {
      recognition?.onresult?.({ results: [[{ transcript: "What is the Altman Z-Score?" }]] });
    });
    const transcriptInput = (await screen.findByLabelText("Transcript")) as HTMLInputElement;
    expect(transcriptInput.value).toBe("What is the Altman Z-Score?");
    fireEvent.change(transcriptInput, { target: { value: "Edited synthetic question" } });
    fireEvent.click(screen.getByRole("button", { name: "Send as written" }));
    await screen.findByText("Synthetic answer text.");
    expect(
      (fetchMock.mock.calls as unknown as [string, RequestInit | undefined][]).some(
        ([url, init]) =>
          String(url).includes("/ask") &&
          String(init?.body ?? "").includes("Edited synthetic question"),
      ),
    ).toBe(true);
  });

  test("without SpeechRecognition: disclosure first, transcribe, editable transcript, then ask", async () => {
    const fetchMock = createFetch();
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("MediaRecorder", MockMediaRecorder);
    const getUserMedia = vi.fn(
      async () => ({ getTracks: () => [{ stop: vi.fn() }] }) as unknown as MediaStream,
    );
    Object.defineProperty(window.navigator, "mediaDevices", {
      value: { getUserMedia },
      configurable: true,
    });
    renderScreen();
    // Groq disclosure is shown honestly BEFORE recording starts.
    expect(screen.getByText(/sent to Groq Whisper to turn it into text/)).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Record question" }));
    await screen.findByRole("button", { name: "Stop recording" });
    expect(getUserMedia).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Stop recording" }));
    // Transcribe-first: audio goes to /assistant/transcribe only; the
    // transcript is shown editable and nothing is asked yet.
    const transcriptInput = await screen.findByLabelText("Transcript");
    expect((transcriptInput as HTMLInputElement).value).toBe("Synthetic transcribed question?");
    expect(
      fetchMock.mock.calls.some(([url]) => String(url).endsWith("/assistant/transcribe")),
    ).toBe(true);
    expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith("/ask"))).toBe(false);
    // The user can edit, then sends: only now is /ask called.
    fireEvent.change(transcriptInput, { target: { value: "Edited synthetic question?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send as written" }));
    await screen.findByText("Synthetic answer text.");
    expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith("/ask"))).toBe(true);
  });

  test("a transcript can be discarded without asking", async () => {
    const fetchMock = createFetch();
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("MediaRecorder", MockMediaRecorder);
    const getUserMedia = vi.fn(
      async () => ({ getTracks: () => [{ stop: vi.fn() }] }) as unknown as MediaStream,
    );
    Object.defineProperty(window.navigator, "mediaDevices", {
      value: { getUserMedia },
      configurable: true,
    });
    renderScreen();
    fireEvent.click(screen.getByRole("button", { name: "Record question" }));
    await screen.findByRole("button", { name: "Stop recording" });
    fireEvent.click(screen.getByRole("button", { name: "Stop recording" }));
    expect(await screen.findByLabelText("Transcript")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Discard recording" }));
    expect(screen.queryByLabelText("Transcript")).toBeNull();
    expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith("/ask"))).toBe(false);
  });

  test("a rejected microphone shows the not-available voice error", async () => {
    vi.stubGlobal("fetch", createFetch());
    const getUserMedia = vi.fn(async () => {
      throw new Error("Permission denied");
    });
    Object.defineProperty(window.navigator, "mediaDevices", {
      value: { getUserMedia },
      configurable: true,
    });
    renderScreen();
    fireEvent.click(screen.getByRole("button", { name: "Record question" }));
    expect(await screen.findByText("Not available right now.")).toBeDefined();
  });

  test("with no recorder and no speech recognition, recording shows the voice error", async () => {
    vi.stubGlobal("fetch", createFetch());
    vi.stubGlobal("MediaRecorder", undefined);
    vi.stubGlobal("SpeechRecognition", undefined);
    vi.stubGlobal("webkitSpeechRecognition", undefined);
    Object.defineProperty(window.navigator, "mediaDevices", {
      value: { getUserMedia: vi.fn() },
      configurable: true,
    });
    renderScreen();
    fireEvent.click(screen.getByRole("button", { name: "Record question" }));
    expect(await screen.findByText("Not available right now.")).toBeDefined();
  });

  test("an unreadable recording shows the transcript error and asks nothing", async () => {
    const fetchMock = createFetch();
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("MediaRecorder", MockMediaRecorder);
    const getUserMedia = vi.fn(
      async () => ({ getTracks: () => [{ stop: vi.fn() }] }) as unknown as MediaStream,
    );
    Object.defineProperty(window.navigator, "mediaDevices", {
      value: { getUserMedia },
      configurable: true,
    });
    // FileReader produces a result with no comma, so blobToBase64 is null.
    class MockFileReader {
      result: string | null = "no-comma-here";
      onload: (() => void) | null = null;
      onerror: (() => void) | null = null;
      readAsDataURL() {
        this.onload?.();
      }
    }
    vi.stubGlobal("FileReader", MockFileReader);
    renderScreen();
    fireEvent.click(screen.getByRole("button", { name: "Record question" }));
    await screen.findByRole("button", { name: "Stop recording" });
    fireEvent.click(screen.getByRole("button", { name: "Stop recording" }));
    expect(await screen.findByText(/could not be turned into text/)).toBeDefined();
    expect(fetchMock.mock.calls.some(([url]) => String(url).includes("/voice"))).toBe(false);
    expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith("/ask"))).toBe(false);
  });

  test("speech recognition ending stops recording, and an error shows the voice error", async () => {
    vi.stubGlobal("fetch", createFetch());
    vi.stubGlobal("SpeechRecognition", MockSpeechRecognition);
    renderScreen();
    fireEvent.click(screen.getByRole("button", { name: "Record question" }));
    const recognition = MockSpeechRecognition.last;
    expect(recognition).not.toBeNull();
    act(() => {
      recognition?.onend?.();
    });
    expect(screen.getByRole("button", { name: "Record question" })).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Record question" }));
    act(() => {
      MockSpeechRecognition.last?.onerror?.();
    });
    expect(await screen.findByText("Not available right now.")).toBeDefined();
    expect(screen.getByRole("button", { name: "Record question" })).toBeDefined();
  });

  test("speaking shows a status and Stop ends it; onend clears it too", async () => {
    const speak = vi.fn();
    const cancel = vi.fn();
    vi.stubGlobal("fetch", createFetch());
    vi.stubGlobal("SpeechSynthesisUtterance", MockUtterance);
    vi.stubGlobal("speechSynthesis", { speak, cancel, getVoices: () => [{ lang: "en-US" }] });
    renderScreen();
    fireEvent.click(screen.getByRole("button", { name: "Voice output off" }));
    fireEvent.click(screen.getByRole("button", { name: "What is the Altman Z-Score?" }));
    await screen.findByText("Synthetic answer text.");
    expect(screen.getByText("Reading the answer aloud…")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Stop reading aloud" }));
    expect(cancel).toHaveBeenCalled();
    expect(screen.queryByText("Reading the answer aloud…")).toBeNull();
    // Speak again, then let the utterance end on its own.
    fireEvent.click(screen.getByRole("button", { name: "What is the Altman Z-Score?" }));
    await screen.findByText("Synthetic answer text.");
    expect(screen.getByText("Reading the answer aloud…")).toBeDefined();
    const second = speak.mock.calls[1][0] as MockUtterance;
    act(() => {
      second.onend?.();
    });
    expect(screen.queryByText("Reading the answer aloud…")).toBeNull();
  });

  test("turning voice output off cancels speech", async () => {
    const speak = vi.fn();
    const cancel = vi.fn();
    vi.stubGlobal("fetch", createFetch());
    vi.stubGlobal("SpeechSynthesisUtterance", MockUtterance);
    vi.stubGlobal("speechSynthesis", { speak, cancel, getVoices: () => [{ lang: "en-US" }] });
    renderScreen();
    fireEvent.click(screen.getByRole("button", { name: "Voice output off" }));
    fireEvent.click(screen.getByRole("button", { name: "What is the Altman Z-Score?" }));
    await screen.findByText("Synthetic answer text.");
    expect(speak).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Voice output on" }));
    expect(cancel).toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Voice output off" })).toBeDefined();
  });

  test("voice output reads the answer aloud when on", async () => {
    const speak = vi.fn();
    const cancel = vi.fn();
    vi.stubGlobal("fetch", createFetch());
    vi.stubGlobal("SpeechSynthesisUtterance", MockUtterance);
    vi.stubGlobal("speechSynthesis", { speak, cancel, getVoices: () => [{ lang: "en-US" }] });
    renderScreen();
    fireEvent.click(screen.getByRole("button", { name: "Voice output off" }));
    expect(screen.getByRole("button", { name: "Voice output on" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "What is the Altman Z-Score?" }));
    await screen.findByText("Synthetic answer text.");
    expect(speak).toHaveBeenCalledTimes(1);
    expect((speak.mock.calls[0][0] as MockUtterance).text).toBe("Synthetic answer text.");
  });

  test("with no matching voice it shows the honest notice and speaks nothing", async () => {
    const speak = vi.fn();
    const cancel = vi.fn();
    vi.stubGlobal("fetch", createFetch());
    vi.stubGlobal("SpeechSynthesisUtterance", MockUtterance);
    // Hindi/Arabic voices must never be passed off as the answer language.
    vi.stubGlobal("speechSynthesis", {
      speak,
      cancel,
      getVoices: () => [{ lang: "hi-IN" }, { lang: "ar-SA" }],
    });
    renderScreen();
    fireEvent.click(screen.getByRole("button", { name: "Voice output off" }));
    fireEvent.click(screen.getByRole("button", { name: "What is the Altman Z-Score?" }));
    await screen.findByText("Synthetic answer text.");
    expect(
      screen.getByText(
        "No English voice is available on this device, so the answer will not be read aloud. You can still read it on screen.",
      ),
    ).toBeDefined();
    expect(speak).not.toHaveBeenCalled();
  });

  test("Urdu answers are not read aloud without an Urdu voice", async () => {
    const speak = vi.fn();
    const cancel = vi.fn();
    vi.stubGlobal("fetch", createFetch());
    vi.stubGlobal("SpeechSynthesisUtterance", MockUtterance);
    vi.stubGlobal("speechSynthesis", {
      speak,
      cancel,
      getVoices: () => [{ lang: "en-US" }, { lang: "hi-IN" }],
    });
    await i18n.changeLanguage("ur");
    try {
      renderScreen();
      fireEvent.click(screen.getByRole("button", { name: "آواز والا جواب آف" }));
      fireEvent.click(screen.getByRole("button", { name: "آلٹمین زیڈ اسکور کیا ہے؟" }));
      await screen.findByText("Synthetic answer text.");
      expect(
        screen.getByText(
          "اس ڈیوائس پر اردو آواز دستیاب نہیں ہے، اس لیے جواب سنایا نہیں جائے گا۔ آپ جواب اسکرین پر پڑھ سکتے ہیں۔",
        ),
      ).toBeDefined();
      expect(speak).not.toHaveBeenCalled();
    } finally {
      await i18n.changeLanguage("en");
    }
  });

  test("long answers are spoken in sentence chunks with the matched voice", async () => {
    const speak = vi.fn();
    const cancel = vi.fn();
    const sentence = "This synthetic sentence explains one verified figure in plain words.";
    const longAnswer = Array.from({ length: 10 }, () => sentence).join(" ");
    vi.stubGlobal("fetch", createFetch({ answerText: longAnswer }));
    vi.stubGlobal("SpeechSynthesisUtterance", MockUtterance);
    vi.stubGlobal("speechSynthesis", {
      speak,
      cancel,
      getVoices: () => [{ lang: "en-GB" }],
    });
    renderScreen();
    fireEvent.click(screen.getByRole("button", { name: "Voice output off" }));
    fireEvent.click(screen.getByRole("button", { name: "What is the Altman Z-Score?" }));
    await screen.findByText(longAnswer);
    expect(speak.mock.calls.length).toBeGreaterThan(1);
    const utterances = speak.mock.calls.map(([utterance]) => utterance as MockUtterance);
    for (const utterance of utterances) {
      expect(utterance.text.length).toBeLessThanOrEqual(180);
      expect(utterance.lang).toBe("en-US");
      expect(utterance.voice?.lang).toBe("en-GB");
    }
    expect(utterances.map((utterance) => utterance.text).join(" ")).toBe(longAnswer);
  });

  test("voices arriving via voiceschanged are used for read-aloud", async () => {
    const speak = vi.fn();
    const cancel = vi.fn();
    let voices: { lang: string }[] = [];
    const holder: { listener: (() => void) | null } = { listener: null };
    vi.stubGlobal("fetch", createFetch());
    vi.stubGlobal("SpeechSynthesisUtterance", MockUtterance);
    vi.stubGlobal("speechSynthesis", {
      speak,
      cancel,
      getVoices: () => voices,
      addEventListener: (_type: string, fn: () => void) => {
        holder.listener = fn;
      },
      removeEventListener: vi.fn(),
    });
    renderScreen();
    fireEvent.click(screen.getByRole("button", { name: "Voice output off" }));
    fireEvent.click(screen.getByRole("button", { name: "What is the Altman Z-Score?" }));
    await screen.findByText("Synthetic answer text.");
    expect(speak).not.toHaveBeenCalled();
    voices = [{ lang: "en-US" }];
    await act(async () => {
      holder.listener?.();
    });
    expect(speak).toHaveBeenCalledTimes(1);
    expect((speak.mock.calls[0][0] as MockUtterance).text).toBe("Synthetic answer text.");
  });

  test("browser speech recognition disclosure is shown before recording", async () => {
    vi.stubGlobal("fetch", createFetch());
    vi.stubGlobal("SpeechRecognition", MockSpeechRecognition);
    renderScreen();
    // Per-path honesty: with browser recognition, audio goes to the
    // browser maker — said before the user records, not after.
    expect(screen.getByText(/sends your audio to your browser's maker/)).toBeDefined();
    expect(screen.queryByText(/sent to Groq Whisper/)).toBeNull();
  });

  test("a chunk error does not hide Stop while later chunks remain", async () => {
    const speak = vi.fn();
    const cancel = vi.fn();
    const sentence = "This synthetic sentence explains one verified figure in plain words.";
    const longAnswer = Array.from({ length: 10 }, () => sentence).join(" ");
    vi.stubGlobal("fetch", createFetch({ answerText: longAnswer }));
    vi.stubGlobal("SpeechSynthesisUtterance", MockUtterance);
    vi.stubGlobal("speechSynthesis", { speak, cancel, getVoices: () => [{ lang: "en-US" }] });
    renderScreen();
    fireEvent.click(screen.getByRole("button", { name: "Voice output off" }));
    fireEvent.click(screen.getByRole("button", { name: "What is the Altman Z-Score?" }));
    await screen.findByText(longAnswer);
    expect(speak.mock.calls.length).toBeGreaterThan(1);
    const first = speak.mock.calls[0][0] as MockUtterance;
    act(() => {
      first.onerror?.();
    });
    // Still speaking: Stop stays visible until every chunk settles.
    expect(screen.getByRole("button", { name: "Stop reading aloud" })).toBeDefined();
    for (const [utterance] of speak.mock.calls.slice(1)) {
      act(() => {
        (utterance as MockUtterance).onend?.();
      });
    }
    expect(screen.queryByText("Reading the answer aloud…")).toBeNull();
  });

  test("speech notice lives in a persistent live region", async () => {
    vi.stubGlobal("fetch", createFetch());
    renderScreen();
    const region = document.querySelector('[aria-live="polite"]');
    expect(region).not.toBeNull();
    expect(region?.textContent).toBe("");
  });

  test("language switch clears transcript and speech state", async () => {
    vi.stubGlobal("fetch", createFetch());
    vi.stubGlobal("SpeechRecognition", MockSpeechRecognition);
    renderScreen();
    fireEvent.click(screen.getByRole("button", { name: "Record question" }));
    act(() => {
      MockSpeechRecognition.last?.onresult?.({
        results: [[{ transcript: "Synthetic spoken question?" }]],
      });
      MockSpeechRecognition.last?.onend?.();
    });
    expect(await screen.findByLabelText("Transcript")).toBeDefined();
    await act(async () => {
      await i18n.changeLanguage("ur");
    });
    try {
      expect(screen.queryByLabelText("نقل")).toBeNull();
    } finally {
      await act(async () => {
        await i18n.changeLanguage("en");
      });
    }
  });
});
