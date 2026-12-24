import type { components } from "@siftly/api-types";

/**
 * Macro payload parsing (BLS / BEA / Treasury through the backend macro
 * adapter). The generated `MacroSnapshot` type is the base shape; the
 * backend is adding stable reason CODES, a retrieved date and
 * attribution fields, so those are read defensively as optional
 * extensions and validated at runtime. A malformed payload fails
 * closed (throws) instead of rendering guessed figures, and a backend
 * English reason sentence is never passed through: only a code-like
 * token survives, everything else becomes the generic code the UI
 * translates through i18n.
 */

type BackendMacroSnapshot = components["schemas"]["MacroSnapshot"];
type BackendMacroIndicator = components["schemas"]["MacroIndicator"];
type BackendMacroUnavailable = components["schemas"]["MacroUnavailable"];

/** Optional fields the backend may add per indicator / per unavailable
 * entry / per snapshot. All optional: render if present, fail closed
 * (omit) if absent. */
interface MacroIndicatorExtension {
  retrieved_on?: string;
  attribution?: string;
  source_attribution?: string;
  disclaimer?: string;
}

interface MacroUnavailableExtension {
  reason_code?: string;
  code?: string;
  retrieved_at?: string;
  retrieved_on?: string;
  attribution?: string;
  source_attribution?: string;
}

interface MacroSnapshotExtension {
  retrieved_at?: string;
  retrieved_on?: string;
  attribution?: string;
  source_attribution?: string;
  disclaimer?: string;
  attributions?: Record<string, string>;
}

export type BackendMacroPayload = BackendMacroSnapshot &
  MacroSnapshotExtension & {
    indicators?: (BackendMacroIndicator & MacroIndicatorExtension)[];
    unavailable?: (BackendMacroUnavailable & MacroUnavailableExtension)[];
  };

/** One real macro figure: value stays the backend's Decimal-safe string,
 * shown verbatim with its unit, source and dates. `derived` marks a
 * value calculated from source series (spread, year-on-year). */
export interface MacroIndicator {
  id: string;
  source: string;
  value: string;
  unit: string;
  period: string;
  observedOn: string;
  retrievedAt: string;
  derived: boolean;
  attribution: string | null;
}

/** One indicator the backend could not supply. `reasonCode` is a stable
 * machine code (never an English sentence or an env-var name); the UI
 * maps it through i18n and falls back to a generic message. */
export interface MacroUnavailable {
  id: string;
  source: string;
  reasonCode: string;
  retrievedAt: string;
  attribution: string | null;
}

export interface MacroData {
  indicators: MacroIndicator[];
  unavailable: MacroUnavailable[];
  /** Snapshot-level retrieved date, when the backend sends one. */
  retrievedAt: string;
  /** Snapshot-level attribution/disclaimer text, when sent. The UI
   * still shows its own translated BLS/BEA/Treasury attribution; this
   * is rendered only as an extra source line, never instead of it. */
  attribution: string | null;
}

/** Reason codes the UI knows how to translate (market.macroReasons.*).
 * Anything else — including a full English sentence from an older
 * backend — becomes "unknown" so Urdu UI never shows English prose. */
export const KNOWN_MACRO_REASON_CODES = new Set([
  "not_configured",
  "source_unavailable",
  "insufficient_data",
  "duplicate_series",
  "invalid_observation",
  "implausible_value",
  "future_observation",
  "stale_observation",
  "unsupported_market",
  "missing_key",
  "key_not_configured",
  "not_returned",
  "indicator_not_returned",
  "unreachable",
  "source_unreachable",
  "rate_limited",
  "authentication_failed",
  "quota_exhausted",
  "timeout",
  "invalid_response",
  "no_data",
  "unknown",
]);

const CODE_LIKE = /^[a-z][a-z0-9_]{1,63}$/;

/**
 * Normalise a backend reason to a stable code. Prefers an explicit
 * `reason_code`/`code` field; falls back to `reason` only when it is
 * itself a code-like token. Sentences, env-var names
 * and anything unrecognised become "unknown".
 */
export function normalizeMacroReasonCode(raw: {
  reason_code?: unknown;
  code?: unknown;
  reason?: unknown;
}): string {
  for (const candidate of [raw.reason_code, raw.code, raw.reason]) {
    if (typeof candidate !== "string") continue;
    const token = candidate.trim().toLowerCase();
    if (KNOWN_MACRO_REASON_CODES.has(token)) return token;
    if (CODE_LIKE.test(token)) return "unknown";
  }
  return "unknown";
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function stringField(record: Record<string, unknown>, ...names: string[]): string {
  for (const name of names) {
    const value = record[name];
    if (typeof value === "string" && value.trim() !== "") return value;
  }
  return "";
}

function attributionField(record: Record<string, unknown>): string | null {
  const value = stringField(record, "attribution", "source_attribution", "disclaimer");
  return value === "" ? null : value;
}

const DECIMAL_LIKE = /^-?\d+(\.\d+)?$/;

/**
 * Validate and map a macro payload. Throws on a shape that cannot be
 * trusted (not an object, indicators not a list, an indicator without
 * a Decimal-like value or an id) so the screen fails closed. Missing
 * optional fields (retrieved date, attribution, period) stay empty
 * and are simply not rendered.
 */
export function parseMacroPayload(payload: unknown): MacroData {
  if (!isRecord(payload)) {
    throw new Error("macro payload is not an object");
  }
  const rawIndicators = payload.indicators ?? [];
  const rawUnavailable = payload.unavailable ?? [];
  if (!Array.isArray(rawIndicators) || !Array.isArray(rawUnavailable)) {
    throw new Error("macro payload lists are not arrays");
  }
  const indicators: MacroIndicator[] = rawIndicators.map((item) => {
    if (!isRecord(item)) throw new Error("macro indicator is not an object");
    const id = stringField(item, "id");
    const value =
      typeof item.value === "number" && Number.isFinite(item.value)
        ? String(item.value)
        : stringField(item, "value");
    if (id === "" || !DECIMAL_LIKE.test(value.trim())) {
      throw new Error("macro indicator has no usable id/value");
    }
    return {
      id,
      source: stringField(item, "source"),
      value: value.trim(),
      unit: stringField(item, "unit"),
      period: stringField(item, "period"),
      observedOn: stringField(item, "observed_on", "observedOn"),
      retrievedAt: stringField(item, "retrieved_at", "retrieved_on", "retrievedAt"),
      derived: item.derived === true,
      attribution: attributionField(item),
    };
  });
  const unavailable: MacroUnavailable[] = rawUnavailable.map((item) => {
    if (!isRecord(item)) throw new Error("macro unavailable entry is not an object");
    const id = stringField(item, "id");
    if (id === "") throw new Error("macro unavailable entry has no id");
    return {
      id,
      source: stringField(item, "source"),
      reasonCode: normalizeMacroReasonCode(item),
      retrievedAt: stringField(item, "retrieved_at", "retrieved_on", "retrievedAt"),
      attribution: attributionField(item),
    };
  });
  return {
    indicators,
    unavailable,
    retrievedAt: stringField(payload, "retrieved_at", "retrieved_on", "retrievedAt"),
    attribution: attributionField(payload),
  };
}
