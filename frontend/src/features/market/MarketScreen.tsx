import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, getMarket } from "../../api/client";
import { NotAvailableCard } from "../../components/NotAvailableCard";
import { LoadingSkeleton } from "../../components/ScreenStates";

/**
 * Market overview (v6 §8.1): "Is risk building up?" — index cards,
 * sector heatmap, breadth, risk dials, BLS/BEA/Treasury macro, earnings
 * calendar, desk wire and watchlist-vs-index. No market backend exists
 * yet, so getMarket() throws not_available and every section fails
 * closed as an honest Not-available card naming its missing source
 * (licensed index/sector feed, decision B2; macro adapter not built)
 * with a Retry that re-runs the real load. A successful load renders
 * the same headings; figure rendering waits for the backend and its
 * display spec — no figure is invented here.
 */
export function MarketScreen() {
  const { t } = useTranslation();
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        await getMarket();
        if (active) setError(null);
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

  const retry = () => {
    setLoading(true);
    setAttempt((count) => count + 1);
  };

  const sections = [
    { heading: t("market.indexHeading"), note: t("notAvailable.indexCards") },
    { heading: t("market.sectorMovesHeading"), note: t("notAvailable.sectorMoves") },
    { heading: t("market.breadthHeading"), note: t("notAvailable.breadth") },
    { heading: t("market.riskMeterHeading"), note: t("notAvailable.riskMeter") },
    { heading: t("market.fredHeading"), note: t("notAvailable.fred") },
    { heading: t("market.earningsHeading"), note: t("notAvailable.earnings") },
    { heading: t("market.deskWireHeading"), note: t("notAvailable.deskWire") },
    { heading: t("market.watchlistHeading"), note: t("notAvailable.watchlist") },
  ];

  return (
    <section className="screen" aria-label={t("market.heading")}>
      <div className="page-head">
        <h1 className="screen-heading">{t("market.heading")}</h1>
        <p className="muted">{t("market.subheading")}</p>
      </div>
      {loading ? (
        <LoadingSkeleton lines={4} label={t("common.loading")} />
      ) : (
        <div className="card-grid-wide">
          {sections.map((section) =>
            error ? (
              <NotAvailableCard
                key={section.heading}
                heading={section.heading}
                note={section.note}
                onRetry={retry}
              />
            ) : (
              <section key={section.heading} className="panel" aria-label={section.heading}>
                <h2>{section.heading}</h2>
              </section>
            ),
          )}
        </div>
      )}
    </section>
  );
}
