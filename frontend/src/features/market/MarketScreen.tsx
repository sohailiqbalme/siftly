import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, getMacro } from "../../api/client";
import type { MacroData } from "../../api/client";
import { NotAvailableCard } from "../../components/NotAvailableCard";
import { ErrorState, LoadingSkeleton } from "../../components/ScreenStates";

/**
 * Market overview (v6 §8.1): "Is risk building up?" — index cards,
 * sector heatmap, breadth, risk dials, BLS/BEA/Treasury macro, earnings
 * calendar, desk wire and watchlist-vs-index.
 *
 * Macro is real: getMacro() reads GET /api/v1/acquisition/macro and the
 * section renders each indicator with its value, unit, source and
 * observed date (derived values labelled), plus every indicator the
 * backend could not supply, named with its source and reason. A
 * whole-request failure shows the error with a Retry. Every other
 * section still has no connected source (licensed index/sector feed,
 * decision B2) and fails closed as an honest Not-available card naming
 * its missing source — no figure is invented here.
 */
export function MarketScreen() {
  const { t, i18n } = useTranslation();
  const [macro, setMacro] = useState<MacroData | null>(null);
  const [macroError, setMacroError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const loaded = await getMacro();
        if (active) {
          setMacro(loaded);
          setMacroError(null);
        }
      } catch (err) {
        if (active && err instanceof ApiError) {
          setMacro(null);
          setMacroError(err);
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
    setMacroError(null);
    setAttempt((count) => count + 1);
  };

  // Indicator labels live in i18n (market.macro.<id>); an id the bundle
  // does not know yet shows as itself rather than a blank or a guess.
  const indicatorLabel = (id: string) => t(`market.macro.${id}`, { defaultValue: id });

  const unavailableSections = [
    { heading: t("market.indexHeading"), note: t("notAvailable.indexCards") },
    { heading: t("market.sectorMovesHeading"), note: t("notAvailable.sectorMoves") },
    { heading: t("market.breadthHeading"), note: t("notAvailable.breadth") },
    { heading: t("market.riskMeterHeading"), note: t("notAvailable.riskMeter") },
    { heading: t("market.earningsHeading"), note: t("notAvailable.earnings") },
    { heading: t("market.deskWireHeading"), note: t("notAvailable.deskWire") },
    { heading: t("market.watchlistHeading"), note: t("notAvailable.watchlist") },
  ];

  const renderMacro = () => {
    const heading = t("market.fredHeading");
    if (loading) {
      return (
        <section className="panel stack" aria-label={heading}>
          <h3>{heading}</h3>
          <LoadingSkeleton lines={4} label={t("common.loading")} />
        </section>
      );
    }
    if (macroError !== null || macro === null) {
      return (
        <section className="panel stack" aria-label={heading}>
          <h3>{heading}</h3>
          <ErrorState
            message={
              macroError?.displayMessage((key: string) => t(key), i18n.language) ??
              t("notAvailable.fred")
            }
            requestId={macroError?.requestId}
            retryLabel={t("common.retry")}
            onRetry={retry}
          />
        </section>
      );
    }
    return (
      <section className="panel stack" aria-label={heading}>
        <h3>{heading}</h3>
        {macro.indicators.length === 0 && macro.unavailable.length === 0 ? (
          <p role="status" className="muted">
            {t("market.macroEmpty")}
          </p>
        ) : null}
        {macro.indicators.length > 0 ? (
          <div className="table-scroll">
            <table className="data-table">
              <caption className="muted small">{heading}</caption>
              <thead>
                <tr>
                  <th scope="col">{t("market.macroIndicatorColumn")}</th>
                  <th scope="col" className="number">
                    {t("market.macroValueColumn")}
                  </th>
                  <th scope="col">{t("market.macroSourceColumn")}</th>
                </tr>
              </thead>
              <tbody>
                {macro.indicators.map((indicator) => (
                  <tr key={indicator.id}>
                    <th scope="row">
                      {indicatorLabel(indicator.id)}{" "}
                      {indicator.derived ? (
                        <span className="badge badge-amber">{t("market.macroDerived")}</span>
                      ) : null}
                    </th>
                    <td className="number mono">
                      {indicator.value}
                      {indicator.unit ? ` ${indicator.unit}` : ""}
                    </td>
                    <td className="muted small">
                      {indicator.source}
                      {indicator.period ? ` · ${indicator.period}` : ""}
                      {indicator.observedOn ? ` · ${indicator.observedOn}` : ""}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
        {macro.indicators.some((indicator) => indicator.derived) ? (
          <p className="muted small">{t("market.macroDerivedNote")}</p>
        ) : null}
        {macro.unavailable.length > 0 ? (
          <div className="stack">
            <h4>{t("market.macroUnavailableHeading")}</h4>
            <ul className="stack">
              {macro.unavailable.map((item) => (
                <li key={item.id} className="muted">
                  {item.reason
                    ? t("market.macroUnavailable", {
                        label: indicatorLabel(item.id),
                        source: item.source,
                        reason: item.reason,
                      })
                    : t("market.macroUnavailableNoReason", {
                        label: indicatorLabel(item.id),
                        source: item.source,
                      })}
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </section>
    );
  };

  return (
    <section className="screen" aria-label={t("market.heading")}>
      <div className="page-head">
        <h2 className="screen-heading">{t("market.heading")}</h2>
        <p className="muted">{t("market.subheading")}</p>
      </div>
      <div className="card-grid-wide">
        {unavailableSections.slice(0, 4).map((section) => (
          <NotAvailableCard
            key={section.heading}
            heading={section.heading}
            note={section.note}
            onRetry={retry}
          />
        ))}
        {renderMacro()}
        {unavailableSections.slice(4).map((section) => (
          <NotAvailableCard
            key={section.heading}
            heading={section.heading}
            note={section.note}
            onRetry={retry}
          />
        ))}
      </div>
    </section>
  );
}
