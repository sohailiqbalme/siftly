import { useEffect, useRef, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { normalizeLanguage } from "@siftly/i18n";
import {
  ApiError,
  askAssistant,
  deleteAssistantHistoryEntry,
  getAssistantHistory,
  getPeers,
  type AssistantAnswerWithFlag,
} from "../../api/client";
import type { AssistantConversationContext, HistoryEntry, PeerMetric } from "../../api/types";
import { EvidenceDrawer, type EvidenceTraceDetail } from "../../components/EvidenceDrawer";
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
 * Assistant chat (FE-06 reference screen #5):
 * History rail on left, readable answer column in center, source/claim
 * inspector on right, plus a visible Stop waiting control for pending asks.
 * Without a selected company the composer stays enabled: questions go
 * to the standalone assistant (definitions, methodology, product help)
 * and a company-specific question honestly asks for a company first.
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
  initialQuestion?: string;
}) {
  const { t, i18n } = useTranslation();
  const language = normalizeLanguage(i18n.language);
  const [question, setQuestion] = useState("");
  const [entries, setEntries] = useState<ChatEntry[]>([]);
  const [sending, setSending] = useState(false);
  const [stoppedNote, setStoppedNote] = useState(false);
  const [selectedEntryId, setSelectedEntryId] = useState<number | null>(null);
  const [drawerDetail, setDrawerDetail] = useState<EvidenceTraceDetail | null>(null);
  const [history, setHistory] = useState<HistoryEntry[] | null>(null);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState<ApiError | null>(null);
  const [peers, setPeers] = useState<PeerMetric[] | null>(null);
  const [conversation, setConversation] = useState<AssistantConversationContext | null>(null);
  const nextId = useRef(0);
  const activeRequestId = useRef<number | null>(null);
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
  } = useVoiceInput({ language });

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
    loadHistory(true);
  }, [ticker]);

  useEffect(() => {
    peersFetchedRef.current = false;
    activeRequestId.current = null;
    setPeers(null);
    setConversation(null);
    setEntries([]);
    setSelectedEntryId(null);
    setStoppedNote(false);
    setQuestion("");
  }, [ticker]);

  useEffect(() => {
    resetVoiceInput();
    resetSpeechOutput();
  }, [ticker, language, resetVoiceInput, resetSpeechOutput]);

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
    const askLanguage = normalizeLanguage(i18n.language);
    activeRequestId.current = entryId;
    setStoppedNote(false);
    try {
      // Once a thread exists, the backend carried context (switch /
      // clear / compare / follow-up) decides the company; resending
      // the originally selected ticker would switch it back.
      const answer = await askAssistant(
        text,
        askLanguage,
        conversation ? undefined : (ticker ?? undefined),
        conversation?.conversationId,
      );
      if (answer.conversation) setConversation(answer.conversation);
      if (activeRequestId.current !== entryId) return;
      setEntries((prev) =>
        prev.map((entry) =>
          entry.id === entryId ? { ...entry, status: "done", answer, error: null } : entry,
        ),
      );
      setSelectedEntryId(entryId);
      if (answer.isAdvice || !answer.verifierPassed) {
        void ensurePeers();
      }
      speak(answer.text);
      void getAssistantHistory().then(
        (loaded) => setHistory(loaded),
        () => undefined,
      );
    } catch (err) {
      if (activeRequestId.current !== entryId) return;
      setEntries((prev) =>
        prev.map((entry) =>
          entry.id === entryId
            ? { ...entry, status: "error", error: err instanceof ApiError ? err : null }
            : entry,
        ),
      );
    } finally {
      if (activeRequestId.current === entryId) {
        activeRequestId.current = null;
        setSending(false);
      }
    }
  };

  const send = (text: string) => {
    const trimmed = text.trim();
    if (trimmed === "" || sending) return;
    const id = nextId.current;
    nextId.current += 1;
    setEntries((prev) => [
      ...prev,
      { id, question: trimmed, status: "loading", answer: null, error: null },
    ]);
    setSelectedEntryId(id);
    setQuestion("");
    setSending(true);
    void runAsk(id, trimmed);
  };

  useEffect(() => {
    if (initialQuestion && initialQuestion !== initialSentRef.current) {
      initialSentRef.current = initialQuestion;
      send(initialQuestion);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialQuestion, ticker]);

  const stopWaiting = () => {
    const stoppedId = activeRequestId.current;
    activeRequestId.current = null;
    setSending(false);
    setStoppedNote(true);
    if (stoppedId !== null) {
      setEntries((prev) =>
        prev.map((item) =>
          item.id === stoppedId && item.status === "loading"
            ? {
                ...item,
                status: "error",
                error: new ApiError({ code: "timeout", message: "" }, 0),
              }
            : item,
        ),
      );
    }
  };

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

  const latestAnswerText =
    [...entries].reverse().find((entry) => entry.answer !== null)?.answer?.text ?? null;
  const inspectedEntry =
    entries.find((entry) => entry.id === selectedEntryId && entry.answer !== null) ??
    [...entries].reverse().find((entry) => entry.answer !== null) ??
    null;

  return (
    <section className="screen" aria-label={t("assistant.heading")}>
      <div className="page-head">
        {ticker !== null ? (
          <div className="row">
            <span className="badge badge-indigo">{ticker}</span>
            {companyName && companyName !== ticker ? <span>{companyName}</span> : null}
          </div>
        ) : null}
        <h1 className="screen-heading">
          <Icon name="message" /> {t("assistant.heading")}
        </h1>
        <p className="muted">{t("assistant.subheading")}</p>
      </div>

      {ticker === null ? (
        <div className="panel stack">
          <p role="status">{t("assistant.noCompany")}</p>
          <div>
            <button type="button" className="btn-accent" onClick={onSelectCompany}>
              <Icon name="search" /> {t("nav.search")}
            </button>
          </div>
        </div>
      ) : null}

      <div className="assistant-three-col">
        <AssistantHistoryPanel
          history={history}
          historyLoading={historyLoading}
          historyError={historyError}
          loadHistory={loadHistory}
          onPickQuestion={(text) => {
            setQuestion(text);
            inputRef.current?.focus();
          }}
          onDeleteEntry={(entryId) => {
            void deleteAssistantHistoryEntry(entryId).then(
              () => loadHistory(false),
              () => loadHistory(false),
            );
          }}
        />

        <div className="stack">
          {conversation ? (
            <div className="panel stack" aria-label={t("assistant.conversationHeading")}>
              <h2 className="panel-heading">{t("assistant.conversationHeading")}</h2>
              <p className="small muted" role="status">
                {t("assistant.contextCompany")}:{" "}
                {conversation.companyLabel ?? t("assistant.noCompany")}
                {conversation.periodYear
                  ? ` · ${t("assistant.contextPeriod")}: ${conversation.periodYear}`
                  : ""}
                {conversation.topic
                  ? ` · ${t("assistant.contextTopic")}: ${conversation.topic}`
                  : ""}
                {` · ${t("assistant.contextAction")}: ${conversation.action}`}
              </p>
              <div className="row">
                <button
                  type="button"
                  className="pill"
                  disabled={sending || conversation.companyId === null}
                  onClick={() => send(t("assistant.clearCompany"))}
                >
                  {t("assistant.clearCompany")}
                </button>
                <button
                  type="button"
                  className="pill"
                  disabled={sending}
                  onClick={() => {
                    setConversation(null);
                    setEntries([]);
                    setSelectedEntryId(null);
                  }}
                >
                  {t("assistant.newConversation")}
                </button>
                <button
                  type="button"
                  className="pill"
                  disabled={sending || conversation.companyId === null}
                  onClick={() => send(t("assistant.lastYearQuestion"))}
                >
                  {t("assistant.lastYearQuestion")}
                </button>
                <button
                  type="button"
                  className="pill"
                  disabled={sending || conversation.companyId === null}
                  onClick={() => send(t("assistant.compareQuestion"))}
                >
                  {t("assistant.compareQuestion")}
                </button>
              </div>
              <p className="small muted">{t("assistant.correctionHint")}</p>
            </div>
          ) : null}
          <div className="panel stack">
            <AssistantComposer
              standalone={ticker === null}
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
            {sending ? (
              <div className="row-between">
                <button type="button" className="pill" onClick={stopWaiting}>
                  {t("assistant.stopWaiting")}
                </button>
              </div>
            ) : null}
            {stoppedNote ? (
              <p role="status" className="small muted">
                {t("assistant.stoppedNotice")}
              </p>
            ) : null}
          </div>

          <div className="stack">
            {entries.map((entry) => (
              <article key={entry.id} className="clay-card stack" aria-label={entry.question}>
                <div className="row-between">
                  <p style={{ margin: 0 }}>
                    <strong>{entry.question}</strong>
                  </p>
                  {entry.answer ? (
                    <button
                      type="button"
                      className="pill"
                      aria-pressed={inspectedEntry?.id === entry.id}
                      onClick={() => setSelectedEntryId(entry.id)}
                    >
                      {t("evidence.heading")}
                    </button>
                  ) : null}
                </div>
                {entry.status === "loading" ? (
                  <p role="status" className="muted">
                    {t("assistant.loading")}
                  </p>
                ) : entry.status === "error" ? (
                  <ErrorState
                    message={
                      entry.error
                        ? entry.error.displayMessage((key: string) => t(key), i18n.language)
                        : t("apiErrors.network_error")
                    }
                    requestId={entry.error?.requestId}
                    retryLabel={t("common.retry")}
                    onRetry={() => retryEntry(entry)}
                  />
                ) : entry.answer !== null ? (
                  <AssistantAnswerBlock
                    answer={entry.answer}
                    peers={peers}
                    onOpenEvidence={(index) => {
                      const figure = entry.answer?.figures[index];
                      if (!figure) return;
                      setSelectedEntryId(entry.id);
                      setDrawerDetail({
                        title: `${ticker ?? t("assistant.heading")} · ${t("assistant.citationsHeading")} #${index + 1}`,
                        source: figure.evidence?.source ?? figure.source,
                        filingOrField:
                          figure.evidence?.filingOrField ??
                          figure.filedDate ??
                          t("analysis.notAvailable"),
                        exactLocation: figure.evidence?.filingOrField ?? null,
                        formula: figure.evidence?.formula ?? null,
                        inputs: figure.evidence?.inputs,
                        sourceUrl: figure.evidence?.sourceUrl ?? null,
                        linkReason: figure.evidence?.linkReason ?? null,
                        periodEnd: figure.filedDate ?? null,
                        statusLabel: entry.answer?.verifierPassed
                          ? t("assistant.evidenceStatusSupported")
                          : t("assistant.evidenceStatusConflicting"),
                        limitation: t("evidence.defaultLimit"),
                      });
                    }}
                  />
                ) : null}
              </article>
            ))}
          </div>
          {entries.some((entry) => entry.answer !== null) ? (
            <div className="panel stack">
              <h2 className="panel-heading">{t("assistant.followUpHeading")}</h2>
              <div className="row">
                {(conversation?.followUps.length
                  ? conversation.followUps
                  : ticker === null
                    ? [
                        t("assistant.followUpStandalone1"),
                        t("assistant.followUpStandalone2"),
                        t("assistant.followUpStandalone3"),
                      ]
                    : [
                        t("assistant.followUpCompany1"),
                        t("assistant.followUpCompany2"),
                        t("assistant.followUpCompany3"),
                      ]
                ).map((followUp) => (
                  <button
                    key={followUp}
                    type="button"
                    className="pill"
                    disabled={sending}
                    onClick={() => send(followUp)}
                  >
                    {followUp}
                  </button>
                ))}
              </div>
            </div>
          ) : null}
        </div>

        <aside
          className="panel stack assistant-inspector"
          aria-label={t("assistant.claimInspectorTitle")}
        >
          <h2 className="panel-heading">{t("assistant.claimInspectorTitle")}</h2>
          {inspectedEntry?.answer ? (
            <>
              <div className="row">
                <span className="badge">
                  {inspectedEntry.answer.isAdvice
                    ? t("assistant.evidenceStatusUnavailable")
                    : inspectedEntry.answer.verifierPassed
                      ? t("assistant.evidenceStatusSupported")
                      : inspectedEntry.answer.figures.length > 0
                        ? t("assistant.evidenceStatusConflicting")
                        : t("assistant.evidenceStatusIncomplete")}
                </span>
              </div>
              {inspectedEntry.answer.figures.length > 0 ? (
                <div className="stack">
                  <p className="tiny">
                    {t("assistant.citationsHeading")} ({inspectedEntry.answer.figures.length})
                  </p>
                  {inspectedEntry.answer.figures.map((fig, idx) => (
                    <button
                      key={`${fig.source}-${idx}`}
                      type="button"
                      className="pill"
                      onClick={() =>
                        setDrawerDetail({
                          title: `${ticker ?? t("assistant.heading")} · ${t("assistant.citationsHeading")} #${idx + 1}`,
                          source: fig.source,
                          filingOrField: fig.filedDate ?? t("analysis.notAvailable"),
                          periodEnd: fig.filedDate ?? null,
                          statusLabel: inspectedEntry.answer?.verifierPassed
                            ? t("assistant.evidenceStatusSupported")
                            : t("assistant.evidenceStatusConflicting"),
                          limitation: t("evidence.defaultLimit"),
                        })
                      }
                    >
                      {t("analysis.viewEvidence")} #{idx + 1}
                    </button>
                  ))}
                </div>
              ) : (
                <p className="small muted">{t("assistant.noCitations")}</p>
              )}
              <p className="small muted">{t("evidence.defaultLimit")}</p>
            </>
          ) : (
            <p className="small muted">{t("assistant.selectClaimHint")}</p>
          )}
        </aside>
      </div>
      {drawerDetail ? (
        <EvidenceDrawer detail={drawerDetail} onClose={() => setDrawerDetail(null)} />
      ) : null}
    </section>
  );
}
