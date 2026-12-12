/**
 * Honest browser text-to-speech helpers (FR-16, free-providers spec §4).
 *
 * Read-aloud uses the device's own `speechSynthesis` voices. A voice is
 * only used when its language really matches the answer language:
 * `ur-PK`/`ur` for Urdu, `en*` for English. Hindi or Arabic voices are
 * never passed off as Urdu — when no matching voice exists the caller
 * shows an honest message and speaks nothing.
 */

export type SpeechLanguage = "en" | "ur";

/** The part of a SpeechSynthesisVoice these helpers need. */
export interface SpeechVoiceLike {
  lang: string;
}

/** The part of SpeechSynthesis these helpers need. */
export interface SpeechSynthesisLike<V extends SpeechVoiceLike = SpeechSynthesisVoice> {
  getVoices: () => V[];
  addEventListener?: (type: "voiceschanged", listener: () => void) => void;
  removeEventListener?: (type: "voiceschanged", listener: () => void) => void;
}

function normalizedLang(lang: string): string {
  return lang.trim().toLowerCase().replace(/_/g, "-");
}

/**
 * Pick a voice whose language matches `language`, or null.
 *
 * Urdu prefers an exact `ur-pk` voice, then any `ur`/`ur-*` voice.
 * English prefers `en-us`, then any `en`/`en-*` voice. A voice for a
 * different language (Hindi, Arabic, ...) is never returned.
 */
export function pickVoice<V extends SpeechVoiceLike>(
  voices: readonly V[],
  language: SpeechLanguage,
): V | null {
  const preferred = language === "ur" ? "ur-pk" : "en-us";
  const exact = voices.find((voice) => normalizedLang(voice.lang) === preferred);
  if (exact) return exact;
  const sameLanguage = voices.find((voice) => {
    const lang = normalizedLang(voice.lang);
    return lang === language || lang.startsWith(`${language}-`);
  });
  return sameLanguage ?? null;
}

/**
 * Resolve a matching voice, waiting briefly for `voiceschanged`.
 *
 * Browsers often return an empty or partial voice list on first call
 * and populate it asynchronously — an English-only list can gain an
 * Urdu voice a moment later. When a matching voice is already known
 * the answer is immediate; otherwise we wait for `voiceschanged`
 * events (re-checking on each) up to `waitMs` before honestly
 * declaring there is no matching voice. Hindi/Arabic voices are
 * never substituted for Urdu.
 */
export function resolveVoice<V extends SpeechVoiceLike>(
  synth: SpeechSynthesisLike<V>,
  language: SpeechLanguage,
  waitMs = 1000,
): Promise<V | null> {
  const immediate = pickVoice(synth.getVoices(), language);
  if (immediate !== null || typeof synth.addEventListener !== "function" || waitMs <= 0) {
    return Promise.resolve(immediate);
  }
  return new Promise((resolve) => {
    let settled = false;
    const finish = (voice: V | null) => {
      if (settled) return;
      settled = true;
      synth.removeEventListener?.("voiceschanged", onVoicesChanged);
      window.clearTimeout(timer);
      resolve(voice);
    };
    const onVoicesChanged = () => {
      const voice = pickVoice(synth.getVoices(), language);
      if (voice !== null) finish(voice);
    };
    const timer = window.setTimeout(() => finish(pickVoice(synth.getVoices(), language)), waitMs);
    synth.addEventListener?.("voiceschanged", onVoicesChanged);
  });
}

/** Longest chunk handed to one utterance; longer answers are split. */
export const SPEECH_CHUNK_MAX_CHARS = 180;

/**
 * Split answer text into sentence-sized chunks for speechSynthesis.
 *
 * Sentence ends include Urdu punctuation (۔ ؟) as well as `. ! ? …`.
 * Short sentences are merged up to the chunk cap; a single over-long
 * sentence is split on spaces. Chunking keeps long answers speaking
 * (some browsers stop long utterances) and lets speech start sooner.
 * The text itself is never changed — joining the chunks with spaces
 * gives the original words in order.
 */
export function chunkTextForSpeech(
  text: string,
  maxChars: number = SPEECH_CHUNK_MAX_CHARS,
): string[] {
  // A non-positive or non-finite cap would loop forever on the hard
  // split below; fall back to the default cap instead.
  const cap =
    Number.isFinite(maxChars) && maxChars >= 1 ? Math.floor(maxChars) : SPEECH_CHUNK_MAX_CHARS;
  const sentences = text
    .split(/(?<=[.!?…۔؟])\s+|\n+/)
    .map((sentence) => sentence.trim())
    .filter((sentence) => sentence !== "");
  const pieces: string[] = [];
  for (const sentence of sentences) {
    if (sentence.length <= cap) {
      pieces.push(sentence);
      continue;
    }
    let current = "";
    for (const word of sentence.split(/\s+/)) {
      if (current !== "" && current.length + 1 + word.length > cap) {
        pieces.push(current);
        current = word;
      } else {
        current = current === "" ? word : `${current} ${word}`;
      }
      // Hard-split an over-long token by code point, never through a
      // surrogate pair. A purely numeric token (a figure, with its
      // decimals/commas) is kept whole even past the cap: splitting
      // a number mid-token would make the voice read a wrong figure.
      while (current.length > cap && !/^[\d.,%+-]+$/.test(current)) {
        const points = Array.from(current);
        let taken = 0;
        let length = 0;
        while (taken < points.length && length + points[taken].length <= cap) {
          length += points[taken].length;
          taken += 1;
        }
        if (taken === 0) taken = 1;
        pieces.push(points.slice(0, taken).join(""));
        current = points.slice(taken).join("");
      }
    }
    if (current !== "") pieces.push(current);
  }
  const chunks: string[] = [];
  for (const piece of pieces) {
    const last = chunks[chunks.length - 1];
    if (last !== undefined && last.length + 1 + piece.length <= cap) {
      chunks[chunks.length - 1] = `${last} ${piece}`;
    } else {
      chunks.push(piece);
    }
  }
  return chunks;
}
