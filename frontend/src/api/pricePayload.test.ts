import { describe, expect, test } from "vitest";
import { parseLatestPricePayload } from "./pricePayload";

describe("parseLatestPricePayload", () => {
  test("keeps labelling only and drops the raw close even when sent", () => {
    const info = parseLatestPricePayload({
      close: "123.456",
      open: "120.0",
      as_of_date: "2026-12-11",
      provider: "Twelve Data",
      currency: "USD",
      stale: false,
    });
    expect(info).toEqual({
      asOfDate: "2026-12-11",
      provider: "Twelve Data",
      currency: "USD",
      stale: false,
    });
    expect(JSON.stringify(info)).not.toContain("123.456");
  });

  test("accepts the older trade_date field name and staleness spellings", () => {
    expect(
      parseLatestPricePayload({ trade_date: "2026-12-10", source: "Massive", staleness: "stale" }),
    ).toMatchObject({ asOfDate: "2026-12-10", provider: "Massive", stale: true });
    expect(parseLatestPricePayload({ as_of: "2026-12-09", is_stale: true }).stale).toBe(true);
  });

  test("missing or malformed labelling stays empty, never invented", () => {
    expect(parseLatestPricePayload({})).toEqual({
      asOfDate: "",
      provider: "",
      currency: "",
      stale: false,
    });
    expect(parseLatestPricePayload({ as_of_date: "not-a-date" }).asOfDate).toBe("");
  });

  test("fails closed on a non-object payload", () => {
    expect(() => parseLatestPricePayload(null)).toThrow();
    expect(() => parseLatestPricePayload("123.456")).toThrow();
    expect(() => parseLatestPricePayload([{ close: "1" }])).toThrow();
  });
});
