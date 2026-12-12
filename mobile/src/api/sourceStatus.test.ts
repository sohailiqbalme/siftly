import { describe, expect, test } from "vitest";
import { sourceConfigFromHealth, sourceStatusFor } from "./sourceStatus";

describe("sourceStatusFor", () => {
  test("unknown configuration: only keyless EDGAR is live", () => {
    const config = new Map();
    expect(sourceStatusFor("edgar", config)).toBe("live");
    for (const id of ["price", "macro", "llm", "voice"]) {
      expect(sourceStatusFor(id, config)).toBe("builtKeyNeeded");
    }
    expect(sourceStatusFor("headlineTone", config)).toBe("planned");
  });
});

describe("sourceConfigFromHealth", () => {
  test("backend /health shape: macro partial without BEA key, llm one-key live", () => {
    const config = sourceConfigFromHealth({
      status: "ok",
      sources: {
        edgar: { configured: true },
        price: { configured: false, provider: "twelve_data" },
        macro: { configured: false, treasury: true, bls: true, bea: false },
        llm: { configured: true, gemini: true, groq: false },
        voice: { configured: false },
      },
    });
    expect(sourceStatusFor("edgar", config)).toBe("live");
    expect(sourceStatusFor("price", config)).toBe("builtKeyNeeded");
    expect(sourceStatusFor("macro", config)).toBe("partial");
    expect(sourceStatusFor("llm", config)).toBe("live");
    expect(sourceStatusFor("voice", config)).toBe("builtKeyNeeded");
  });

  test("garbage payloads determine nothing", () => {
    expect(sourceConfigFromHealth(null).size).toBe(0);
    expect(sourceConfigFromHealth({ status: "ok" }).size).toBe(0);
  });
});
