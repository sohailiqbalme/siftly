import type { FormEvent, RefObject } from "react";
import { useTranslation } from "react-i18next";
import type { ApiError } from "../../api/client";
import { Icon } from "../../components/Icon";
import { ErrorState } from "../../components/ScreenStates";
import { speechRecognitionConstructor } from "./speechRecognition";

/**
 * Question composer: starter questions, the ask form with voice
 * record / read-aloud toggles and per-path audio disclosure, the
 * speaking row, the persistent speech-notice live region, the
 * editable transcript box, voice errors and the guardrails line.
 */
export function AssistantComposer({
  standalone = false,
  question,
  setQuestion,
  inputRef,
  sending,
  handleSubmit,
  send,
  recording,
  handleVoiceButton,
  voiceOn,
  toggleVoice,
  transcribing,
  speaking,
  stopSpeaking,
  speechNotice,
  transcript,
  setTranscript,
  voiceError,
}: {
  /** No company selected: educational starters and placeholder. */
  standalone?: boolean;
  question: string;
  setQuestion: (question: string) => void;
  inputRef: RefObject<HTMLInputElement | null>;
  sending: boolean;
  handleSubmit: (event: FormEvent) => void;
  send: (text: string) => void;
  recording: boolean;
  handleVoiceButton: () => void;
  voiceOn: boolean;
  toggleVoice: () => void;
  transcribing: boolean;
  speaking: boolean;
  stopSpeaking: () => void;
  speechNotice: string | null;
  transcript: string | null;
  setTranscript: (transcript: string | null) => void;
  voiceError: ApiError | null;
}) {
  const { t, i18n } = useTranslation();
  const starters = standalone
    ? [
        t("assistant.starterStandalone1"),
        t("assistant.starterStandalone2"),
        t("assistant.starterStandalone3"),
      ]
    : [t("assistant.starter1"), t("assistant.starter2"), t("assistant.starter3")];
  return (
    <>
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
            placeholder={t(
              standalone
                ? "assistant.questionPlaceholderStandalone"
                : "assistant.questionPlaceholder",
            )}
            maxLength={1000}
          />
        </div>
        <div className="row">
          <button type="submit" className="btn-accent" disabled={sending || question.trim() === ""}>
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
    </>
  );
}
