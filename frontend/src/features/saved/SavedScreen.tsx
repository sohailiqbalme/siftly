import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, deleteSavedAnalysis, listSavedAnalyses } from "../../api/client";
import type { SavedAnalysis } from "../../api/types";
import { EmptyState, ErrorState, LoadingSkeleton } from "../../components/ScreenStates";
import { formatIsoDate } from "../../components/formatDate";

/**
 * Saved analyses (brief section 5, screen 7). The list comes from the
 * real backend only. Today listSavedAnalyses() always throws
 * not_available — there is no saved-analyses backend yet — so the screen
 * shows the not-available state with Retry. The empty state below applies
 * only when the backend one day returns an empty list; it is never faked
 * from the error path. Each saved item is an immutable snapshot with
 * Open live, Export PDF and Delete actions.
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

  const handleExport = () => {
    // The snapshot is immutable: exporting prints the live report for
    // the same company, the company screen's print export path. No
    // saved-analysis PDF endpoint exists yet (D67 scope).
    window.print();
  };

  const handleDelete = (item: SavedAnalysis) => {
    void (async () => {
      try {
        await deleteSavedAnalysis();
        setItems((prev) => (prev ?? []).filter((kept) => kept.id !== item.id));
      } catch (err) {
        setError(
          err instanceof ApiError ? err : new ApiError({ code: "not_available", message: "" }, 0),
        );
      }
    })();
  };

  const errorMessage =
    error?.code === "not_available"
      ? t("notAvailable.saved")
      : (error?.displayMessage((key: string) => t(key), i18n.language) ?? t("notAvailable.saved"));

  return (
    <section className="screen" aria-label={t("saved.heading")}>
      <div className="stack">
        <div className="page-head">
          <h1 className="screen-heading">{t("saved.heading")}</h1>
          <p className="muted">{t("saved.subheading")}</p>
        </div>
        {loading ? (
          <LoadingSkeleton lines={3} label={t("common.loading")} />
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
                <p>
                  <span>{t("saved.immutableBadge")}</span>
                </p>
                <p className="muted small">
                  {t("saved.snapshotBanner", {
                    date: formatIsoDate(item.snapshotDate, i18n.language),
                  })}
                </p>
                <button
                  type="button"
                  className="btn-accent"
                  aria-label={`${t("saved.openLive")} — ${item.companyName} (${item.ticker})`}
                  onClick={() => onOpenLive(item.ticker)}
                >
                  {t("saved.openLive")}
                </button>
                <button
                  type="button"
                  aria-label={`${t("saved.exportPdf")} — ${item.companyName} (${item.ticker})`}
                  onClick={() => handleExport()}
                >
                  {t("saved.exportPdf")}
                </button>
                <button
                  type="button"
                  aria-label={`${t("saved.delete")} — ${item.companyName} (${item.ticker})`}
                  onClick={() => handleDelete(item)}
                >
                  {t("saved.delete")}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
