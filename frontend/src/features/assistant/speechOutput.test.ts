import { describe, expect, test, vi } from "vitest";
import {
  chunkTextForSpeech,
  pickVoice,
  resolveVoice,
  SPEECH_CHUNK_MAX_CHARS,
  type SpeechVoiceLike,
} from "./speechOutput";

function voice(lang: string): SpeechVoiceLike {
  return { lang };
}

describe("pickVoice", () => {
  test("Urdu picks ur-PK first, then any ur voice", () => {
    const voices = [voice("en-US"), voice("ur-IN"), voice("ur-PK")];
    expect(pickVoice(voices, "ur")?.lang).toBe("ur-PK");
    expect(pickVoice([voice("en-US"), voice("ur")], "ur")?.lang).toBe("ur");
    expect(pickVoice([voice("ur_PK")], "ur")?.lang).toBe("ur_PK");
  });

  test("Urdu never falls back to Hindi, Arabic or English voices", () => {
    const voices = [voice("hi-IN"), voice("ar-SA"), voice("en-US"), voice("fa-IR")];
    expect(pickVoice(voices, "ur")).toBeNull();
  });

  test("English picks en-US first, then any en voice, never others", () => {
    expect(pickVoice([voice("en-GB"), voice("en-US")], "en")?.lang).toBe("en-US");
    expect(pickVoice([voice("ur-PK"), voice("en-GB")], "en")?.lang).toBe("en-GB");
    expect(pickVoice([voice("ur-PK"), voice("hi-IN")], "en")).toBeNull();
    expect(pickVoice([], "en")).toBeNull();
  });
});

describe("resolveVoice", () => {
  test("answers immediately when voices are already known", async () => {
    const synth = { getVoices: () => [voice("en-US")] };
    await expect(resolveVoice(synth, "en")).resolves.toEqual({ lang: "en-US" });
    await expect(resolveVoice(synth, "ur")).resolves.toBeNull();
  });

  test("waits for voiceschanged when the list starts empty", async () => {
    let voices: SpeechVoiceLike[] = [];
    const holder: { listener: (() => void) | null } = { listener: null };
    const synth = {
      getVoices: () => voices,
      addEventListener: vi.fn((_type: "voiceschanged", fn: () => void) => {
        holder.listener = fn;
      }),
      removeEventListener: vi.fn(),
    };
    const pending = resolveVoice(synth, "ur");
    expect(synth.addEventListener).toHaveBeenCalledTimes(1);
    voices = [voice("hi-IN"), voice("ur-PK")];
    holder.listener?.();
    await expect(pending).resolves.toEqual({ lang: "ur-PK" });
    expect(synth.removeEventListener).toHaveBeenCalledTimes(1);
  });

  test("gives up honestly after the wait when no voices arrive", async () => {
    vi.useFakeTimers();
    try {
      const synth = {
        getVoices: () => [] as SpeechVoiceLike[],
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      };
      const pending = resolveVoice(synth, "ur", 500);
      vi.advanceTimersByTime(500);
      await expect(pending).resolves.toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });
});

describe("chunkTextForSpeech", () => {
  test("short text stays one chunk, empty text stays empty", () => {
    expect(chunkTextForSpeech("Synthetic answer text.")).toEqual(["Synthetic answer text."]);
    expect(chunkTextForSpeech("   ")).toEqual([]);
  });

  test("long answers split into sentence chunks within the cap", () => {
    const sentence = "This synthetic sentence explains one verified figure in plain words.";
    const text = Array.from({ length: 12 }, () => sentence).join(" ");
    const chunks = chunkTextForSpeech(text);
    expect(chunks.length).toBeGreaterThan(1);
    for (const chunk of chunks) {
      expect(chunk.length).toBeLessThanOrEqual(SPEECH_CHUNK_MAX_CHARS);
    }
    expect(chunks.join(" ")).toBe(text);
  });

  test("Urdu sentence punctuation splits chunks without changing words", () => {
    const sentence = "یہ ایک مصنوعی جملہ ہے جو ایک تصدیق شدہ عدد کی وضاحت کرتا ہے۔";
    const text = Array.from({ length: 10 }, () => sentence).join(" ");
    const chunks = chunkTextForSpeech(text);
    expect(chunks.length).toBeGreaterThan(1);
    for (const chunk of chunks) {
      expect(chunk.length).toBeLessThanOrEqual(SPEECH_CHUNK_MAX_CHARS);
    }
    expect(chunks.join(" ")).toBe(text);
  });

  test("one over-long sentence is split on spaces within the cap", () => {
    const text = Array.from({ length: 80 }, () => "word").join(" ");
    const chunks = chunkTextForSpeech(text, 50);
    expect(chunks.length).toBeGreaterThan(1);
    for (const chunk of chunks) {
      expect(chunk.length).toBeLessThanOrEqual(50);
    }
    expect(chunks.join(" ")).toBe(text);
  });
});
