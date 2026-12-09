import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Icon } from "../../components/Icon";
import {
  ApiError,
  askQuestionByVoice,
  fetchHistoryEntry,
  type AssistantAnswer,
  type Company,
} from "../../api/apiClient";
import { ExplainPanel } from "../analysis/ExplainPanel";

/** Voice question flow (FR-18): record a question, send the audio to the
 * assistant, and hear the verified answer. The spoken answer shown is the
 * API's verified text; nothing is transcribed or generated in the browser. */
export function VoicePanel({ company, onBack }: { company: Company; onBack: () => void }) {
  const { t, i18n } = useTranslation();
  const [recording, setRecording] = useState(false);
  const [recordError, setRecordError] = useState("");
  const [answer, setAnswer] = useState<AssistantAnswer | null>(null);
  const [transcript, setTranscript] = useState<string | null>(null);
  const [askError, setAskError] = useState<ApiError | null>(null);
  const [asking, setAsking] = useState(false);
  const [playing, setPlaying] = useState(false);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const chunksRef = useRef<Blob[]>([]);

  const recordingSupported =
    typeof MediaRecorder !== "undefined" &&
    typeof navigator !== "undefined" &&
    typeof navigator.mediaDevices?.getUserMedia === "function";

  const startRecording = async () => {
    setRecordError("");
    setAnswer(null);
    setTranscript(null);
    setAskError(null);
    chunksRef.current = [];
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      recorderRef.current = recorder;
      recorder.ondataavailable = (event: BlobEvent) => {
        if (event.data.size > 0) chunksRef.current.push(event.data);
      };
      recorder.onstop = () => {
        stream.getTracks().forEach((track) => track.stop());
        void sendAudio(new Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" }));
      };
      recorder.start();
      setRecording(true);
    } catch {
      setRecordError(t("voice.notAvailableRecording"));
    }
  };

  const stopRecording = () => {
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
    }
    setRecording(false);
  };

  const sendAudio = async (blob: Blob) => {
    setAsking(true);
    try {
      const base64 = await blobToBase64(blob);
      const data = await askQuestionByVoice(company.company_id, {
        audioBase64: base64,
        language: i18n.language === "ur" ? "ur" : "en",
      });
      setAnswer(data);
      setAsking(false);
      const entry = await fetchHistoryEntry(data.history_id);
      setTranscript(entry.question);
    } catch (err) {
      if (err instanceof ApiError) setAskError(err);
      setAsking(false);
    }
  };

  const stopSpeaking = () => {
    if (typeof window.speechSynthesis !== "undefined") {
      window.speechSynthesis.cancel();
    }
    audioRef.current?.pause();
    setPlaying(false);
  };

  const playAnswer = () => {
    if (!answer) return;
    if (answer.audio_base64) {
      const audio = new Audio(`data:audio/mpeg;base64,${answer.audio_base64}`);
      audioRef.current = audio;
      setPlaying(true);
      audio.onended = () => setPlaying(false);
      audio.onerror = () => setPlaying(false);
      void audio.play().catch(() => setPlaying(false));
      return;
    }
    if (answer.speak_text && typeof window.speechSynthesis !== "undefined") {
      // Cancel anything still queued so repeated taps never stack speech.
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(answer.speak_text);
      utterance.lang = i18n.language === "ur" ? "ur" : "en";
      utterance.onend = () => setPlaying(false);
      utterance.onerror = () => setPlaying(false);
      setPlaying(true);
      window.speechSynthesis.speak(utterance);
      return;
    }
    setRecordError(t("voice.notAvailableSpeech"));
  };

  return (
    <section aria-label={t("voice.heading")}>
      <p>
        <button type="button" onClick={onBack}>
          <Icon name="back" /> {t("common.back")}
        </button>
      </p>
      <h2>
        {t("voice.heading")} — {company.name}
      </h2>
      <p role="note">{t("app.educationalNotice")}</p>

      {!recordingSupported ? <p role="alert">{t("voice.notAvailableRecording")}</p> : null}
      {recording ? (
        <button type="button" onClick={stopRecording}>
          <Icon name="stop" /> {t("voice.stop")}
        </button>
      ) : (
        <button type="button" onClick={() => void startRecording()} disabled={!recordingSupported}>
          <Icon name="microphone" /> {t("voice.record")}
        </button>
      )}
      {recording ? <p role="status">{t("voice.recording")}</p> : null}
      {recordError ? <p role="alert">{recordError}</p> : null}
      {asking ? <p role="status">{t("assistant.loading")}</p> : null}
      {askError ? <p role="alert">{askError.localizedMessage(i18n.language)}</p> : null}

      {transcript !== null ? (
        <div>
          <h3>{t("voice.transcriptHeading")}</h3>
          <p>{transcript}</p>
        </div>
      ) : null}

      {answer !== null ? (
        <>
          <ExplainPanel explanation={answer.answer} />
          {answer.speak_text ? (
            <div>
              <h3>{t("voice.speakTextHeading")}</h3>
              <p>{answer.speak_text}</p>
            </div>
          ) : null}
          {answer.audio_base64 || answer.speak_text ? (
            <>
              <button type="button" onClick={playAnswer} disabled={playing}>
                <Icon name="play" /> {t("voice.playAnswer")}
              </button>{" "}
              {playing ? (
                <button type="button" onClick={stopSpeaking}>
                  <Icon name="stop" /> {t("voice.stopSpeaking")}
                </button>
              ) : null}
            </>
          ) : (
            <p>{t("voice.notAvailableAudio")}</p>
          )}
        </>
      ) : null}
    </section>
  );
}

function blobToBase64(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onloadend = () => {
      const result = reader.result;
      if (typeof result === "string") {
        const comma = result.indexOf(",");
        resolve(comma >= 0 ? result.slice(comma + 1) : result);
      } else {
        reject(new Error("Could not read audio."));
      }
    };
    reader.onerror = () => reject(new Error("Could not read audio."));
    reader.readAsDataURL(blob);
  });
}
