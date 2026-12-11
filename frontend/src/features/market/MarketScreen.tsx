import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, getMarket } from "../../api/client";
import { LoadingSkeleton } from "../../components/ScreenStates";

/**
 * Market overview: sector moves, risk meter, BLS/BEA/Treasury macro numbers and
 * watchlist vs index. No market backend exists yet (D67), so getMarket()
 * throws not_available and the screen fails closed: each of the four
 * sections names its own "Not available" note as a plain status line —
 * never an assertive ErrorState, never a Retry that can never succeed.
 * A successful load renders the same headings; figure rendering waits
 * for the backend and its display spec.
 */
export function MarketScreen() {
  const { t } = useTranslation();
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);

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
  }, []);

  const sections = [
    { heading: t("market.sectorMovesHeading"), note: t("notAvailable.sectorMoves") },
    { heading: t("market.riskMeterHeading"), note: t("notAvailable.riskMeter") },
    { heading: t("market.fredHeading"), note: t("notAvailable.fred") },
    { heading: t("market.watchlistHeading"), note: t("notAvailable.watchlist") },
  ];

  return (
    <section className="screen" aria-label={t("market.heading")}>
      <h2 className="screen-heading">{t("market.heading")}</h2>
      {loading ? (
        <LoadingSkeleton lines={4} label={t("common.loading")} />
      ) : (
        <div className="stack">
          <div className="card-grid-wide">
            {sections.map((section) => (
              <section key={section.heading} className="glass-panel" aria-label={section.heading}>
                <h3>{section.heading}</h3>
                {error ? <p role="status">{section.note}</p> : null}
              </section>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
