import { describe, expect, test } from "vitest";
import { formatIsoDate } from "@siftly/shared";

describe("formatIsoDate", () => {
  test("formats an ISO date for English", () => {
    expect(formatIsoDate("2026-12-11", "en")).toBe("11 Dec 2026");
  });

  test("formats the same date in Urdu, not as a raw ISO string", () => {
    const formatted = formatIsoDate("2026-12-11", "ur");
    expect(formatted).not.toBe("2026-12-11");
    expect(formatted).toContain("2026");
  });

  test("formats a datetime by its UTC date", () => {
    expect(formatIsoDate("2026-12-12T00:00:00Z", "en")).toBe("12 Dec 2026");
  });

  test("empty stays empty and garbage is returned unchanged, never guessed", () => {
    expect(formatIsoDate("", "en")).toBe("");
    expect(formatIsoDate("not-a-date", "en")).toBe("not-a-date");
  });
});
