import { useEffect, useRef, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { normalizeLanguage } from "@siftly/i18n";
import {
  ApiError,
  askAssistant,
  askAssistantByVoice,
  getAssistantHistory,
  getPeers,
} from "../../api/client";
import type { AssistantAnswer, HistoryEntry, PeerMetric } from "../../api/types";
import { EvidenceChip } from "../../components/EvidenceChip";
import { formatNumber } from "../../components/formatNumber";
import { Icon } from "../../components/Icon";
import { ErrorState, LoadingSkeleton } from "../../components/ScreenStates";

type ChatStatus = "loading" | "done" | "error";

interface ChatEntry {
  id: number;
  question: string;
  voiceAudio: string | null;
  status: ChatStatus;
  answer: AssistantAnswer | null;
  error: ApiError | null;
}

/** One peer metric with a computed company value (null values are never
 * shown — the screen lists only metrics that have a value). */
type VerifiedMetric = PeerMetric & { companyValue: number };

function isVerifiedMetric(metric: PeerMetric): metric is VerifiedMetric {
  return metric.companyValue !== null;
}

/** The answer to one question: text, evidence chips for its figures, the
 * verifier badge, and — when the verifier failed or the reply is the
 * fixed advice reply — the company's verified figures from getPeers. */
function AnswerBlock({ answer, peers }: { answer: AssistantAnswer; peers: PeerMetric[] | null }) {
  const { t } = useTranslation();
  const isAdvice = answer.text === t("assistant.adviceReply");
  const showVerified = isAdvice || !answer.verifierPassed;
  const verified = (peers ?? []).filter(isVerifiedMetric);
  return (
    <div className="stack">
      <p>{answer.text}</p>
      {answer.figures.map((figure, index) => (
        <EvidenceChip
          key={`${figure.source}-${index}`}
          source={figure.source}
          filedDate={figure.filedDate}
        />
      ))}
      <p>
        <span
          className={answer.verifierPassed ? "status-dot" : "status-dot-delayed"}
          aria-hidden="true"
        />{" "}
        {answer.verifierPassed ? t("company.verifierPassed") : t("company.verifierFailed")}
      </p>
      {showVerified && verified.length > 0 ? (
        <div className="stack">
          {verified.map((metric) => (
            <p key={metric.metric}>
              <span>{metric.label}: </span>
              <span className="number">{formatNumber(metric.companyValue)}</span>
            </p>
          ))}
        </div>
      ) : null}
    </div>
  );
}

interface SpeechRecognitionResultLike {
  transcript: string;
}

interface SpeechRecognitionEventLike {
  results: ArrayLike<ArrayLike<SpeechRecognitionResultLike>>;
}

interface SpeechRecognitionLike {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onend: (() => void) | null;
  onerror: (() => void) | null;
  start: () => void;
  stop: () => void;
}

type SpeechRecognitionConstructor = new () => SpeechRecognitionLike;

function speechRecognitionConstructor(): SpeechRecognitionConstructor | null {
  const scope = window as unknown as {
    SpeechRecognition?: SpeechRecognitionConstructor;
    webkitSpeechRecognition?: SpeechRecognitionConstructor;
  };
  return scope.SpeechRecognition ?? scope.webkitSpeechRecognition ?? null;
}

function blobToBase64(blob: Blob): Promise<string | null> {
  return new Promise((resolve) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = typeof reader.result === "string" ? reader.result : "";
      const comma = result.indexOf(",");
      resolve(comma === -1 ? null : result.slice(comma + 1));
    };
    reader.onerror = () => resolve(null);
    reader.readAsDataURL(blob);
  });
}

/**
 * Assistant chat (v3 Screen 6): ask a question about one company, see the
 * verified answer with its cited evidence, browse past questions, and ask
 * by voice. Every number comes from the real backend or is not shown.
 */
export function AssistantChatScreen({
  ticker,
  companyName,
  onSelectCompany,
  initialQuestion,
}: {
  ticker: string | null;
  companyName: string | null;
  onSelectCompany: () => void;
  /** A question carried in from another screen (e.g. the Peers question
   * bar): sent once when it arrives, then never again. */
  initialQuestion?: string;
}) {
  const { t, i18n } = useTranslation();
  const language = normalizeLanguage(i18n.language);
  const [question, setQuestion] = useState("");
  const [entries, setEntries] = useState<ChatEntry[]>([]);
  const [sending, setSending] = useState(false);
  const [history, setHistory] = useState<HistoryEntry[] | null>(null);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState<ApiError | null>(null);
  const [peers, setPeers] = useState<PeerMetric[] | null>(null);
  const [voiceOn, setVoiceOn] = useState(false);
  const [recording, setRecording] = useState(false);
  const [transcript, setTranscript] = useState<string | null>(null);
  const [voiceError, setVoiceError] = useState<ApiError | null>(null);
  const nextId = useRef(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const peersFetchedRef = useRef(false);
  const voiceOnRef = useRef(false);
  const initialSentRef = useRef<string | null>(null);

  const loadHistory = (showLoading: boolean) => {
    if (showLoading) setHistoryLoading(true);
    setHistoryError(null);
    void getAssistantHistory().then(
      (loaded) => {
        setHistory(loaded);
        if (showLoading) setHistoryLoading(false);
      },
      (err: unknown) => {
        if (err instanceof ApiError) setHistoryError(err);
        if (showLoading) setHistoryLoading(false);
      },
    );
  };

  useEffect(() => {
    if (ticker !== null) loadHistory(true);
  }, [ticker]);

  useEffect(() => {
    peersFetchedRef.current = false;
    setPeers(null);
    setEntries([]);
    setQuestion("");
    setTranscript(null);
    setVoiceError(null);
  }, [ticker]);

  const speak = (text: string) => {
    if (!voiceOnRef.current) return;
    const synth = window.speechSynthesis;
    if (!synth) return;
    synth.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = language === "ur" ? "ur-PK" : "en-US";
    synth.speak(utterance);
  };

  /** Fetched once per company, only when an answer needs verified figures. */
  const ensurePeers = async () => {
    if (ticker === null || peersFetchedRef.current) return;
    peersFetchedRef.current = true;
    try {
      setPeers(await getPeers(ticker));
    } catch {
      setPeers([]);
    }
  };

  const runAsk = async (entryId: number, text: string, voiceAudio: string | null) => {
    if (ticker === null) return;
    const askLanguage = normalizeLanguage(i18n.language);
    try {
      const answer =
        voiceAudio !== null
          ? await askAssistantByVoice(voiceAudio, askLanguage, ticker)
          : await askAssistant(text, askLanguage, ticker);
      setEntries((prev) =>
        prev.map((entry) =>
          entry.id === entryId ? { ...entry, status: "done", answer, error: null } : entry,
        ),
      );
      if (answer.text === t("assistant.adviceReply") || !answer.verifierPassed) {
        void ensurePeers();
      }
      speak(answer.text);
      void getAssistantHistory().then(
        (loaded) => setHistory(loaded),
        () => undefined,
      );
    } catch (err) {
      setEntries((prev) =>
        prev.map((entry) =>
          entry.id === entryId
            ? { ...entry, status: "error", error: err instanceof ApiError ? err : null }
            : entry,
        ),
      );
    } finally {
      setSending(false);
    }
  };

  const send = (text: string) => {
    const trimmed = text.trim();
    if (trimmed === "" || ticker === null || sending) return;
    const id = nextId.current;
    nextId.current += 1;
    setEntries((prev) => [
      ...prev,
      { id, question: trimmed, voiceAudio: null, status: "loading", answer: null, error: null },
    ]);
    setQuestion("");
    setSending(true);
    void runAsk(id, trimmed, null);
  };

  // A question carried in from another screen is sent once when it
  // arrives; the ref guard stops a re-send on later renders.
  useEffect(() => {
    if (initialQuestion && initialQuestion !== initialSentRef.current && ticker !== null) {
      initialSentRef.current = initialQuestion;
      send(initialQuestion);
    }
    // send is stable enough here.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialQuestion, ticker]);

  const retryEntry = (entry: ChatEntry) => {
    if (sending) return;
    setEntries((prev) =>
      prev.map((item) =>
        item.id === entry.id ? { ...item, status: "loading", error: null, answer: null } : item,
      ),
    );
    setSending(true);
    void runAsk(entry.id, entry.question, entry.voiceAudio);
  };

  const startSpeechRecognition = () => {
    const Constructor = speechRecognitionConstructor();
    if (Constructor === null) return;
    const recognition = new Constructor();
    recognition.lang = language === "ur" ? "ur-PK" : "en-US";
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.onresult = (event) => {
      const result = event.results[0]?.[0];
      if (result) setTranscript(result.transcript);
    };
    recognition.onend = () => setRecording(false);
    recognition.onerror = () => setRecording(false);
    recognitionRef.current = recognition;
    recognition.start();
    setRecording(true);
  };

  const sendVoiceAudio = async (blob: Blob) => {
    if (ticker === null || sending) return;
    const base64 = await blobToBase64(blob);
    if (base64 === null) {
      setVoiceError(new ApiError({ code: "not_available", message: "" }, 0));
      return;
    }
    const id = nextId.current;
    nextId.current += 1;
    setEntries((prev) => [
      ...prev,
      { id, question: "", voiceAudio: base64, status: "loading", answer: null, error: null },
    ]);
    setSending(true);
    await runAsk(id, "", base64);
  };

  const startMediaRecording = async () => {
    const mediaDevices = navigator.mediaDevices;
    if (!mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setVoiceError(new ApiError({ code: "not_available", message: "" }, 0));
      return;
    }
    try {
      const stream = await mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      audioChunksRef.current = [];
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) audioChunksRef.current.push(event.data);
      };
      recorder.onstop = () => {
        stream.getTracks().forEach((track) => track.stop());
        void sendVoiceAudio(new Blob(audioChunksRef.current));
      };
      recorderRef.current = recorder;
      recorder.start();
      setRecording(true);
    } catch {
      setVoiceError(new ApiError({ code: "not_available", message: "" }, 0));
    }
  };

  const handleVoiceButton = () => {
    setVoiceError(null);
    if (recording) {
      if (recognitionRef.current) {
        recognitionRef.current.stop();
      } else if (recorderRef.current && recorderRef.current.state !== "inactive") {
        recorderRef.current.stop();
      }
      setRecording(false);
      return;
    }
    if (speechRecognitionConstructor() !== null) {
      startSpeechRecognition();
      return;
    }
    void startMediaRecording();
  };

  const toggleVoice = () => {
    const next = !voiceOn;
    setVoiceOn(next);
    voiceOnRef.current = next;
    if (!next) {
      window.speechSynthesis?.cancel();
      return;
    }
    const latest = [...entries]
      .reverse()
      .find((entry) => entry.status === "done" && entry.answer !== null);
    if (latest?.answer) speak(latest.answer.text);
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    send(question);
  };

  if (ticker === null) {
    return (
      <section className="screen" aria-label={t("assistant.heading")}>
        <div className="panel">
          <p>{t("assistant.noCompany")}</p>
          <button type="button" className="btn-accent" onClick={onSelectCompany}>
            <Icon name="search" /> {t("nav.search")}
          </button>
        </div>
      </section>
    );
  }

  const starters = [t("assistant.starter1"), t("assistant.starter2"), t("assistant.starter3")];

  return (
    <section className="screen" aria-label={t("assistant.heading")}>
      <h2>
        <Icon name="document" /> {t("assistant.heading")}
        {companyName ? ` — ${companyName}` : null}
      </h2>
      <div className="row">
        <aside className="panel" aria-label={t("assistant.historyHeading")}>
          <h3>{t("assistant.historyHeading")}</h3>
          {historyLoading ? <LoadingSkeleton lines={3} /> : null}
          {historyError ? (
            <ErrorState
              message={historyError.displayMessage(t, i18n.language)}
              requestId={historyError.requestId}
              retryLabel={t("common.retry")}
              onRetry={() => loadHistory(true)}
            />
          ) : null}
          {history !== null && historyError === null && !historyLoading ? (
            history.length === 0 ? (
              <p className="muted">{t("assistant.noHistory")}</p>
            ) : (
              <ul className="stack">
                {history.map((entry) => (
                  <li key={entry.id}>
                    <button
                      type="button"
                      onClick={() => {
                        setQuestion(entry.question);
                        inputRef.current?.focus();
                      }}
                    >
                      {entry.question}
                    </button>
                  </li>
                ))}
              </ul>
            )
          ) : null}
        </aside>
        <div className="stack">
          {entries.map((entry) => (
            <article key={entry.id} className="clay-card stack">
              {entry.question !== "" ? (
                <div className="chat-bubble-user">{entry.question}</div>
              ) : null}
              {entry.status === "loading" ? <p role="status">{t("assistant.loading")}</p> : null}
              {entry.status === "error" && entry.error ? (
                <ErrorState
                  message={entry.error.displayMessage(t, i18n.language)}
                  requestId={entry.error.requestId}
                  retryLabel={t("common.retry")}
                  onRetry={() => retryEntry(entry)}
                />
              ) : null}
              {entry.status === "done" && entry.answer ? (
                <div className="chat-bubble-assistant">
                  <AnswerBlock answer={entry.answer} peers={peers} />
                </div>
              ) : null}
            </article>
          ))}
          <div className="glass-panel stack">
            <h3>{t("assistant.starterHeading")}</h3>
            <div className="pill-row">
              {starters.map((starter) => (
                <button
                  key={starter}
                  type="button"
                  className="pill"
                  onClick={() => {
                    setQuestion(starter);
                    send(starter);
                  }}
                >
                  {starter}
                </button>
              ))}
            </div>
          </div>
          <form onSubmit={handleSubmit} className="glass-panel stack">
            <div className="field">
              <label htmlFor="assistant-question">{t("assistant.questionLabel")}</label>
              <input
                ref={inputRef}
                id="assistant-question"
                type="text"
                value={question}
                onChange={(event) => setQuestion(event.target.value)}
                placeholder={t("assistant.questionPlaceholder")}
              />
            </div>
            <div className="row">
              <button
                type="submit"
                className="btn-accent"
                disabled={sending || question.trim() === ""}
              >
                <Icon name="search" /> {t("assistant.askButton")}
              </button>
              <button
                type="button"
                className="pill"
                onClick={handleVoiceButton}
                aria-pressed={recording}
                disabled={sending}
              >
                <Icon name="microphone" /> {recording ? t("voice.recording") : t("voice.record")}
              </button>
              <button type="button" className="pill" onClick={toggleVoice} aria-pressed={voiceOn}>
                <Icon name={voiceOn ? "stop" : "play"} />{" "}
                {voiceOn ? t("assistant.voiceOn") : t("assistant.voiceOff")}
              </button>
            </div>
          </form>
          {transcript !== null ? (
            <div className="panel">
              <div className="field">
                <label htmlFor="assistant-transcript">{t("voice.transcriptHeading")}</label>
                <input
                  id="assistant-transcript"
                  type="text"
                  value={transcript}
                  onChange={(event) => setTranscript(event.target.value)}
                />
              </div>
              <button
                type="button"
                className="btn-accent"
                onClick={() => {
                  const text = transcript;
                  setTranscript(null);
                  send(text);
                }}
              >
                {t("assistant.sendTranscript")}
              </button>
            </div>
          ) : null}
          {voiceError ? (
            <ErrorState
              message={voiceError.displayMessage(t, i18n.language)}
              requestId={voiceError.requestId}
            />
          ) : null}
          <p className="muted">{t("assistant.guardrails")}</p>
        </div>
      </div>
    </section>
  );
}
