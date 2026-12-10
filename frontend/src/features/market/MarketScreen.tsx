import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, getMarket } from "../../api/client";
import { ErrorState, LoadingSkeleton } from "../../components/ScreenStates";

/**
 * Market overview: sector moves, risk meter, FRED macro numbers and
 * watchlist vs index. No market backend exists yet (D67), so getMarket()
 * throws not_available and the screen fails closed: the four section
 * headings are named above the one Not available state, never a guessed
 * figure. A successful load renders the same headings; figure rendering
 * waits for the backend and its display spec.
 */
export function MarketScreen() {
  const { t } = useTranslation();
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
        await getMarket();
      } catch (err) {
        if (active && err instanceof ApiError) {
          setError(err);
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    })();
    return () => {
      active = false;
    };
  }, [attempt]);

  return (
    <section className="screen" aria-label={t("market.heading")}>
      <h2>{t("market.heading")}</h2>
      {loading ? (
        <LoadingSkeleton lines={4} />
      ) : (
        <div className="stack">
          <div className="card-grid-wide">
            <section className="glass-panel" aria-label={t("market.sectorMovesHeading")}>
              <h3>{t("market.sectorMovesHeading")}</h3>
            </section>
            <section className="glass-panel" aria-label={t("market.riskMeterHeading")}>
              <h3>{t("market.riskMeterHeading")}</h3>
            </section>
            <section className="glass-panel" aria-label={t("market.fredHeading")}>
              <h3>{t("market.fredHeading")}</h3>
            </section>
            <section className="glass-panel" aria-label={t("market.watchlistHeading")}>
              <h3>{t("market.watchlistHeading")}</h3>
            </section>
          </div>
          {error ? (
            <ErrorState
              message={t("notAvailable.market")}
              requestId={error.requestId}
              retryLabel={t("common.retry")}
              onRetry={handleRetry}
            />
          ) : null}
        </div>
      )}
    </section>
  );
}
