import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, listSavedAnalyses } from "../../api/client";
import type { SavedAnalysis } from "../../api/types";
import { EmptyState, ErrorState, LoadingSkeleton } from "../../components/ScreenStates";

/**
 * Saved analyses (brief section 5, screen 7). The list comes from the
 * real backend only. Today listSavedAnalyses() always throws
 * not_available — there is no saved-analyses backend yet — so the screen
 * shows the not-available state with Retry. The empty state below applies
 * only when the backend one day returns an empty list; it is never faked
 * from the error path.
 */
export function SavedScreen({
  onBrowseCompanies,
  onOpenLive,
}: {
  onBrowseCompanies: () => void;
  onOpenLive: (ticker: string) => void;
}) {
  const { t, i18n } = useTranslation();
  const [items, setItems] = useState<SavedAnalysis[] | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);

  const handleRetry = () => {
    setLoading(true);
    setError(null);
    setAttempt((count) => count + 1);
  };

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const loaded = await listSavedAnalyses();
        if (active) setItems(loaded);
      } catch (err) {
        if (active) {
          setError(
            err instanceof ApiError ? err : new ApiError({ code: "not_available", message: "" }, 0),
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [attempt]);

  const errorMessage =
    error?.code === "not_available"
      ? t("notAvailable.saved")
      : (error?.displayMessage((key: string) => t(key), i18n.language) ?? t("notAvailable.saved"));

  return (
    <section className="screen" aria-label={t("saved.heading")}>
      <div className="stack">
        <h2>{t("saved.heading")}</h2>
        {loading ? (
          <LoadingSkeleton lines={3} />
        ) : error ? (
          <ErrorState
            message={errorMessage}
            requestId={error.requestId !== "-" ? error.requestId : undefined}
            retryLabel={t("common.retry")}
            onRetry={handleRetry}
          />
        ) : items !== null && items.length === 0 ? (
          <EmptyState
            message={t("saved.empty")}
            actionLabel={t("saved.browseCompanies")}
            onAction={onBrowseCompanies}
          />
        ) : (
          <ul className="card-grid">
            {(items ?? []).map((item) => (
              <li key={item.id} className="clay-card clay-card-interactive stack">
                <p>
                  {item.companyName}{" "}
                  <span className="badge badge-indigo number">{item.ticker}</span>
                </p>
                <p className="muted small">
                  {t("saved.snapshotBanner", { date: item.snapshotDate })}
                </p>
                <button
                  type="button"
                  className="btn-accent"
                  onClick={() => onOpenLive(item.ticker)}
                >
                  {t("saved.openLive")}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
