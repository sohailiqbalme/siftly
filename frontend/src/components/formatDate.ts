import { normalizeLanguage } from "@siftly/i18n";

/**
 * Locale date formatting for ISO dates/datetimes from the backend.
 * English reads "11 Dec 2026"; Urdu reads the same date in Urdu
 * (ur-PK). An unparseable value is returned unchanged rather than
 * guessed — the caller wraps Latin/date runs in <bdi> for bidi
 * isolation in Urdu text.
 */
export function formatIsoDate(value: string, language: string | undefined): string {
  if (!value) return "";
  const dateOnly = /^\d{4}-\d{2}-\d{2}$/.test(value.trim());
  const parsed = new Date(dateOnly ? `${value.trim()}T00:00:00Z` : value);
  if (Number.isNaN(parsed.getTime())) return value;
  const locale = normalizeLanguage(language) === "ur" ? "ur-PK" : "en-GB";
  return new Intl.DateTimeFormat(locale, {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(parsed);
}
