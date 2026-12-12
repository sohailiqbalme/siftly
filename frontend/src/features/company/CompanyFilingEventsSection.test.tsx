import { act, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test } from "vitest";
import { initI18n } from "@siftly/shared";
import { CompanyFilingEventsSection } from "./CompanyFilingEventsSection";
import { parseFilingEventsPayload } from "../../api/filingEventsPayload";
import type { FilingEventCheck } from "../../api/types";

const i18n = initI18n();

// Synthetic test-only check; never stands in for real backend values.
const EVENTS_CHECK: FilingEventCheck = {
  status: "events_found",
  checkedFrom: "2025-03-03",
  checkedTo: "2026-11-02",
  checkedAt: "2026-12-13T00:00:00Z",
  source: "SEC_EDGAR",
  events: [
    {
      eventId: "0000000001-26-000040:non_reliance_restatement",
      kind: "non_reliance_restatement",
      form: "8-K",
      item: "4.02",
      filingDate: "2026-11-02",
      reportDate: "2026-10-30",
      accessionNumber: "0000000001-26-000040",
      filingUrl: "https://www.sec.gov/Archives/edgar/data/1/000000000126000040/synthetic-8k.htm",
      source: "SEC_EDGAR",
    },
    {
      eventId: "0000000001-26-000030:late_filing_notice",
      kind: "late_filing_notice",
      form: "NT 10-Q",
      item: null,
      filingDate: "2026-08-14",
      reportDate: "2026-06-30",
      accessionNumber: "0000000001-26-000030",
      filingUrl: "https://www.sec.gov/Archives/edgar/data/1/000000000126000030/synthetic-nt.htm",
      source: "SEC_EDGAR",
    },
  ],
};

afterEach(async () => {
  await act(async () => {
    await i18n.changeLanguage("en");
  });
});

describe("CompanyFilingEventsSection (OBS-001, synthetic)", () => {
  test("events render with plain meaning, filing date and filing link", () => {
    render(<CompanyFilingEventsSection state={{ kind: "loaded", check: EVENTS_CHECK }} />);
    expect(screen.getByText("Filing events to know about")).toBeTruthy();
    expect(screen.getByText(/observation only — not advice and not a score/)).toBeTruthy();
    expect(screen.getByText("Earlier statements should not be relied on")).toBeTruthy();
    expect(screen.getByText(/should no longer be relied on/)).toBeTruthy();
    expect(screen.getByText("Late report notice")).toBeTruthy();
    expect(screen.getByText(/could not file a report on time/)).toBeTruthy();
    expect(screen.getByText(/Events found: 2/)).toBeTruthy();
    const links = screen.getAllByRole("link", { name: "View the filing" });
    expect(links).toHaveLength(2);
    expect(links[0].getAttribute("href")).toContain("sec.gov/Archives/edgar/data/");
  });

  test("none found names the checked range, never a clean claim", () => {
    render(
      <CompanyFilingEventsSection
        state={{
          kind: "loaded",
          check: {
            status: "none_found",
            checkedFrom: "2026-02-20",
            checkedTo: "2026-06-01",
            checkedAt: "2026-12-13T00:00:00Z",
            source: "SEC_EDGAR",
            events: [],
          },
        }}
      />,
    );
    expect(screen.getByText(/None found in the data checked/)).toBeTruthy();
    expect(screen.queryByText(/no problems/i)).toBeNull();
  });

  test("not available and error are distinct, neither reads as none found", () => {
    const { rerender } = render(
      <CompanyFilingEventsSection
        state={{
          kind: "loaded",
          check: {
            status: "not_available",
            checkedFrom: null,
            checkedTo: null,
            checkedAt: null,
            source: "SEC_EDGAR",
            events: [],
          },
        }}
      />,
    );
    expect(screen.getByText(/Not available — this company's filing list/)).toBeTruthy();
    expect(screen.queryByText(/None found/)).toBeNull();
    rerender(<CompanyFilingEventsSection state={{ kind: "error" }} />);
    expect(screen.getByText(/could not be loaded/)).toBeTruthy();
    expect(screen.queryByText(/None found/)).toBeNull();
  });

  test("Urdu renders the same tile from the ur bundle", async () => {
    await act(async () => {
      await i18n.changeLanguage("ur");
    });
    render(<CompanyFilingEventsSection state={{ kind: "loaded", check: EVENTS_CHECK }} />);
    expect(screen.getByText("فائلنگ کے اہم واقعات")).toBeTruthy();
    expect(screen.getByText("تاخیر سے رپورٹ کا نوٹس")).toBeTruthy();
    expect(screen.getAllByRole("link", { name: "فائلنگ دیکھیں" })).toHaveLength(2);
  });
});

describe("parseFilingEventsPayload (fail closed)", () => {
  test("accepts a well-formed none_found payload with its range", () => {
    const check = parseFilingEventsPayload({
      status: "none_found",
      checked_from: "2026-02-20",
      checked_to: "2026-06-01",
      checked_at: "2026-12-13T00:00:00Z",
      source: "SEC_EDGAR",
      events: [],
    });
    expect(check.status).toBe("none_found");
    expect(check.checkedFrom).toBe("2026-02-20");
  });

  test("rejects none_found without a range and non-SEC links", () => {
    expect(() =>
      parseFilingEventsPayload({
        status: "none_found",
        checked_from: null,
        checked_to: null,
        checked_at: null,
        source: "SEC_EDGAR",
        events: [],
      }),
    ).toThrow();
    expect(() =>
      parseFilingEventsPayload({
        status: "events_found",
        checked_from: "2026-01-01",
        checked_to: "2026-02-01",
        checked_at: "2026-12-13T00:00:00Z",
        source: "SEC_EDGAR",
        events: [
          {
            event_id: "x",
            kind: "auditor_change",
            form: "8-K",
            item: "4.01",
            filing_date: "2026-01-15",
            report_date: null,
            accession_number: "0000000001-26-000001",
            filing_url: "https://example.com/filing.htm",
            source: "SEC_EDGAR",
          },
        ],
      }),
    ).toThrow();
  });
});
