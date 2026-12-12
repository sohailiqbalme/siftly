import type { components } from "@siftly/api-types";

/**
 * Latest-price payload parsing. The free end-of-day providers' terms
 * do not allow redistributing the raw close, so the UI must never
 * display it: this parser deliberately drops any `close` (or similar)
 * field even if an older backend still sends one, and keeps only the
 * labelling metadata — as-of date, provider, currency and staleness —
 * that sits next to figures calculated from the stored price data.
 */

type BackendLatestPrice = components["schemas"]["LatestPriceResponse"];

/** The generated type (which carries no raw close — D99), plus optional
 * labelling aliases. Field-name aliases are accepted defensively;
 * every field is optional at runtime, and any stray `close` an older
 * backend sends is dropped by the parser below, never displayed. */
export type BackendLatestPricePayload = BackendLatestPrice & {
  as_of?: string;
  as_of_date?: string;
  price_date?: string;
  date?: string;
  source?: string;
  stale?: boolean;
  is_stale?: boolean;
  staleness?: string | boolean;
  staleness_days?: number;
  delayed?: boolean;
};

/** Labelling metadata for stored end-of-day price data. There is no
 * price value here by design. */
export interface LatestPriceInfo {
  /** ISO date the stored price data is as of ("" when not sent). */
  asOfDate: string;
  /** Provider that supplied the data, e.g. "Twelve Data" ("" if absent). */
  provider: string;
  currency: string;
  /** True when the backend flags the data as stale/out of date. */
  stale: boolean;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function stringField(record: Record<string, unknown>, ...names: string[]): string {
  for (const name of names) {
    const value = record[name];
    if (typeof value === "string" && value.trim() !== "") return value.trim();
  }
  return "";
}

const ISO_DATE = /^\d{4}-\d{2}-\d{2}/;

/**
 * Validate and map a latest-price payload, dropping the raw close.
 * Throws on a non-object payload so the caller fails closed; missing
 * labelling fields stay empty and are not rendered (never invented).
 */
export function parseLatestPricePayload(payload: unknown): LatestPriceInfo {
  if (!isRecord(payload)) {
    throw new Error("latest-price payload is not an object");
  }
  const asOfDate = stringField(payload, "as_of_date", "as_of", "trade_date", "price_date", "date");
  const staleness = payload.staleness;
  const stale =
    payload.stale === true ||
    payload.is_stale === true ||
    staleness === true ||
    (typeof staleness === "string" && staleness.trim().toLowerCase() === "stale");
  return {
    asOfDate: ISO_DATE.test(asOfDate) ? asOfDate.slice(0, 10) : "",
    provider: stringField(payload, "provider", "source"),
    currency: stringField(payload, "currency"),
    stale,
  };
}
