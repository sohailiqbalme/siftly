import { useEffect, useRef, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { normalizeLanguage } from "@siftly/i18n";
import {
  ApiError,
  askAssistant,
  getAssistantHistory,
  getPeers,
  transcribeVoice,
  type AssistantAnswerWithFlag,
} from "../../api/client";
import type { HistoryEntry, PeerMetric } from "../../api/types";
import { EvidenceChip } from "../../components/EvidenceChip";
import { formatIsoDate } from "../../components/formatDate";
import { formatMetricValue, metricSlug } from "../../components/metricGuide";
import { MetricGuide } from "../../components/FigureGuide";
import { plainDisplayText } from "../../components/plainText";
import { Icon } from "../../components/Icon";
import { ErrorState, LoadingSkeleton } from "../../components/ScreenStates";
import { chunkTextForSpeech, resolveVoice } from "./speechOutput";

type ChatStatus = "loading" | "done" | "error";

/** Voice recording caps. PROVISIONAL (decision D75, supervisor to
 * confirm): the mechanism is fixed, the values are not final. */
const VOICE_MAX_SECONDS = 120;
const VOICE_MAX_BLOB_BYTES = 5 * 1024 * 1024;

interface ChatEntry {
  id: number;
  question: string;
  status: ChatStatus;
  answer: AssistantAnswerWithFlag | null;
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
 * fixed advice reply — the company's verified figures from getPeers.
 * The advice reply carries the explicit isAdvice flag and never shows
 * the verifier badge: it verified no figures. */
function AnswerBlock({
  answer,
  peers,
}: {
  answer: AssistantAnswerWithFlag;
  peers: PeerMetric[] | null;
}) {
  const { t, i18n } = useTranslation();
  const showVerified = answer.isAdvice || !answer.verifierPassed;
  const verified = (peers ?? []).filter(isVerifiedMetric);
  return (
    <div className="stack">
      <p>{plainDisplayText(answer.text)}</p>
      {answer.figures.length > 0 ? (
        <details>
          <summary>{t("assistant.citationsHeading")}</summary>
          <div className="row">
            {answer.figures.map((figure, index) => (
              <EvidenceChip
                key={`${figure.source}-${index}`}
                source={figure.source}
                filedDate={figure.filedDate}
              />
            ))}
          </div>
        </details>
      ) : null}
      {answer.isAdvice ? null : (
        <p>
          <span className="verifier-badge">
            <Icon name="check" size={14} />
            {answer.verifierPassed ? t("company.verifierPassed") : t("company.verifierFailed")}
          </span>
        </p>
      )}
      {showVerified && verified.length > 0 ? (
        <div className="stack">
          {verified.map((metric) => (
            <div key={metric.metric} className="stack">
              <p>
                <span>
                  {metricSlug(metric.metric)
                    ? t(`figures.metrics.${metricSlug(metric.metric)}.name`)
                    : plainDisplayText(metric.label)}
                  :{" "}
                </span>
                <span className="number">
                  <bdi>
                    {formatMetricValue(metric.metric, metric.companyValue, metric.unit ?? "", {
                      language: i18n.language,
                      scoreLabel: (v, max) => t("figures.scoreOf", { value: v, max }),
                    })}
                  </bdi>
                </span>
              </p>
              {metric.periodEnd ? (
                <p className="small muted">
                  {t("figures.periodEnded", {
                    date: formatIsoDate(metric.periodEnd, i18n.language),
                  })}
                </p>
              ) : null}
              <MetricGuide metricId={metric.metric} />
            </div>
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
  const [speaking, setSpeaking] = useState(false);
  // Honest read-aloud notice (e.g. no Urdu voice on this device): shown
  // instead of speaking with a wrong-language voice. It lives in a
  // persistent live region (below) so it is announced reliably even
  // when it appears after an async voice-list wait.
  const [speechNotice, setSpeechNotice] = useState<string | null>(null);
  // True while a recording is being transcribed (Groq path). The
  // transcript then lands in the editable transcript box; nothing is
  // asked until the user sends it.
  const [transcribing, setTranscribing] = useState(false);
  const nextId = useRef(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const recordingTimerRef = useRef<number | undefined>(undefined);
  // Why the recorder stopped: the user, the duration cap, or the size cap.
  const stopReasonRef = useRef<"user" | "cap" | "oversize" | "discard">("user");
  const audioChunksRef = useRef<Blob[]>([]);
  const peersFetchedRef = useRef(false);
  const voiceOnRef = useRef(false);
  // Bumped on every speak/stop so a late voiceschanged resolution from
  // an earlier answer never starts speaking after the user moved on.
  const speakTokenRef = useRef(0);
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
  }, [ticker]);

  // A new company or a language switch clears every speech artefact of
  // the old context: recording, transcript, notices, read-aloud. The
  // chat itself is only cleared by the ticker effect above.
  useEffect(() => {
    setTranscript(null);
    setVoiceError(null);
    setSpeechNotice(null);
    setTranscribing(false);
    speakTokenRef.current += 1;
    window.speechSynthesis?.cancel();
    setSpeaking(false);
    if (recognitionRef.current) {
      recognitionRef.current.stop();
      recognitionRef.current = null;
    }
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      stopReasonRef.current = "discard";
      recorderRef.current.stop();
    }
    setRecording(false);
  }, [ticker, language]);

  const speak = (text: string) => {
    if (!voiceOnRef.current) return;
    const synth = window.speechSynthesis;
    if (!synth || typeof synth.getVoices !== "function") {
      setSpeechNotice(t("voice.unavailable"));
      return;
    }
    speakTokenRef.current += 1;
    const token = speakTokenRef.current;
    setSpeechNotice(null);
    synth.cancel();
    const speakWithVoice = (voice: SpeechSynthesisVoice | null) => {
      if (token !== speakTokenRef.current || !voiceOnRef.current) return;
      if (voice === null) {
        // Honest detection: never read Urdu with a Hindi/Arabic/English
        // voice (or English with a non-English one) and call it support.
        setSpeaking(false);
        setSpeechNotice(t(language === "ur" ? "voice.noUrduVoice" : "voice.noEnglishVoice"));
        return;
      }
      const chunks = chunkTextForSpeech(text);
      if (chunks.length === 0) return;
      setSpeaking(true);
      // A chunk error must not hide Stop while later chunks are still
      // queued: speaking clears only when every chunk has ended or
      // errored (or the user stops, which cancels the queue).
      let remaining = chunks.length;
      const chunkDone = () => {
        remaining -= 1;
        if (remaining <= 0 && token === speakTokenRef.current) setSpeaking(false);
      };
      chunks.forEach((chunk) => {
        const utterance = new SpeechSynthesisUtterance(chunk);
        utterance.voice = voice;
        utterance.lang = language === "ur" ? "ur-PK" : "en-US";
        utterance.onend = chunkDone;
        utterance.onerror = chunkDone;
        synth.speak(utterance);
      });
    };
    // Always wait for voiceschanged (with timeout) before declaring
    // there is no matching voice: the first list is often empty or
    // partial, and an Urdu voice can arrive a moment later.
    void resolveVoice(synth, language).then(speakWithVoice);
  };

  const stopSpeaking = () => {
    speakTokenRef.current += 1;
    window.speechSynthesis?.cancel();
    setSpeaking(false);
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
    recognition.onerror = () => {
      setRecording(false);
      setVoiceError(new ApiError({ code: "not_available", message: "" }, 0));
    };
    recognitionRef.current = recognition;
    recognition.start();
    setRecording(true);
  };

  /**
   * Groq path, transcribe-first: the recording is sent for
   * transcription only, the transcript lands in the editable box, and
   * the question is asked (through askAssistant, advice guard and
   * all) only when the user sends it. Audio is never re-sent blindly:
   * a transcription failure asks the user to record again or type.
   */
  const transcribeRecording = async (blob: Blob) => {
    if (ticker === null) return;
    // PROVISIONAL cap (decision D75): reject oversized audio before
    // base64-encoding it.
    if (blob.size > VOICE_MAX_BLOB_BYTES) {
      setVoiceError(new ApiError({ code: "not_available", message: t("voice.audioTooLarge") }, 0));
      return;
    }
    const base64 = await blobToBase64(blob);
    if (base64 === null) {
      setVoiceError(
        new ApiError({ code: "not_available", message: t("voice.transcriptError") }, 0),
      );
      return;
    }
    setTranscribing(true);
    try {
      const text = await transcribeVoice(base64, language);
      setTranscript(text);
    } catch (err) {
      setVoiceError(
        err instanceof ApiError
          ? err
          : new ApiError({ code: "not_available", message: t("voice.transcriptError") }, 0),
      );
    } finally {
      setTranscribing(false);
    }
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
      let audioBytes = 0;
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          audioChunksRef.current.push(event.data);
          audioBytes += event.data.size;
          // Stop early once the cap is passed instead of letting chunks
          // accumulate unbounded in memory.
          if (audioBytes > VOICE_MAX_BLOB_BYTES && recorder.state !== "inactive") {
            stopReasonRef.current = "oversize";
            recorder.stop();
          }
        }
      };
      recorder.onstop = () => {
        window.clearTimeout(recordingTimerRef.current);
        stream.getTracks().forEach((track) => track.stop());
        setRecording(false);
        if (stopReasonRef.current === "cap") {
          stopReasonRef.current = "user";
          setVoiceError(
            new ApiError({ code: "not_available", message: t("voice.recordingTooLong") }, 0),
          );
          return;
        }
        if (stopReasonRef.current === "oversize") {
          stopReasonRef.current = "user";
          setVoiceError(
            new ApiError({ code: "not_available", message: t("voice.audioTooLarge") }, 0),
          );
          return;
        }
        if (stopReasonRef.current === "discard") {
          stopReasonRef.current = "user";
          return;
        }
        // Transcribe-first: audio goes for transcription only; the
        // editable transcript is what the user reviews and sends.
        void transcribeRecording(new Blob(audioChunksRef.current));
      };
      recorderRef.current = recorder;
      recorder.start();
      setRecording(true);
      // PROVISIONAL cap (decision D75): stop the recorder after the
      // capped duration; the stop handler reports the cap.
      recordingTimerRef.current = window.setTimeout(() => {
        if (recorderRef.current && recorderRef.current.state !== "inactive") {
          stopReasonRef.current = "cap";
          recorderRef.current.stop();
        }
      }, VOICE_MAX_SECONDS * 1000);
    } catch {
      setVoiceError(new ApiError({ code: "not_available", message: "" }, 0));
    }
  };

  const handleVoiceButton = () => {
    setVoiceError(null);
    if (recording) {
      window.clearTimeout(recordingTimerRef.current);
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
      stopSpeaking();
      setSpeechNotice(null);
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
      <div className="page-head">
        <h1 className="screen-heading">
          <Icon name="document" /> {t("assistant.heading")}
          {companyName ? ` — ${companyName}` : null}
        </h1>
        <p className="muted">{t("assistant.subheading")}</p>
      </div>
      <div className="assistant-layout">
        <aside className="panel" aria-label={t("assistant.historyHeading")}>
          <h2 tabIndex={-1} data-retry-focus="assistant-history">
            {t("assistant.historyHeading")}
          </h2>
          {historyLoading ? <LoadingSkeleton lines={3} label={t("common.loading")} /> : null}
          {historyError ? (
            <ErrorState
              message={historyError.displayMessage(t, i18n.language)}
              requestId={historyError.requestId}
              retryLabel={t("common.retry")}
              onRetry={() => loadHistory(true)}
              retryFocusKey="assistant-history"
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
                  <AnswerBlock answer={entry.answer} peers={peers} />
                </div>
              ) : null}
            </article>
          ))}
          <div className="glass-panel stack">
            <h2>{t("assistant.starterHeading")}</h2>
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
                maxLength={1000}
              />
            </div>
            <div className="row">
              <button
                type="submit"
                className="btn-accent"
                disabled={sending || question.trim() === ""}
              >
                {t("assistant.askButton")}
              </button>
              <button
                type="button"
                className="pill"
                onClick={handleVoiceButton}
                aria-pressed={recording}
                disabled={sending}
              >
                <Icon name="microphone" /> {recording ? t("voice.stop") : t("voice.record")}
              </button>
              <button type="button" className="pill" onClick={toggleVoice} aria-pressed={voiceOn}>
                <Icon name={voiceOn ? "stop" : "play"} />{" "}
                {voiceOn ? t("assistant.voiceOn") : t("assistant.voiceOff")}
              </button>
            </div>
            {/* Per-path disclosure, shown honestly before recording:
                browser speech recognition sends audio to the browser
                maker; the recorder path sends it to Groq Whisper. */}
            <p className="muted small">
              {speechRecognitionConstructor() !== null
                ? t("voice.browserDisclosure")
                : t("voice.audioDisclosure")}
            </p>
            {recording ? (
              <p role="status" className="muted">
                {t("voice.recording")}
              </p>
            ) : null}
            {transcribing ? (
              <p role="status" className="muted">
                {t("voice.transcribing")}
              </p>
            ) : null}
          </form>
          {speaking ? (
            <div className="row">
              <p role="status">{t("assistant.speaking")}</p>
              <button type="button" onClick={stopSpeaking}>
                {t("voice.stopSpeaking")}
              </button>
            </div>
          ) : null}
          {/* Persistent live region: always in the DOM so a notice
              that arrives asynchronously is announced reliably. */}
          <div className="panel" aria-live="polite" aria-atomic="true">
            {speechNotice ? <p>{speechNotice}</p> : null}
          </div>
          {transcript !== null ? (
            <div className="panel">
              <div className="field">
                <label htmlFor="assistant-transcript">{t("voice.transcriptHeading")}</label>
                <input
                  id="assistant-transcript"
                  type="text"
                  value={transcript}
                  maxLength={1000}
                  onChange={(event) => setTranscript(event.target.value)}
                />
              </div>
              <div className="row">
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
                <button type="button" onClick={() => setTranscript(null)}>
                  {t("voice.discardRecording")}
                </button>
              </div>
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
