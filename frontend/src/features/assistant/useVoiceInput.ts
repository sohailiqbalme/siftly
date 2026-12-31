import { useCallback, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, transcribeVoice } from "../../api/client";
import { speechRecognitionConstructor, type SpeechRecognitionLike } from "./speechRecognition";

/** Voice recording caps. PROVISIONAL (decision D75, supervisor to
 * confirm): the mechanism is fixed, the values are not final. */
const VOICE_MAX_SECONDS = 120;
const VOICE_MAX_BLOB_BYTES = 5 * 1024 * 1024;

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
 * Voice input, transcribe-first: browser speech recognition when the
 * browser offers it, otherwise a capped recording sent for
 * transcription only. Either way the transcript lands in the
 * editable box and nothing is asked until the user sends it.
 */
export function useVoiceInput({ language }: { language: "en" | "ur" }) {
  const { t } = useTranslation();
  const [recording, setRecording] = useState(false);
  const [transcript, setTranscript] = useState<string | null>(null);
  const [voiceError, setVoiceError] = useState<ApiError | null>(null);
  // True while a recording is being transcribed (Groq path). The
  // transcript then lands in the editable transcript box; nothing is
  // asked until the user sends it.
  const [transcribing, setTranscribing] = useState(false);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const recordingTimerRef = useRef<number | undefined>(undefined);
  // Why the recorder stopped: the user, the duration cap, or the size cap.
  const stopReasonRef = useRef<"user" | "cap" | "oversize" | "discard">("user");
  const audioChunksRef = useRef<Blob[]>([]);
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
    // Transcription is company-free; the sent transcript asks either
    // the company assistant or the standalone one.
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
  /** Clears recording and transcript artefacts of the old context
   * (new company or language switch). */
  const resetVoiceInput = useCallback(() => {
    setTranscript(null);
    setVoiceError(null);
    setTranscribing(false);
    if (recognitionRef.current) {
      recognitionRef.current.stop();
      recognitionRef.current = null;
    }
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      stopReasonRef.current = "discard";
      recorderRef.current.stop();
    }
    setRecording(false);
  }, []);
  return {
    recording,
    transcript,
    setTranscript,
    voiceError,
    transcribing,
    handleVoiceButton,
    resetVoiceInput,
  };
}
