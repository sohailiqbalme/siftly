import { lazy, Suspense, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, getCompany, getFigureEvidence, getPeers, saveAnalysis } from "../../api/client";
import type {
  CompanyDetail,
  ComputedMetric,
  Figure,
  FigureEvidence,
  PeerMetric,
} from "../../api/types";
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
      // Points are 1–5 for a peer trail, or the real backend period
      // labels for a fallback chart_series — never invented years.
      data: { point: number | string; value: number | null }[];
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
  // The evidence modal (Mac, acef153): the modal itself is declared once
  // here, not inside the load effect, so it survives the review's single
  // merged effect above.
  const [evidenceModal, setEvidenceModal] = useState<{
    title: string;
    loading: boolean;
    evidence: FigureEvidence;
  } | null>(null);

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
        const loadedDetail = await getCompany(ticker);
        let loadedPeers: PeerMetric[] = [];
        try {
          loadedPeers = await getPeers(ticker);
        } catch {
          // If the backend has fewer than 3 sector peers or no comparison yet,
          // keep the rest of the SEC EDGAR report intact instead of failing.
          loadedPeers = [];
        }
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

  const openFigureEvidence = (figureId: string, title: string, fallback: FigureEvidence) => {
    setEvidenceModal({
      title,
      loading: Boolean(detail?.companyId && detail?.reportId),
      evidence: fallback,
    });
    if (detail?.companyId && detail?.reportId) {
      void (async () => {
        try {
          const fresh = await getFigureEvidence(detail.companyId!, detail.reportId!, figureId);
          setEvidenceModal((prev) =>
            prev && prev.title === title ? { title, loading: false, evidence: fresh } : prev,
          );
        } catch {
          setEvidenceModal((prev) => (prev ? { ...prev, loading: false } : prev));
        }
      })();
    }
  };

  // The chart draws the first metric whose five-year trail has a real
  // value, falling back to multi-period chart_series from the company
  // report. Sector and index lines do not exist, so no invented line is
  // drawn. The peers response carries no period labels for the trail, so
  // the x-axis shows the honest point positions 1–5 (oldest to newest) and
  // no years are invented (D78); a fallback series names its real backend
  // periods instead.
  const chartMetric = peers.find((metric) => metric.trail.some((value) => value !== null));
  const fallbackSeries = !chartMetric
    ? detail.chartSeries?.find((series) => series.values.some((value) => value !== null))
    : undefined;
  const chartLabel = chartMetric?.label ?? fallbackSeries?.name ?? "";
  const chartData: { point: string | number; value: number | null }[] = chartMetric
    ? chartMetric.trail.map((value, index) => ({ point: index + 1, value }))
    : fallbackSeries
      ? fallbackSeries.values.map((value, index) => ({
          point: fallbackSeries.periods[index] ?? String(index + 1),
          value,
        }))
      : [];
  // The text alternative names every point (M-P3-01): positions 1–5 for a
  // peer trail, the real backend periods for a fallback series.
  const chartText = chartMetric
    ? `${chartMetric.label} — ${t("numberLine.trail5y")}: ${chartMetric.trail
        .map(
          (value, index) =>
            `${index + 1}: ${value === null ? t("analysis.notAvailable") : formatNumber(value)}`,
        )
        .join(", ")}.`
    : fallbackSeries
      ? `${fallbackSeries.name}: ${fallbackSeries.values
          .map(
            (value, index) =>
              `${fallbackSeries.periods[index] ?? String(index + 1)}: ${
                value === null ? t("analysis.notAvailable") : formatNumber(value)
              }`,
          )
          .join(", ")}.`
      : "";

  const verifiedFigures = peers.filter(
    (metric): metric is PeerMetric & { companyValue: number } => metric.companyValue !== null,
  );
  const comparedPeerMetricIds = new Set(
    peers
      .filter((peer) => peer.peers.length > 0 && peer.median !== null)
      .map((peer) => peer.metric),
  );
  // Keep one representative row per metric (preferring the latest computed period) so multi-year filings stay scannable.
  const latestByMetric = new Map<string, ComputedMetric>();
  for (const metric of detail.computedMetrics ?? []) {
    if (comparedPeerMetricIds.has(metric.metricId)) continue;
    const prev = latestByMetric.get(metric.metricId);
    if (!prev) {
      latestByMetric.set(metric.metricId, metric);
      continue;
    }
    const prevComputed = prev.status === "computed";
    const nextComputed = metric.status === "computed";
    if (
      (nextComputed && !prevComputed) ||
      (nextComputed === prevComputed && metric.periodEnd > prev.periodEnd)
    ) {
      latestByMetric.set(metric.metricId, metric);
    }
  }
  const computedMetrics = Array.from(latestByMetric.values());
  const riskFindings = detail.riskFindings ?? [];

  return (
    <div className="screen">
      <div className="stack">
        <div className="clay-card stack">
          <div className="row-between">
            <div className="stack">
              <div className="row">
                <span className="badge badge-indigo">{detail.sector}</span>
                {detail.dataQuality?.provenanceComplete ? (
                  <span className="badge badge-mint">{t("analysis.dataQualityHeading")}</span>
                ) : null}
              </div>
              <h2 className="screen-heading">
                <span className="ticker number">{detail.ticker}</span>
              </h2>
              <p>{detail.name}</p>
            </div>
            <div className="row">
              <button type="button" className="btn-accent" onClick={handleSave}>
                {t("company.saveAnalysis")}
              </button>
              <button type="button" className="pill" onClick={() => window.print()}>
                {t("company.exportPdf")}
              </button>
              <button type="button" className="pill" onClick={() => onOpenAssistant(detail.ticker)}>
                {t("assistant.heading")}
              </button>
            </div>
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
            {chartLabel
              ? `${chartLabel}: ${t("numberLine.trail5y")}`
              : t("numberLine.trail5y")}
          </h2>
          {chartData.length === 0 ? (
            <ErrorState message={t("notAvailable.chart")} />
          ) : (
            <>
              <div
                role="img"
                aria-label={`${chartLabel}, ${t("numberLine.trail5y")}`}
                aria-describedby="company-chart-text"
              >
                <Suspense fallback={<p role="status">{t("common.loading")}</p>}>
                  <CompanyTrailChart data={chartData} label={chartLabel} />
                </Suspense>
              </div>
              <p id="company-chart-text" className="small muted">
                {chartText}
              </p>
            </>
          )}
        </section>

        {computedMetrics.length > 0 ? (
          <section className="panel stack">
            <div className="row-between">
              <h2>{t("company.fundamentalsHeading")}</h2>
              <span className="badge badge-indigo number">{computedMetrics.length}</span>
            </div>
            <div className="metrics-grid">
              {computedMetrics.map((metric) => (
                <article key={metric.metricId} className="metric-clay-tile">
                  <div className="row-between">
                    <span className="small muted">{metric.metricId}</span>
                    <span
                      className={`badge ${
                        metric.status === "computed" ? "badge-mint" : "badge-amber"
                      }`}
                    >
                      {metric.status === "computed"
                        ? t("analysis.statusComputed")
                        : metric.status === "insufficient_data"
                          ? t("analysis.statusInsufficientData")
                          : t("analysis.statusNotApplicable")}
                    </span>
                  </div>
                  <h3>{metric.name}</h3>
                  <p className="stat-card-value number">
                    {metric.value === null
                      ? t("analysis.notAvailable")
                      : `${formatNumber(metric.value)}${metric.unit ? ` ${metric.unit}` : ""}`}
                  </p>
                  <div className="row-between">
                    <span className="small muted">{metric.periodEnd}</span>
                    <button
                      type="button"
                      className="evidence-chip"
                      onClick={() =>
                        openFigureEvidence(
                          `metric:${metric.metricId}:${metric.periodEnd}`,
                          metric.name,
                          metric.evidence,
                        )
                      }
                    >
                      {t("analysis.viewEvidence")}
                    </button>
                  </div>
                </article>
              ))}
            </div>
          </section>
        ) : null}

        {riskFindings.length > 0 ? (
          <section className="panel stack">
            <div className="row-between">
              <h2>{t("company.riskRulesHeading")}</h2>
              <span className="badge badge-coral number">{riskFindings.length}</span>
            </div>
            <div className="card-grid-wide">
              {riskFindings.map((finding) => (
                <article key={finding.findingId} className="metric-clay-tile stack">
                  <div className="row-between">
                    <span className="small muted">{finding.ruleId}</span>
                    <span className={`badge ${finding.triggered ? "badge-coral" : "badge-mint"}`}>
                      {finding.triggered ? t("analysis.triggered") : t("analysis.notTriggered")}
                    </span>
                  </div>
                  <h3>{finding.name}</h3>
                  <p className="small muted">{finding.reason}</p>
                  <div className="row-between">
                    <span className="badge">
                      {finding.label === "risk_finding"
                        ? t("analysis.labelRiskFinding")
                        : t("analysis.labelNeutral")}
                    </span>
                    <button
                      type="button"
                      className="evidence-chip"
                      onClick={() =>
                        openFigureEvidence(
                          `finding:${finding.ruleId}`,
                          finding.name,
                          finding.evidence,
                        )
                      }
                    >
                      {t("analysis.viewEvidence")}
                    </button>
                  </div>
                </article>
              ))}
            </div>
          </section>
        ) : null}

        {detail.dataQuality ? (
          <section className="glass-panel stack">
            <div className="row-between">
              <h2>{t("company.dataQualityHeading")}</h2>
              <span
                className={`badge ${
                  detail.dataQuality.provenanceComplete ? "badge-mint" : "badge-amber"
                }`}
              >
                {detail.dataQuality.status === "available"
                  ? t("analysis.statusComputed")
                  : t("analysis.notAvailable")}
              </span>
            </div>
            {detail.dataQuality.reason ? (
              <p className="muted">{detail.dataQuality.reason}</p>
            ) : null}
          </section>
        ) : null}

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

      {evidenceModal ? (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label={t("company.evidenceModalTitle")}
        >
          <div className="modal-glass stack">
            <div className="row-between">
              <h2>{evidenceModal.title}</h2>
              <button type="button" className="pill" onClick={() => setEvidenceModal(null)}>
                {t("company.closeModal")}
              </button>
            </div>
            <p className="small muted">{t("company.evidenceModalTitle")}</p>
            {evidenceModal.loading ? (
              <p className="small muted">{t("company.loadingEvidence")}</p>
            ) : null}
            <div className="stack">
              <p>
                <strong>{evidenceModal.evidence.source}</strong> ·{" "}
                <span className="muted">{evidenceModal.evidence.filingOrField}</span>
              </p>
              {evidenceModal.evidence.formula ? (
                <p className="panel small">
                  <code>{evidenceModal.evidence.formula}</code>
                </p>
              ) : null}
              {Object.keys(evidenceModal.evidence.inputs).length > 0 ? (
                <div className="table-scroll">
                  <table className="data-table">
                    <tbody>
                      {Object.entries(evidenceModal.evidence.inputs).map(([key, val]) => (
                        <tr key={key}>
                          <th>{key}</th>
                          <td className="number">{val}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="small muted">{t("company.noEvidenceDetail")}</p>
              )}
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
