import { useCallback, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { chunkTextForSpeech, resolveVoice } from "./speechOutput";

/**
 * Read-aloud output: speaks a verified answer only with a voice that
 * matches the screen language — never Urdu read by a Hindi/Arabic/
 * English voice (or English by a non-English one) called support.
 * The honest notice lives in the composer's persistent live region.
 */
export function useSpeechOutput(language: "en" | "ur") {
  const { t } = useTranslation();
  const [voiceOn, setVoiceOn] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  // Honest read-aloud notice (e.g. no Urdu voice on this device): shown
  // instead of speaking with a wrong-language voice. It lives in a
  // persistent live region (below) so it is announced reliably even
  // when it appears after an async voice-list wait.
  const [speechNotice, setSpeechNotice] = useState<string | null>(null);
  const voiceOnRef = useRef(false);
  // Bumped on every speak/stop so a late voiceschanged resolution from
  // an earlier answer never starts speaking after the user moved on.
  const speakTokenRef = useRef(0);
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
  const toggleVoice = (latestAnswerText: string | null) => {
    const next = !voiceOn;
    setVoiceOn(next);
    voiceOnRef.current = next;
    if (!next) {
      stopSpeaking();
      setSpeechNotice(null);
      return;
    }
    if (latestAnswerText !== null) speak(latestAnswerText);
  };
  /** Clears every speech artefact of the old context (new company or
   * language switch). */
  const resetSpeechOutput = useCallback(() => {
    setSpeechNotice(null);
    speakTokenRef.current += 1;
    window.speechSynthesis?.cancel();
    setSpeaking(false);
  }, []);
  return {
    voiceOn,
    speaking,
    speechNotice,
    speak,
    stopSpeaking,
    toggleVoice,
    resetSpeechOutput,
  };
}
