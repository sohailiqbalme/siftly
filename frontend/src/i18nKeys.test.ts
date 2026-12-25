import { readdir, readFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { en, ur } from "@siftly/i18n";
import { KNOWN_MACRO_REASON_CODES } from "@siftly/shared";

/**
 * Every i18n key the v3 code uses must exist in English and Urdu. The
 * used keys are collected mechanically from the source — every quoted
 * string under a bundle namespace (t("...") calls and the key tables in
 * App, AuthWorkspace, PeersScreen and friends) — instead of a
 * hand-maintained list, which drifted: it omitted keys the code uses and
 * kept keys nothing uses. This test also fails when a key exists in one
 * language but not the other.
 */

const NAMESPACES = [
  "about",
  "analysis",
  "apiErrors",
  "app",
  "assistant",
  "auth",
  "common",
  "company",
  "cover",
  "docs",
  "evidence",
  "figures",
  "footer",
  "gate",
  "learn",
  "legal",
  "market",
  "nav",
  "notAvailable",
  "numberLine",
  "peers",
  "report",
  "notFound",
  "placeholder",
  "saved",
  "search",
  "sources",
  "system",
  "voice",
  "workspace",
];

// A quoted key: namespace, then one or more dot-separated parts (letters,
// digits, underscore, hyphen). The namespace list above keeps error codes
// and other dotted strings out of the scan.
const KEY_PATTERN = new RegExp(`["']((?:${NAMESPACES.join("|")})(?:\\.[A-Za-z0-9_-]+)+)["']`, "g");

const SRC_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)));

async function* walk(dir: string): AsyncGenerator<string> {
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      yield* walk(full);
    } else if (/\.(ts|tsx)$/.test(entry.name)) {
      yield full;
    }
  }
}

async function usedKeys(): Promise<string[]> {
  const found = new Set<string>();
  for await (const file of walk(SRC_DIR)) {
    const text = await readFile(file, "utf8");
    for (const match of text.matchAll(KEY_PATTERN)) {
      found.add(match[1]);
    }
  }
  return [...found].sort();
}

function lookup(bundle: unknown, key: string): unknown {
  const direct = key.split(".").reduce<unknown>((current, part) => {
    if (current !== null && typeof current === "object") {
      return (current as Record<string, unknown>)[part];
    }
    return undefined;
  }, bundle);
  if (direct !== undefined) return direct;
  // Plural key (t("search.resultsCount", { count })): the bundle carries
  // resultsCount_one / resultsCount_other instead of the bare key.
  return lookup(bundle, `${key}_one`);
}

describe("v3 i18n keys", () => {
  it("every key used in src exists in English and Urdu with a non-empty value", async () => {
    const keys = await usedKeys();
    expect(keys.length).toBeGreaterThan(100);
    for (const key of keys) {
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

  it("macro reason labels: exact EN/UR parity and every known code labelled (AUD-013)", () => {
    const enReasons = lookup(en, "market.macroReasons") as Record<string, unknown>;
    const urReasons = lookup(ur, "market.macroReasons") as Record<string, unknown>;
    expect(Object.keys(urReasons).sort()).toEqual(Object.keys(enReasons).sort());
    for (const code of KNOWN_MACRO_REASON_CODES) {
      expect(typeof enReasons[code], `en macroReasons.${code}`).toBe("string");
      expect((enReasons[code] as string).length).toBeGreaterThan(0);
      expect(typeof urReasons[code], `ur macroReasons.${code}`).toBe("string");
      expect((urReasons[code] as string).length).toBeGreaterThan(0);
      if (code !== "unknown") {
        // A specific state must not silently reuse the generic label.
        expect(enReasons[code]).not.toBe(enReasons.unknown);
        expect(urReasons[code]).not.toBe(urReasons.unknown);
      }
    }
    // RM-05 backend codes specifically (backend MACRO_REASON_CODES).
    for (const code of ["rate_limited", "authentication_failed", "quota_exhausted"]) {
      expect(KNOWN_MACRO_REASON_CODES.has(code)).toBe(true);
    }
  });

  it("has eight source cards in both languages (incl. news tone, D81)", () => {
    const enCards = lookup(en, "sources.cards");
    const urCards = lookup(ur, "sources.cards");
    expect(Array.isArray(enCards) && enCards.length).toBe(8);
    expect(Array.isArray(urCards) && urCards.length).toBe(8);
  });
  it("figure guide has exact EN/UR parity for every metric, key and macro figure", () => {
    const flatten = (value: unknown, prefix = ""): string[] => {
      if (value !== null && typeof value === "object" && !Array.isArray(value)) {
        return Object.entries(value as Record<string, unknown>).flatMap(([key, child]) =>
          flatten(child, prefix ? `${prefix}.${key}` : key),
        );
      }
      return [prefix];
    };
    const enFigures = lookup(en, "figures");
    const urFigures = lookup(ur, "figures");
    expect(flatten(urFigures).sort()).toEqual(flatten(enFigures).sort());
    // All 26 catalogue metrics carry name + meaning + how-to-read.
    const metrics = lookup(en, "figures.metrics") as Record<string, unknown>;
    expect(Object.keys(metrics)).toHaveLength(26);
    for (const slug of Object.keys(metrics)) {
      for (const field of ["name", "meaning", "read"]) {
        expect(lookup(en, `figures.metrics.${slug}.${field}`)).toBeTruthy();
        expect(lookup(ur, `figures.metrics.${slug}.${field}`)).toBeTruthy();
      }
    }
    // No internal code or raw-decimal wording in either bundle.
    for (const bundle of [en, ur]) {
      const text = JSON.stringify(bundle);
      expect(text).not.toMatch(/MET-\d{3}|RULE-\d{3}|price_bars|missing input/);
    }
  });
});
