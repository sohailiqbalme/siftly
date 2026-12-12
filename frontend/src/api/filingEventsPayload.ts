import type { FilingEventCheck, FilingEventItem, FilingEventKind } from "./types";

/**
 * OBS-001 filing-event payload parsing, fail closed: any shape that
 * could read as a clean result without a checked range is rejected, so
 * the tile shows its error state instead of "none found". Only SEC
 * Archives https links are accepted as filing links.
 */

const KINDS: FilingEventKind[] = [
  "late_filing_notice",
  "auditor_change",
  "non_reliance_restatement",
];
const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;
const SEC_ARCHIVES_PREFIX = "https://www.sec.gov/Archives/edgar/data/";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function requiredString(record: Record<string, unknown>, name: string): string {
  const value = record[name];
  if (typeof value !== "string" || value.trim() === "") {
    throw new Error(`filing-events payload: ${name} must be a non-empty string`);
  }
  return value.trim();
}

function nullableIsoDate(record: Record<string, unknown>, name: string): string | null {
  const value = record[name];
  if (value === null || value === undefined) return null;
  if (typeof value !== "string" || !ISO_DATE.test(value)) {
    throw new Error(`filing-events payload: ${name} must be an ISO date or null`);
  }
  return value;
}

function parseEvent(raw: unknown): FilingEventItem {
  if (!isRecord(raw)) throw new Error("filing-events payload: event must be an object");
  const kind = requiredString(raw, "kind");
  if (!KINDS.includes(kind as FilingEventKind)) {
    throw new Error(`filing-events payload: unknown kind ${kind}`);
  }
  const filingDate = nullableIsoDate(raw, "filing_date");
  if (filingDate === null) {
    throw new Error("filing-events payload: filing_date is required");
  }
  const filingUrl = requiredString(raw, "filing_url");
  if (!filingUrl.startsWith(SEC_ARCHIVES_PREFIX)) {
    throw new Error("filing-events payload: filing_url must be an SEC Archives link");
  }
  const itemRaw = raw["item"];
  if (itemRaw !== null && itemRaw !== undefined && typeof itemRaw !== "string") {
    throw new Error("filing-events payload: item must be a string or null");
  }
  return {
    eventId: requiredString(raw, "event_id"),
    kind: kind as FilingEventKind,
    form: requiredString(raw, "form"),
    item: typeof itemRaw === "string" && itemRaw.trim() !== "" ? itemRaw.trim() : null,
    filingDate,
    reportDate: nullableIsoDate(raw, "report_date"),
    accessionNumber: requiredString(raw, "accession_number"),
    filingUrl,
    source: requiredString(raw, "source"),
  };
}

export function parseFilingEventsPayload(raw: unknown): FilingEventCheck {
  if (!isRecord(raw)) throw new Error("filing-events payload must be an object");
  const status = requiredString(raw, "status");
  if (status !== "events_found" && status !== "none_found" && status !== "not_available") {
    throw new Error(`filing-events payload: unknown status ${status}`);
  }
  const eventsRaw = raw["events"];
  if (!Array.isArray(eventsRaw)) {
    throw new Error("filing-events payload: events must be a list");
  }
  const events = eventsRaw.map(parseEvent);
  const checkedFrom = nullableIsoDate(raw, "checked_from");
  const checkedTo = nullableIsoDate(raw, "checked_to");
  const checkedAtRaw = raw["checked_at"];
  if (checkedAtRaw !== null && checkedAtRaw !== undefined && typeof checkedAtRaw !== "string") {
    throw new Error("filing-events payload: checked_at must be a string or null");
  }
  if (status === "not_available") {
    if (events.length > 0 || checkedFrom !== null || checkedTo !== null) {
      throw new Error("filing-events payload: not_available carries no events or range");
    }
  } else {
    if (checkedFrom === null || checkedTo === null) {
      throw new Error("filing-events payload: a completed check must carry its range");
    }
    if (status === "none_found" && events.length > 0) {
      throw new Error("filing-events payload: none_found must carry no events");
    }
    if (status === "events_found" && events.length === 0) {
      throw new Error("filing-events payload: events_found must carry events");
    }
  }
  return {
    status,
    checkedFrom,
    checkedTo,
    checkedAt: typeof checkedAtRaw === "string" ? checkedAtRaw : null,
    source: requiredString(raw, "source"),
    events,
  };
}
