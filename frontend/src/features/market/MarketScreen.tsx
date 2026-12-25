import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, getMacro } from "../../api/client";
import type { MacroData } from "../../api/client";
import { formatIsoDate } from "@siftly/shared";
import { formatMacroValue } from "../../components/formatNumber";
import { FigureGuide } from "../../components/FigureGuide";
import { ErrorState, LoadingSkeleton } from "../../components/ScreenStates";
import type { View } from "../shell/views";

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

type MarketFocus = "global" | "us" | "pk";

/**
 * FE-06 Market overview:
 * Leads with real available Economic indicators (BLS / BEA / Treasury) and
 * a market selector + confirmed timestamp + source access. All unavailable
 * feeds (sessions, index cards, sector moves, breadth, risk meter, earnings,
 * desk wire, watchlist vs index) collapse into one compact Coverage details
 * disclosure instead of repeating unavailable boxes across the page.
 */
export function MarketScreen({
  onNavigate,
}: {
  onNavigate?: (view: View) => void;
  onOpenSurface?: (slug: string) => void;
}) {
  const { t, i18n } = useTranslation();
  const [macro, setMacro] = useState<MacroData | null>(null);
  const [macroError, setMacroError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const [marketFocus, setMarketFocus] = useState<MarketFocus>("global");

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

  const indicatorLabel = (id: string) =>
    KNOWN_INDICATOR_IDS.has(id) ? t(`market.macro.${id}`) : t("market.macroUnknownIndicator");

  const unitLabel = (unit: string) => {
    const normalized =
      unit === "%" ? "percent" : unit === "pp" ? "percentage_points" : unit.trim().toLowerCase();
    return KNOWN_UNIT_IDS.has(normalized)
      ? t(`market.macroUnits.${normalized}`)
      : t("market.macroUnits.unknown");
  };

  const valueLabel = (raw: string) => {
    const parsed = Number(raw);
    return Number.isFinite(parsed) ? formatMacroValue(parsed) : raw;
  };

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

  const retrievedAt =
    macro?.retrievedAt ||
    macro?.indicators.find((indicator) => indicator.retrievedAt)?.retrievedAt ||
    "";

  const renderMacro = () => {
    const heading = t("market.macroHeading");
    const headingElement = (
      <h2 className="panel-heading" tabIndex={-1} data-retry-focus="macro">
        {heading}
      </h2>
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
    return (
      <section className="panel stack macro-section" aria-label={heading}>
        <div className="spread">
          {headingElement}
          {retrievedAt ? (
            <span className="muted small">
              {t("market.lastConfirmed")}: {formatIsoDate(retrievedAt, i18n.language)}
            </span>
          ) : null}
        </div>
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
                  <th scope="col" className="sticky-col">
                    {t("market.macroIndicatorColumn")}
                  </th>
                  <th scope="col" className="number">
                    {t("market.macroValueColumn")}
                  </th>
                  <th scope="col">{t("market.macroSourceColumn")}</th>
                </tr>
              </thead>
              <tbody>
                {macro.indicators.map((indicator) => (
                  <tr key={indicator.id}>
                    <th scope="row" className="sticky-col">
                      <div className="stack" style={{ gap: 6 }}>
                        <div>
                          {indicatorLabel(indicator.id)}{" "}
                          {indicator.derived ? (
                            <span className="badge">{t("market.macroDerived")}</span>
                          ) : null}
                        </div>
                        {KNOWN_INDICATOR_IDS.has(indicator.id) ? (
                          <details className="inline-disclosure">
                            <summary>{t("market.definitionDisclosure")}</summary>
                            <FigureGuide
                              meaning={t(`figures.macro.${indicator.id}.meaning`)}
                              read={t(`figures.macro.${indicator.id}.read`)}
                            />
                          </details>
                        ) : null}
                      </div>
                    </th>
                    <td className="number" data-numeric="">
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
            <h3>{t("market.macroUnavailableHeading")}</h3>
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
    <section className="screen stack" aria-label={t("market.heading")}>
      <div className="market-top-bar">
        <div className="page-head">
          <h1 className="screen-heading">{t("market.heading")}</h1>
          <p className="muted">{t("market.subheading")}</p>
        </div>

        <div className="market-controls">
          <div className="pill-row" role="group" aria-label={t("market.selectorLabel")}>
            {(
              [
                ["global", "market.selectorGlobal"],
                ["us", "market.selectorUs"],
                ["pk", "market.selectorPk"],
              ] as const
            ).map(([focus, labelKey]) => (
              <button
                key={focus}
                type="button"
                className="pill"
                aria-pressed={marketFocus === focus}
                onClick={() => setMarketFocus(focus)}
              >
                {t(labelKey)}
              </button>
            ))}
          </div>
          {onNavigate ? (
            <button type="button" className="outline" onClick={() => onNavigate("sources")}>
              {t("nav.sources")}
            </button>
          ) : null}
        </div>
      </div>

      {marketFocus === "pk" ? (
        <div className="honest-note" role="status">
          {t("market.pakistanCoverageNote")}
        </div>
      ) : null}

      {renderMacro()}

      <details className="panel coverage-disclosure">
        <summary>
          <span>{t("market.coverageDetails", { count: unavailableSections.length })}</span>
          <span className="muted small">{t("market.coverageNote")}</span>
        </summary>
        <div className="coverage-list">
          {unavailableSections.map((section) => (
            <article key={section.heading} className="coverage-row">
              <strong>{section.heading}</strong>
              <p className="muted small">{section.note}</p>
            </article>
          ))}
        </div>
      </details>
    </section>
  );
}
