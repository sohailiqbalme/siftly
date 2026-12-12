import { useTranslation } from "react-i18next";
import { formatIsoDate } from "@siftly/shared";
import type { FilingEventCheck } from "../../api/types";
import type { FilingEventsState } from "./useCompanyReport";

/**
 * OBS-001 filing-event observation tile: dated NT 10-K/NT 10-Q and
 * 8-K Item 4.01/4.02 evidence with filing links and plain
 * "what this means" wording (EN/UR). Observation only — no score, no
 * advice. "None found" always names the checked date range; loading,
 * error and not-available are three distinct states, and none of them
 * reads as a clean result.
 */
export function CompanyFilingEventsSection({ state }: { state: FilingEventsState }) {
  const { t, i18n } = useTranslation();
  const dateLabel = (iso: string | null): string =>
    iso ? formatIsoDate(iso.slice(0, 10), i18n.language) : "";

  return (
    <section className="panel stack" aria-label={t("company.filingEvents.heading")}>
      <h2>{t("company.filingEvents.heading")}</h2>
      <p className="muted">{t("company.filingEvents.note")}</p>
      {state.kind === "loading" ? (
        <p role="status" className="muted">
          {t("company.filingEvents.loading")}
        </p>
      ) : null}
      {state.kind === "error" ? (
        <p role="alert" className="muted">
          {t("company.filingEvents.error")}
        </p>
      ) : null}
      {state.kind === "loaded" ? (
        <FilingEventsBody check={state.check} dateLabel={dateLabel} />
      ) : null}
    </section>
  );
}

function FilingEventsBody({
  check,
  dateLabel,
}: {
  check: FilingEventCheck;
  dateLabel: (iso: string | null) => string;
}) {
  const { t } = useTranslation();
  if (check.status === "not_available") {
    return (
      <p role="status" className="muted">
        {t("company.filingEvents.notAvailable")}
      </p>
    );
  }
  const range = {
    from: dateLabel(check.checkedFrom),
    to: dateLabel(check.checkedTo),
  };
  return (
    <>
      <p role="status">
        {check.status === "none_found"
          ? t("company.filingEvents.noneFound", range)
          : t("company.filingEvents.foundSummary", { ...range, count: check.events.length })}
      </p>
      {check.checkedAt ? (
        <p className="muted small">
          {t("company.filingEvents.checkedOn", { date: dateLabel(check.checkedAt) })}
        </p>
      ) : null}
      {check.events.length > 0 ? (
        <ul className="stack">
          {check.events.map((event) => (
            <li key={event.eventId} className="stack">
              <div className="row-between">
                <h3>{t(`company.filingEvents.kinds.${event.kind}.title`)}</h3>
                <span className="badge">
                  {event.item
                    ? `${event.form} · ${t("company.filingEvents.itemLabel", { item: event.item })}`
                    : event.form}
                </span>
              </div>
              <p className="small">
                <strong>{t("company.filingEvents.whatThisMeans")}:</strong>{" "}
                {t(`company.filingEvents.kinds.${event.kind}.meaning`)}
              </p>
              <div className="row-between">
                <span className="muted small">
                  {t("company.filingEvents.filedOn", { date: dateLabel(event.filingDate) })}
                </span>
                <a href={event.filingUrl} target="_blank" rel="noreferrer">
                  {t("company.filingEvents.viewFiling")}
                </a>
              </div>
            </li>
          ))}
        </ul>
      ) : null}
    </>
  );
}
