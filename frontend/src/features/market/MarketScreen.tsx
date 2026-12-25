import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, getMacro } from "../../api/client";
import type { MacroData } from "../../api/client";
import { formatIsoDate } from "@siftly/shared";
import { formatMacroValue } from "../../components/formatNumber";
import { FigureGuide } from "../../components/FigureGuide";
import { NotAvailableCard } from "../../components/NotAvailableCard";
import { ErrorState, LoadingSkeleton } from "../../components/ScreenStates";

/**
 * Market overview (v6 §8.1): "Is risk building up?" — index cards,
 * sector heatmap, breadth, risk dials, BLS/BEA/Treasury macro, earnings
 * calendar, desk wire and watchlist-vs-index.
 *
 * Macro is real: getMacro() reads GET /api/v1/acquisition/macro and the
 * section renders each indicator with its value, translated unit,
 * source, period, observed date and retrieved date (calculated values
 * labelled), plus every indicator the backend could not supply, named
 * with its source and a translated reason code — never a backend
 * English sentence. BLS/BEA/Treasury attribution is always shown. A
 * whole-request failure shows the error with a Retry that reloads
 * macro only. Every other section still has no connected source (the
 * free end-of-day price providers supply no index/sector feed) and
 * fails closed as an honest Not-available card naming its missing
 * source, with no Retry that could not change it — no figure is
 * invented here.
 */

const KNOWN_INDICATOR_IDS = new Set([
  "treasury_2y",
  "treasury_10y",
  "treasury_10y_2y_spread",
  "cpi_yoy",
  "core_cpi_yoy",
  "unemployment_rate",
  "real_gdp_growth",
  "pce_yoy",
  "core_pce_yoy",
]);

const KNOWN_UNIT_IDS = new Set(["percent", "percentage_points", "percent_annual_rate"]);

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
        if (active) {
          // A failure is never presented as an empty macro result.
          setMacro(null);
          setMacroError(
            err instanceof ApiError ? err : new ApiError({ code: "network_error", message: "" }, 0),
          );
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

  // Indicator labels live in i18n (market.macro.<id>). An id the bundle
  // does not know is never rendered as raw snake_case: it gets the
  // generic translated label instead.
  const indicatorLabel = (id: string) =>
    KNOWN_INDICATOR_IDS.has(id) ? t(`market.macro.${id}`) : t("market.macroUnknownIndicator");

  // Units arrive as backend codes (percent / percentage_points /
  // percent_annual_rate) and are translated; a legacy symbol unit
  // (% / pp) maps to the same words, anything else is named honestly
  // as not recognised rather than echoed.
  const unitLabel = (unit: string) => {
    const normalized =
      unit === "%" ? "percent" : unit === "pp" ? "percentage_points" : unit.trim().toLowerCase();
    return KNOWN_UNIT_IDS.has(normalized)
      ? t(`market.macroUnits.${normalized}`)
      : t("market.macroUnits.unknown");
  };

  // Reason codes are translated; an unknown code gets the generic
  // message, so an English backend sentence or env-var name can never
  // appear in the Urdu UI.
  // Macro values arrive as strings in percent units; render them
  // rounded through the shared layer, never as the raw stored string.
  const valueLabel = (raw: string) => {
    const parsed = Number(raw);
    return Number.isFinite(parsed) ? formatMacroValue(parsed) : raw;
  };

  // Periods arrive as ISO dates or year-month; both read as human
  // dates, anything else (e.g. "Q3 2026") is already plain.
  const periodLabel = (period: string) =>
    /^\d{4}-\d{2}$/.test(period)
      ? formatIsoDate(`${period}-01`, i18n.language).replace(/^\d+\s/, "")
      : /^\d{4}-\d{2}-\d{2}$/.test(period)
        ? formatIsoDate(period, i18n.language)
        : period;

  const reasonLabel = (code: string) =>
    t(`market.macroReasons.${code}`, { defaultValue: t("market.macroReasons.unknown") });

  const unavailableSections = [
    { heading: t("market.sessionsHeading"), note: t("notAvailable.sessions") },
    { heading: t("market.indexHeading"), note: t("notAvailable.indexCards") },
    { heading: t("market.sectorMovesHeading"), note: t("notAvailable.sectorMoves") },
    { heading: t("market.breadthHeading"), note: t("notAvailable.breadth") },
    { heading: t("market.riskMeterHeading"), note: t("notAvailable.riskMeter") },
    { heading: t("market.earningsHeading"), note: t("notAvailable.earnings") },
    { heading: t("market.deskWireHeading"), note: t("notAvailable.deskWire") },
    { heading: t("market.watchlistHeading"), note: t("notAvailable.watchlist") },
  ];

  const renderMacro = () => {
    const heading = t("market.macroHeading");
    const headingElement = (
      <h3 tabIndex={-1} data-retry-focus="macro">
        {heading}
      </h3>
    );
    if (loading) {
      return (
        <section className="panel stack macro-section" aria-label={heading}>
          {headingElement}
          <LoadingSkeleton lines={4} label={t("common.loading")} />
        </section>
      );
    }
    if (macroError !== null || macro === null) {
      return (
        <section className="panel stack macro-section" aria-label={heading}>
          {headingElement}
          <ErrorState
            message={
              macroError?.displayMessage((key: string) => t(key), i18n.language) ??
              t("notAvailable.macro")
            }
            requestId={macroError?.requestId}
            retryLabel={t("common.retry")}
            onRetry={retry}
            retryFocusKey="macro"
          />
          <p className="muted small">{t("market.macroAttribution")}</p>
        </section>
      );
    }
    const retrievedAt =
      macro.retrievedAt ||
      macro.indicators.find((indicator) => indicator.retrievedAt)?.retrievedAt ||
      "";
    return (
      <section className="panel stack macro-section" aria-label={heading}>
        {headingElement}
        {macro.indicators.length === 0 && macro.unavailable.length === 0 ? (
          <p role="status" className="muted">
            {t("market.macroEmpty")}
          </p>
        ) : null}
        {macro.indicators.length > 0 ? (
          <div
            className="table-scroll"
            tabIndex={0}
            role="region"
            aria-label={t("market.macroCaption")}
          >
            <table className="data-table">
              <caption className="muted small">{t("market.macroCaption")}</caption>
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
                        <span className="badge">{t("market.macroDerived")}</span>
                      ) : null}
                      {KNOWN_INDICATOR_IDS.has(indicator.id) ? (
                        <FigureGuide
                          meaning={t(`figures.macro.${indicator.id}.meaning`)}
                          read={t(`figures.macro.${indicator.id}.read`)}
                        />
                      ) : null}
                    </th>
                    <td className="number">
                      <bdi className="mono">{valueLabel(indicator.value)}</bdi>{" "}
                      <span>{unitLabel(indicator.unit)}</span>
                    </td>
                    <td className="muted small">
                      {indicator.source ? <bdi>{indicator.source}</bdi> : null}
                      {indicator.period ? (
                        <>
                          {" · "}
                          <bdi>{periodLabel(indicator.period)}</bdi>
                        </>
                      ) : null}
                      {indicator.observedOn ? (
                        <>
                          {" · "}
                          {t("market.macroObserved", {
                            date: formatIsoDate(indicator.observedOn, i18n.language),
                          })}
                        </>
                      ) : null}
                      {indicator.retrievedAt ? (
                        <>
                          {" · "}
                          {t("market.macroRetrieved", {
                            date: formatIsoDate(indicator.retrievedAt, i18n.language),
                          })}
                        </>
                      ) : null}
                      {indicator.attribution ? (
                        <>
                          {" · "}
                          <bdi>{indicator.attribution}</bdi>
                        </>
                      ) : null}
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
                  {t("market.macroUnavailable", {
                    label: indicatorLabel(item.id),
                    source: item.source,
                    reason: reasonLabel(item.reasonCode),
                  })}
                  {item.retrievedAt
                    ? ` · ${t("market.macroRetrieved", {
                        date: formatIsoDate(item.retrievedAt, i18n.language),
                      })}`
                    : ""}
                </li>
              ))}
            </ul>
          </div>
        ) : null}
        <p className="muted small">
          {t("market.macroAttribution")}
          {retrievedAt
            ? ` ${t("market.macroRetrieved", {
                date: formatIsoDate(retrievedAt, i18n.language),
              })}.`
            : ""}
          {macro.attribution ? (
            <>
              {" "}
              <bdi>{macro.attribution}</bdi>
            </>
          ) : null}
        </p>
      </section>
    );
  };

  return (
    <section className="screen" aria-label={t("market.heading")}>
      <div className="page-head">
        <h1 className="screen-heading">{t("market.heading")}</h1>
        <p className="muted">{t("market.subheading")}</p>
      </div>
      <div className="card-grid-wide">
        {unavailableSections.slice(0, 4).map((section) => (
          <NotAvailableCard key={section.heading} heading={section.heading} note={section.note} />
        ))}
      </div>
      {renderMacro()}
      <div className="card-grid-wide">
        {unavailableSections.slice(4).map((section) => (
          <NotAvailableCard key={section.heading} heading={section.heading} note={section.note} />
        ))}
      </div>
    </section>
  );
}
