import { useTranslation } from "react-i18next";
import { Icon } from "./Icon";
import { focusAfterRetry } from "./retryFocus";

/**
 * One honest "Not available" section (v6 standing rule): the heading, a
 * plain note naming the missing source, and a Retry that re-runs the
 * real load. Never an invented figure, never an assertive alert for a
 * section whose source simply is not connected yet.
 */
export function NotAvailableCard({
  heading,
  note,
  onRetry,
  retryFocusKey,
}: {
  heading: string;
  note: string;
  onRetry?: () => void;
  /** Key of the region this retry reloads (data-retry-focus). Only
   * pass onRetry when retrying can actually change this card — a
   * section with no source gets no Retry button. */
  retryFocusKey?: string;
}) {
  const { t } = useTranslation();
  return (
    <section className="panel not-available-card stack" aria-label={heading}>
      <h2>{heading}</h2>
      <p role="status" className="muted">
        <Icon name="database" size={16} /> {note}
      </p>
      {onRetry ? (
        <div>
          <button
            type="button"
            className="pill"
            aria-label={`${t("common.retry")}: ${heading}`}
            onClick={() => {
              onRetry();
              if (retryFocusKey) focusAfterRetry(retryFocusKey);
            }}
          >
            {t("common.retry")}
          </button>
        </div>
      ) : null}
    </section>
  );
}
