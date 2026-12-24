import { describe, expect, test } from "vitest";
import { normalizeMacroReasonCode, parseMacroPayload } from "@siftly/shared";

describe("normalizeMacroReasonCode", () => {
  test("keeps known codes from reason_code, code or a code-like reason", () => {
    expect(normalizeMacroReasonCode({ reason_code: "not_configured" })).toBe("not_configured");
    expect(normalizeMacroReasonCode({ code: "rate_limited" })).toBe("rate_limited");
    expect(normalizeMacroReasonCode({ reason: "no_data" })).toBe("no_data");
    // AUD-013/RM-05 provider states must survive normalisation so the
    // UI can show their specific EN/UR labels, not the generic unknown.
    expect(normalizeMacroReasonCode({ reason_code: "authentication_failed" })).toBe(
      "authentication_failed",
    );
    expect(normalizeMacroReasonCode({ reason_code: "quota_exhausted" })).toBe("quota_exhausted");
  });

  test("never passes an English sentence or env-var name through", () => {
    expect(normalizeMacroReasonCode({ reason: "BEA key not configured." })).toBe("unknown");
    expect(normalizeMacroReasonCode({ reason: "The BEA key is missing" })).toBe("unknown");
    expect(normalizeMacroReasonCode({ reason_code: "some_new_code" })).toBe("unknown");
    expect(normalizeMacroReasonCode({})).toBe("unknown");
  });
});

describe("parseMacroPayload", () => {
  test("maps indicators, unavailable codes, retrieved date and attribution", () => {
    const macro = parseMacroPayload({
      indicators: [
        {
          id: "cpi_yoy",
          source: "BLS",
          value: "2.345",
          unit: "percent",
          period: "2026-11",
          observed_on: "2026-11-30",
          retrieved_at: "2026-12-12T00:00:00Z",
          derived: true,
          attribution: "BLS",
        },
      ],
      unavailable: [{ id: "pce_yoy", source: "BEA", reason_code: "not_configured" }],
      retrieved_on: "2026-12-12",
      attribution: "BLS / BEA / Treasury",
    });
    expect(macro.indicators[0]).toMatchObject({
      id: "cpi_yoy",
      value: "2.345",
      unit: "percent",
      attribution: "BLS",
    });
    expect(macro.unavailable[0].reasonCode).toBe("not_configured");
    expect(macro.retrievedAt).toBe("2026-12-12");
    expect(macro.attribution).toBe("BLS / BEA / Treasury");
  });

  test("fails closed on a malformed payload instead of guessing", () => {
    expect(() => parseMacroPayload(null)).toThrow();
    expect(() => parseMacroPayload({ indicators: "nope" })).toThrow();
    expect(() =>
      parseMacroPayload({ indicators: [{ id: "cpi_yoy", value: "not-a-number" }] }),
    ).toThrow();
    expect(() => parseMacroPayload({ indicators: [{ value: "1.0" }] })).toThrow();
    expect(() => parseMacroPayload({ unavailable: [{ source: "BEA" }] })).toThrow();
  });

  test("missing optional fields stay empty, never invented", () => {
    const macro = parseMacroPayload({
      indicators: [{ id: "treasury_10y", source: "US Treasury", value: "4.321" }],
    });
    expect(macro.indicators[0]).toMatchObject({
      unit: "",
      period: "",
      observedOn: "",
      retrievedAt: "",
      derived: false,
      attribution: null,
    });
    expect(macro.retrievedAt).toBe("");
    expect(macro.attribution).toBeNull();
  });
});
