import { useEffect, useRef, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { normalizeLanguage } from "@siftly/i18n";
import {
  ApiError,
  askAssistant,
  getAssistantHistory,
  getPeers,
  type AssistantAnswerWithFlag,
} from "../../api/client";
import type { HistoryEntry, PeerMetric } from "../../api/types";
import { Icon } from "../../components/Icon";
import { ErrorState } from "../../components/ScreenStates";
import { AssistantAnswerBlock } from "./AssistantAnswerBlock";
import { AssistantComposer } from "./AssistantComposer";
import { AssistantHistoryPanel } from "./AssistantHistoryPanel";
import { useSpeechOutput } from "./useSpeechOutput";
import { useVoiceInput } from "./useVoiceInput";

type ChatStatus = "loading" | "done" | "error";

interface ChatEntry {
  id: number;
  question: string;
  status: ChatStatus;
  answer: AssistantAnswerWithFlag | null;
  error: ApiError | null;
}

/**
 * Assistant chat (v3 Screen 6): ask a question about one company, see the
 * verified answer with its cited evidence, browse past questions, and ask
 * by voice. Every number comes from the real backend or is not shown.
 *
 * This screen owns the conversation (entries, history, asking); voice
 * input lives in useVoiceInput, read-aloud in useSpeechOutput, and the
 * answer block, history panel and composer are their own components.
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
  const nextId = useRef(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const peersFetchedRef = useRef(false);
  const initialSentRef = useRef<string | null>(null);
  const { voiceOn, speaking, speechNotice, speak, stopSpeaking, toggleVoice, resetSpeechOutput } =
    useSpeechOutput(language);
  const {
    recording,
    transcript,
    setTranscript,
    voiceError,
    transcribing,
    handleVoiceButton,
    resetVoiceInput,
  } = useVoiceInput({ ticker, language });

  const loadHistory = (showLoading: boolean) => {
    if (showLoading) setHistoryLoading(true);
    setHistoryError(null);
    void getAssistantHistory().then(
      (loaded) => {
        setHistory(loaded);
        if (showLoading) setHistoryLoading(false);
      },
      (err: unknown) => {
        setHistoryError(
          err instanceof ApiError ? err : new ApiError({ code: "network_error", message: "" }, 0),
        );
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
  }, [ticker]);

  // A new company or a language switch clears every speech artefact of
  // the old context: recording, transcript, notices, read-aloud. The
  // chat itself is only cleared by the ticker effect above.
  useEffect(() => {
    resetVoiceInput();
    resetSpeechOutput();
  }, [ticker, language, resetVoiceInput, resetSpeechOutput]);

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

  const runAsk = async (entryId: number, text: string) => {
    if (ticker === null) return;
    const askLanguage = normalizeLanguage(i18n.language);
    try {
      const answer = await askAssistant(text, askLanguage, ticker);
      setEntries((prev) =>
        prev.map((entry) =>
          entry.id === entryId ? { ...entry, status: "done", answer, error: null } : entry,
        ),
      );
      if (answer.isAdvice || !answer.verifierPassed) {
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
      { id, question: trimmed, status: "loading", answer: null, error: null },
    ]);
    setQuestion("");
    setSending(true);
    void runAsk(id, trimmed);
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
    void runAsk(entry.id, entry.question);
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    send(question);
  };

  if (ticker === null) {
    return (
      <section className="screen" aria-label={t("assistant.heading")}>
        <div className="page-head">
          <h1 className="screen-heading">
            <Icon name="document" /> {t("assistant.heading")}
          </h1>
        </div>
        <div className="panel">
          <p>{t("assistant.noCompany")}</p>
          <button type="button" className="btn-accent" onClick={onSelectCompany}>
            <Icon name="search" /> {t("nav.search")}
          </button>
        </div>
      </section>
    );
  }

  const latestAnswerText =
    [...entries].reverse().find((entry) => entry.status === "done" && entry.answer !== null)?.answer
      ?.text ?? null;

  return (
    <section className="screen" aria-label={t("assistant.heading")}>
      <div className="page-head">
        <h1 className="screen-heading">
          <Icon name="document" /> {t("assistant.heading")}
          {companyName ? ` — ${companyName}` : null}
        </h1>
        <p className="muted">{t("assistant.subheading")}</p>
      </div>
      <div className="assistant-layout">
        <AssistantHistoryPanel
          history={history}
          historyLoading={historyLoading}
          historyError={historyError}
          loadHistory={loadHistory}
          onPickQuestion={(picked) => {
            setQuestion(picked);
            inputRef.current?.focus();
          }}
        />
        <div className="stack">
          {entries.map((entry) => (
            <article
              key={entry.id}
              className="clay-card stack"
              tabIndex={-1}
              data-retry-focus={`assistant-entry-${entry.id}`}
            >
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
                  retryFocusKey={`assistant-entry-${entry.id}`}
                />
              ) : null}
              {entry.status === "done" && entry.answer ? (
                <div className="chat-bubble-assistant">
                  <AssistantAnswerBlock answer={entry.answer} peers={peers} />
                </div>
              ) : null}
            </article>
          ))}
          <AssistantComposer
            question={question}
            setQuestion={setQuestion}
            inputRef={inputRef}
            sending={sending}
            handleSubmit={handleSubmit}
            send={send}
            recording={recording}
            handleVoiceButton={handleVoiceButton}
            voiceOn={voiceOn}
            toggleVoice={() => toggleVoice(latestAnswerText)}
            transcribing={transcribing}
            speaking={speaking}
            stopSpeaking={stopSpeaking}
            speechNotice={speechNotice}
            transcript={transcript}
            setTranscript={setTranscript}
            voiceError={voiceError}
          />
        </div>
      </div>
    </section>
  );
}
