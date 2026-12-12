/**
 * Source-card status derivation. A card is only "live" when the
 * backend says the source is configured (health/config payload) — or,
 * for SEC EDGAR, because it needs no key at all. Key-dependent
 * sources whose configuration is unknown read honestly as
 * "built — key needed", never hard-coded Live. Unapproved sources
 * stay "planned".
 */

export type SourceStatus = "live" | "builtKeyNeeded" | "planned";

/** Card ids (sources.cards[].id in i18n) that need a configured key. */
const KEY_DEPENDENT_IDS = new Set(["price", "macro", "llm", "voice"]);
/** Card ids with no approval yet (D67/D81): always planned. */
const PLANNED_IDS = new Set(["ownership13f", "insiderForm4", "headlineTone"]);
/** Card ids that work with no key: public filings under fair access. */
const KEYLESS_IDS = new Set(["edgar"]);

/** Aliases a health/config payload might use per card id. */
const CONFIG_ALIASES: Record<string, string[]> = {
  edgar: ["edgar", "sec_edgar", "secEdgar"],
  price: ["price", "prices", "price_provider", "twelve_data", "massive"],
  macro: ["macro", "bls", "bea", "treasury"],
  llm: ["llm", "gemini", "groq", "explain", "explanation"],
  voice: ["voice", "whisper", "groq_whisper", "speech"],
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/** True/false when a config value clearly says configured or not. */
function configuredValue(value: unknown): boolean | null {
  if (typeof value === "boolean") return value;
  if (typeof value === "string") {
    const token = value.trim().toLowerCase();
    if (["live", "configured", "connected", "ok", "ready", "true"].includes(token)) return true;
    if (["planned", "not_configured", "missing_key", "unavailable", "false"].includes(token)) {
      return false;
    }
    return null;
  }
  if (isRecord(value)) {
    for (const key of ["configured", "connected", "live", "ready", "enabled"]) {
      const nested = configuredValue(value[key]);
      if (nested !== null) return nested;
    }
    return configuredValue(value.status);
  }
  return null;
}

/**
 * Read per-source configuration from a health payload, tolerating the
 * shapes a backend might send: `{sources: {...}}`, `{config: {...}}`,
 * `{providers: {...}}`, or flat top-level keys. Returns a map of card
 * id -> configured boolean for the ids it can determine.
 */
export function sourceConfigFromHealth(payload: unknown): Map<string, boolean> {
  const result = new Map<string, boolean>();
  if (!isRecord(payload)) return result;
  const scopes: Record<string, unknown>[] = [payload];
  for (const key of ["sources", "config", "providers", "source_status", "configured"]) {
    if (isRecord(payload[key])) scopes.push(payload[key]);
  }
  for (const [cardId, aliases] of Object.entries(CONFIG_ALIASES)) {
    for (const scope of scopes) {
      // The card-level key wins; otherwise any part reporting
      // not-configured (e.g. BEA without its key) keeps the card at
      // "built — key needed" even if another part is live.
      const direct = cardId in scope ? configuredValue(scope[cardId]) : null;
      const parts = aliases
        .filter((alias) => alias !== cardId && alias in scope)
        .map((alias) => configuredValue(scope[alias]))
        .filter((value): value is boolean => value !== null);
      const found = direct ?? (parts.includes(false) ? false : parts.includes(true) ? true : null);
      if (found !== null) {
        result.set(cardId, found);
        break;
      }
    }
  }
  return result;
}

/** Status for one card given whatever configuration is known. */
export function sourceStatusFor(
  cardId: string,
  config: ReadonlyMap<string, boolean>,
): SourceStatus {
  if (PLANNED_IDS.has(cardId)) return "planned";
  const configured = config.get(cardId);
  if (configured === true) return "live";
  if (configured === false) return KEY_DEPENDENT_IDS.has(cardId) ? "builtKeyNeeded" : "planned";
  if (KEYLESS_IDS.has(cardId)) return "live";
  if (KEY_DEPENDENT_IDS.has(cardId)) return "builtKeyNeeded";
  return "planned";
}
