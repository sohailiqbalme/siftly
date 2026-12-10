import { describe, expect, it } from "vitest";
import { en, ur } from "@siftly/i18n";

/**
 * Every i18n key the v3 code uses must exist in English and Urdu. Add a
 * key here when a screen or component starts using it, in both languages.
 * This test also fails when a key exists in one language but not the other.
 */

const V3_KEYS = [
  "apiErrors.invalid_response",
  "apiErrors.network_error",
  "apiErrors.not_available",
  "apiErrors.not_found",
  "apiErrors.timeout",
  "assistant.adviceReply",
  "common.offline",
  "common.rateLimited",
  "common.retry",
  "evidence.filed",
  "numberLine.ariaLabel",
  "numberLine.company",
  "numberLine.insufficientPeers",
  "numberLine.notAvailable",
  "numberLine.peerMedian",
  "numberLine.trail5y",
  "sources.cards",
  "sources.heading",
  "sources.neverHeading",
  "sources.neverList",
];

function lookup(bundle: unknown, key: string): unknown {
  return key.split(".").reduce<unknown>((current, part) => {
    if (current !== null && typeof current === "object") {
      return (current as Record<string, unknown>)[part];
    }
    return undefined;
  }, bundle);
}

describe("v3 i18n keys", () => {
  it("exist in English and Urdu with a non-empty value", () => {
    for (const key of V3_KEYS) {
      const enValue = lookup(en, key);
      const urValue = lookup(ur, key);
      expect(enValue, `en.${key}`).toBeDefined();
      expect(urValue, `ur.${key}`).toBeDefined();
      if (typeof enValue === "string") {
        expect(enValue.length).toBeGreaterThan(0);
        expect(typeof urValue === "string" && urValue.length).toBeGreaterThan(0);
      }
    }
  });

  it("has the same top-level keys in both languages", () => {
    expect(Object.keys(ur).sort()).toEqual(Object.keys(en).sort());
  });

  it("has five source cards in both languages", () => {
    const enCards = lookup(en, "sources.cards");
    const urCards = lookup(ur, "sources.cards");
    expect(Array.isArray(enCards) && enCards.length).toBe(5);
    expect(Array.isArray(urCards) && urCards.length).toBe(5);
  });
});
