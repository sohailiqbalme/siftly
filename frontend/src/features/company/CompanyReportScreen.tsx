import { lazy, Suspense, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, getCompany, getPeers, saveAnalysis } from "../../api/client";
import type { CompanyDetail, Figure, PeerMetric } from "../../api/types";
import { EvidenceChip } from "../../components/EvidenceChip";
import { NumberLine } from "../../components/NumberLine";
import { ErrorState, LoadingSkeleton } from "../../components/ScreenStates";
import {
  formatMarketCapMillions,
  formatNumber,
  formatPercent,
  formatPrice,
} from "../../components/formatNumber";

/**
 * Company report screen (v3, Screen 2). Every figure comes from the real
 * backend through getCompany / getPeers; a figure the backend does not
 * have renders "Not available", never a guessed number. Sections with no
 * backend source yet (fair value, analyst ratings, ownership, insider
 * activity) render a plain not-available note, never an error state.
 */

const CHART_HEIGHT = 260;

// The chart library loads only with the company chart (M-P3-11): it is
// not in the initial bundle. React.lazy needs a default export, so the
// dynamic import wraps the Recharts chart in one.
const CompanyTrailChart = lazy(() =>
  import("recharts").then((recharts) => ({
    default: function CompanyTrailChartInner({
      data,
      label,
    }: {
      data: { point: number; value: number | null }[];
      label: string;
    }) {
      const { Line, LineChart, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } = recharts;
      return (
        <ResponsiveContainer width="100%" height={CHART_HEIGHT}>
          <LineChart data={data}>
            <XAxis dataKey="point" />
            <YAxis domain={["auto", "auto"]} />
            <Tooltip />
            <Legend />
            <Line type="monotone" dataKey="value" name={label} connectNulls={false} />
          </LineChart>
        </ResponsiveContainer>
      );
    },
  })),
);

function KeyFigure({
  label,
  figure,
  format,
}: {
  label: string;
  figure: Figure;
  format: (value: number) => string;
}) {
  const { t } = useTranslation();
  return (
    <div className="field">
      <span>{label}</span>
      {figure.value === null ? (
        <span className="muted">{t("analysis.notAvailable")}</span>
      ) : (
        <span className="number">{format(figure.value)}</span>
      )}
      <EvidenceChip source={figure.source} filedDate={figure.filedDate} figureName={label} />
    </div>
  );
}

function ScoreFigure({ label, figure }: { label: string; figure: Figure }) {
  const { t } = useTranslation();
  return (
    <div className="field">
      <span>{label}</span>
      {figure.value === null ? (
        <span className="muted">{t("notAvailable.scores")}</span>
      ) : (
        <>
          <span className="number">{formatNumber(figure.value)}</span>
          <EvidenceChip source={figure.source} filedDate={figure.filedDate} figureName={label} />
        </>
      )}
    </div>
  );
}

export function CompanyReportScreen({
  ticker,
  onOpenAssistant,
}: {
  ticker: string;
  onOpenAssistant: (ticker: string) => void;
}) {
  const { t, i18n } = useTranslation();
  const [detail, setDetail] = useState<CompanyDetail | null>(null);
  const [peers, setPeers] = useState<PeerMetric[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<{ message: string; requestId: string } | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);

  const [reloadNonce, setReloadNonce] = useState(0);

  useEffect(() => {
    // Reset the report state when the ticker (or reload) changes, so the
    // previous company's figures never linger under the new ticker. The
    // reset is synchronous state for the incoming load, not an external
    // subscription, so the effect-setState rule is disabled for these lines.
    /* eslint-disable react-hooks/set-state-in-effect */
    setDetail(null);
    setPeers([]);
    setLoadError(null);
    setLoading(true);
    /* eslint-enable react-hooks/set-state-in-effect */
    void (async () => {
      try {
        const [loadedDetail, loadedPeers] = await Promise.all([
          getCompany(ticker),
          getPeers(ticker),
        ]);
        setDetail(loadedDetail);
        setPeers(loadedPeers);
      } catch (err) {
        if (err instanceof ApiError) {
          setLoadError({
            message: err.displayMessage(t, i18n.language),
            requestId: err.requestId !== "-" ? err.requestId : "",
          });
        } else {
          setLoadError({ message: t("apiErrors.not_available"), requestId: "" });
        }
        setDetail(null);
        setPeers([]);
      } finally {
        setLoading(false);
      }
    })();
    // t and i18n.language are stable for the load; reloadNonce re-runs it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ticker, reloadNonce]);

  const handleRetry = () => {
    setLoading(true);
    setLoadError(null);
    setReloadNonce((nonce) => nonce + 1);
  };

  const handleSave = () => {
    setSaveError(null);
    void (async () => {
      try {
        await saveAnalysis();
      } catch (err) {
        if (err instanceof ApiError) {
          setSaveError(err.displayMessage(t, i18n.language));
        } else {
          setSaveError(t("apiErrors.not_available"));
        }
      }
    })();
  };

  if (loading && detail === null) {
    return (
      <div className="screen">
        <LoadingSkeleton lines={8} />
      </div>
    );
  }

  if (loadError !== null || detail === null) {
    return (
      <div className="screen">
        <ErrorState
          message={loadError?.message ?? t("apiErrors.not_available")}
          requestId={loadError?.requestId}
          retryLabel={t("common.retry")}
          onRetry={handleRetry}
        />
      </div>
    );
  }

  const keyFigures: { label: string; figure: Figure; format: (value: number) => string }[] = [
    { label: t("company.priceLabel"), figure: detail.price, format: formatPrice },
    {
      label: t("company.marketCapLabel"),
      figure: detail.marketCap,
      format: formatMarketCapMillions,
    },
    { label: t("peers.metricPe"), figure: detail.pe, format: (value) => formatNumber(value) },
    {
      label: t("company.epsGrowthLabel"),
      figure: detail.epsGrowth1y,
      format: formatPercent,
    },
  ];

  const scoreAreas: { label: string; figure: Figure }[] = [
    { label: t("analysis.value"), figure: detail.scores.value },
    { label: t("company.qualityLabel"), figure: detail.scores.quality },
    { label: t("company.growthLabel"), figure: detail.scores.growth },
  ];

  // The chart draws the first metric whose five-year trail has a real
  // value. Sector and index lines do not exist, so no invented line is
  // drawn. The peers response carries no period labels for the trail, so
  // the x-axis shows the honest point positions 1–5 (oldest to newest) and
  // no years are invented (D78).
  const chartMetric = peers.find((metric) => metric.trail.some((value) => value !== null));
  const chartData = chartMetric?.trail.map((value, index) => ({ point: index + 1, value })) ?? [];
  const chartText =
    chartMetric === undefined
      ? ""
      : `${chartMetric.label} — ${t("numberLine.trail5y")}: ${chartMetric.trail
          .map(
            (value, index) =>
              `${index + 1}: ${value === null ? t("analysis.notAvailable") : formatNumber(value)}`,
          )
          .join(", ")}.`;

  const verifiedFigures = peers.filter(
    (metric): metric is PeerMetric & { companyValue: number } => metric.companyValue !== null,
  );

  return (
    <div className="screen">
      <div className="stack">
        <div className="panel">
          <h2 className="screen-heading">
            <span className="ticker number">{detail.ticker}</span>
          </h2>
          <p>{detail.name}</p>
          <p className="muted">{detail.sector}</p>
          <div className="row">
            <button type="button" className="btn-accent" onClick={handleSave}>
              {t("company.saveAnalysis")}
            </button>
            <button type="button" onClick={() => window.print()}>
              {t("company.exportPdf")}
            </button>
            <button type="button" onClick={() => onOpenAssistant(detail.ticker)}>
              {t("assistant.heading")}
            </button>
          </div>
          {saveError !== null ? <ErrorState message={saveError} /> : null}
        </div>

        <section className="panel">
          <h2>{t("company.keyFiguresHeading")}</h2>
          <div className="card-grid">
            {keyFigures.map((figure) => (
              <KeyFigure
                key={figure.label}
                label={figure.label}
                figure={figure.figure}
                format={figure.format}
              />
            ))}
          </div>
        </section>

        <section className="panel">
          <h2>{t("company.scoresHeading")}</h2>
          <p className="muted">{t("company.scoresNote")}</p>
          <div className="card-grid">
            {scoreAreas.map((score) => (
              <ScoreFigure key={score.label} label={score.label} figure={score.figure} />
            ))}
          </div>
        </section>

        <section>
          <h2>{t("company.numberLinesHeading")}</h2>
          {peers.length === 0 ? (
            <p role="status" className="muted">
              {t("peers.noMetrics")}
            </p>
          ) : (
            <div className="stack">
              {peers.map((metric) => (
                <NumberLine
                  key={metric.metric}
                  label={metric.label}
                  companyTicker={detail.ticker}
                  companyName={detail.name}
                  companyValue={metric.companyValue}
                  peers={metric.peers}
                  median={metric.median}
                  min={metric.min}
                  max={metric.max}
                  trail={metric.trail}
                  source={t("sources.cards.0.name")}
                  filedDate={null}
                  formatValue={(value) => formatNumber(value)}
                />
              ))}
            </div>
          )}
        </section>

        <section className="panel">
          <h2>{t("company.fairValueHeading")}</h2>
          <p className="muted">{t("company.fairValueNote")}</p>
          {detail.fairValue === null ? (
            <p role="status" className="muted">
              {t("notAvailable.fairValue")}
            </p>
          ) : (
            // Future UI pending D69: renders when the backend provides a
            // fair value. mapReportToDetail sets fairValue: null today, so
            // this branch is unreached in production until then.
            <div className="card-grid">
              <div className="field">
                <span>{t("company.fairValueCautious")}</span>
                <span className="number">{formatPrice(detail.fairValue.cautious)}</span>
              </div>
              <div className="field">
                <span>{t("company.fairValueBase")}</span>
                <span className="number">{formatPrice(detail.fairValue.base)}</span>
              </div>
              <div className="field">
                <span>{t("company.fairValueOptimistic")}</span>
                <span className="number">{formatPrice(detail.fairValue.optimistic)}</span>
              </div>
            </div>
          )}
          {detail.fairValue !== null ? (
            <>
              <h3>{t("company.fairValueAssumptions")}</h3>
              <div className="stack">
                {detail.fairValue.assumptions.map((assumption) => (
                  <p key={assumption}>{assumption}</p>
                ))}
              </div>
            </>
          ) : null}
        </section>

        <section className="panel">
          <h2>
            {chartMetric === undefined
              ? t("numberLine.trail5y")
              : `${chartMetric.label}: ${t("numberLine.trail5y")}`}
          </h2>
          {chartMetric === undefined ? (
            <ErrorState message={t("notAvailable.chart")} />
          ) : (
            <>
              <div
                role="img"
                aria-label={`${chartMetric.label}, ${t("numberLine.trail5y")}`}
                aria-describedby="company-chart-text"
              >
                <Suspense fallback={<p role="status">{t("common.loading")}</p>}>
                  <CompanyTrailChart data={chartData} label={chartMetric.label} />
                </Suspense>
              </div>
              <p id="company-chart-text" className="small muted">
                {chartText}
              </p>
            </>
          )}
        </section>

        <section className="panel">
          <h2>{t("company.analystHeading")}</h2>
          <p role="status" className="muted">
            {t("notAvailable.analysts")}
          </p>
        </section>

        <section className="panel">
          <h2>{t("company.ownershipHeading")}</h2>
          <p role="status" className="muted">
            {t("notAvailable.ownership")}
          </p>
        </section>

        <section className="panel">
          <h2>{t("company.summaryHeading")}</h2>
          {detail.summary === "" ? (
            <ErrorState
              message={`${t("analysis.explanationHeading")}: ${t("analysis.notAvailable")}`}
              retryLabel={t("common.retry")}
              onRetry={handleRetry}
            />
          ) : (
            <>
              <p>{detail.summary}</p>
              <p role="status">
                {detail.summaryVerifierPassed
                  ? t("company.verifierPassed")
                  : t("company.verifierFailed")}
              </p>
              {!detail.summaryVerifierPassed && verifiedFigures.length > 0 ? (
                <div className="stack">
                  {verifiedFigures.map((metric) => (
                    <p key={metric.metric} className="row">
                      <span>{metric.label}</span>
                      <span className="number">{formatNumber(metric.companyValue)}</span>
                    </p>
                  ))}
                </div>
              ) : null}
            </>
          )}
        </section>

        <section className="panel">
          <h2>{t("company.insidersHeading")}</h2>
          <p role="status" className="muted">
            {t("notAvailable.insiders")}
          </p>
        </section>
      </div>
    </div>
  );
}
