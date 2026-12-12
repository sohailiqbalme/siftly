/**
 * Source-card status derivation. A card is only "live" when the
 * backend says the source is configured (health/config payload) — or,
 * for SEC EDGAR, because it needs no key at all. A multi-part source
 * with some parts live and a part still needing a key (macro:
 * Treasury/BLS keyless, BEA key) reads "partial", never plain
 * "built — key needed" and never hard-coded Live. Key-dependent
 * sources whose configuration is unknown read honestly as
 * "built — key needed". Unapproved sources stay "planned".
 */

export type SourceStatus = "live" | "partial" | "builtKeyNeeded" | "planned";

/** Per-card configuration: fully configured, not, or partly (some parts live). */
export type SourceConfigValue = boolean | "partial";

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
 * Combine a card-level flag with its part flags: fully configured
 * wins; some parts live while the card (or a part) still needs a key
 * is "partial"; otherwise the card-level/part verdict stands.
 */
function combineConfig(direct: boolean | null, parts: boolean[]): SourceConfigValue | null {
  if (direct === true) return true;
  const anyLive = parts.includes(true);
  const anyMissing = direct === false || parts.includes(false);
  if (anyLive && anyMissing) return "partial";
  if (anyLive) return true;
  if (anyMissing) return false;
  return null;
}

/**
 * Read per-source configuration from a health payload, tolerating the
 * shapes a backend might send: `{sources: {...}}`, `{config: {...}}`,
 * `{providers: {...}}`, or flat top-level keys. A card value may be a
 * boolean, a status string, or a record like
 * `{configured: false, treasury: true, bls: true, bea: false}` (the
 * backend /health shape), which reads as "partial". Returns a map of
 * card id -> configured value for the ids it can determine.
 */
export function sourceConfigFromHealth(payload: unknown): Map<string, SourceConfigValue> {
  const result = new Map<string, SourceConfigValue>();
  if (!isRecord(payload)) return result;
  const scopes: Record<string, unknown>[] = [payload];
  for (const key of ["sources", "config", "providers", "source_status", "configured"]) {
    if (isRecord(payload[key])) scopes.push(payload[key]);
  }
  for (const [cardId, aliases] of Object.entries(CONFIG_ALIASES)) {
    for (const scope of scopes) {
      const raw = cardId in scope ? scope[cardId] : undefined;
      const direct = configuredValue(raw);
      // Parts may sit inside the card record (backend shape) or as
      // sibling keys in the same scope (flat shape).
      const partValues: boolean[] = [];
      for (const alias of aliases) {
        if (alias === cardId) continue;
        const nested = isRecord(raw) ? configuredValue(raw[alias]) : null;
        const sibling = alias in scope ? configuredValue(scope[alias]) : null;
        const part = nested ?? sibling;
        if (part !== null) partValues.push(part);
      }
      const found = combineConfig(direct, partValues);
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
  config: ReadonlyMap<string, SourceConfigValue>,
): SourceStatus {
  if (PLANNED_IDS.has(cardId)) return "planned";
  const configured = config.get(cardId);
  if (configured === true) return "live";
  if (configured === "partial") return "partial";
  if (configured === false) return KEY_DEPENDENT_IDS.has(cardId) ? "builtKeyNeeded" : "planned";
  if (KEYLESS_IDS.has(cardId)) return "live";
  if (KEY_DEPENDENT_IDS.has(cardId)) return "builtKeyNeeded";
  return "planned";
}
