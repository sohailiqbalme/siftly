import { useTranslation } from "react-i18next";
import type { ApiError } from "../../api/client";
import type { HistoryEntry } from "../../api/types";
import { ErrorState, LoadingSkeleton } from "../../components/ScreenStates";

/** Past-questions panel: picking one fills the question box. */
export function AssistantHistoryPanel({
  history,
  historyLoading,
  historyError,
  loadHistory,
  onPickQuestion,
  onDeleteEntry,
}: {
  history: HistoryEntry[] | null;
  historyLoading: boolean;
  historyError: ApiError | null;
  loadHistory: (showLoading: boolean) => void;
  onPickQuestion: (question: string) => void;
  onDeleteEntry?: (entryId: string) => void;
}) {
  const { t, i18n } = useTranslation();
  return (
    <aside className="panel" aria-label={t("assistant.historyHeading")}>
      <h2 tabIndex={-1} data-retry-focus="assistant-history">
        {t("assistant.historyHeading")}
      </h2>
      {historyLoading ? <LoadingSkeleton lines={3} label={t("common.loading")} /> : null}
      {historyError ? (
        <ErrorState
          message={historyError.displayMessage(t, i18n.language)}
          requestId={historyError.requestId}
          retryLabel={t("common.retry")}
          onRetry={() => loadHistory(true)}
          retryFocusKey="assistant-history"
        />
      ) : null}
      {history !== null && historyError === null && !historyLoading ? (
        history.length === 0 ? (
          <p className="muted">{t("assistant.noHistory")}</p>
        ) : (
          <ul className="stack">
            {history.map((entry) => (
              <li key={entry.id} className="row">
                <button type="button" onClick={() => onPickQuestion(entry.question)}>
                  {entry.question}
                </button>
                {onDeleteEntry ? (
                  <button
                    type="button"
                    className="pill"
                    aria-label={`${t("assistant.deleteHistoryEntry")}: ${entry.question}`}
                    onClick={() => onDeleteEntry(entry.id)}
                  >
                    {t("common.delete")}
                  </button>
                ) : null}
              </li>
            ))}
          </ul>
        )
      ) : null}
    </aside>
  );
}
