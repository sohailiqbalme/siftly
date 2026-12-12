import { describe, expect, test } from "vitest";
import { sourceConfigFromHealth, sourceStatusFor } from "./sourceStatus";

describe("sourceStatusFor", () => {
  test("unknown configuration: only keyless EDGAR is live", () => {
    const config = new Map<string, boolean>();
    expect(sourceStatusFor("edgar", config)).toBe("live");
    for (const id of ["price", "macro", "llm", "voice"]) {
      expect(sourceStatusFor(id, config)).toBe("builtKeyNeeded");
    }
    for (const id of ["ownership13f", "insiderForm4", "headlineTone"]) {
      expect(sourceStatusFor(id, config)).toBe("planned");
    }
  });

  test("configured reads live, unconfigured reads built-key-needed", () => {
    const config = new Map([
      ["price", true],
      ["llm", false],
    ]);
    expect(sourceStatusFor("price", config)).toBe("live");
    expect(sourceStatusFor("llm", config)).toBe("builtKeyNeeded");
  });
});

describe("sourceConfigFromHealth", () => {
  test("reads nested sources/config shapes and status strings", () => {
    const config = sourceConfigFromHealth({
      status: "ok",
      sources: { price: true, llm: { configured: false }, voice: "configured" },
    });
    expect(config.get("price")).toBe(true);
    expect(config.get("llm")).toBe(false);
    expect(config.get("voice")).toBe(true);
  });

  test("a part reporting not-configured keeps the card honest (BEA key)", () => {
    const config = sourceConfigFromHealth({ sources: { bls: true, bea: false, treasury: true } });
    expect(config.get("macro")).toBe(false);
  });

  test("garbage payloads determine nothing", () => {
    expect(sourceConfigFromHealth(null).size).toBe(0);
    expect(sourceConfigFromHealth({ status: "ok" }).size).toBe(0);
    expect(sourceConfigFromHealth("ok").size).toBe(0);
  });
});
