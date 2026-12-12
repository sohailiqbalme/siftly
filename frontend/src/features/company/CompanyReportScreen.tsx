import { lazy, Suspense, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  ApiError,
  explainCompany,
  getCompany,
  getFigureEvidence,
  getLatestPriceInfo,
  getPeers,
  saveAnalysis,
} from "../../api/client";
import type { CompanyExplanation, LatestPriceInfo } from "../../api/client";
import { formatIsoDate } from "../../components/formatDate";
import type {
  CompanyDetail,
  ComputedMetric,
  Figure,
  FigureEvidence,
  PeerMetric,
} from "../../api/types";
import { EvidenceChip } from "../../components/EvidenceChip";
import { Icon } from "../../components/Icon";
import { NotAvailableCard } from "../../components/NotAvailableCard";
import { NumberLine } from "../../components/NumberLine";
import { ErrorState, LoadingSkeleton } from "../../components/ScreenStates";
import { formatFigure, formatNumber } from "../../components/formatNumber";
import { formatMetricValue, metricSlug } from "../../components/metricGuide";
import { FigureGuide, MetricGuide } from "../../components/FigureGuide";
import { plainDisplayText } from "../../components/plainText";

/**
 * Company page (v6 §8.3): header, tabs (Overview / Financials / Peers /
 * Valuation / Ownership / Filings / Evidence) and a right rail. Every
 * figure comes from the real backend through getCompany / getPeers; a
 * figure the backend does not have renders "Not available" naming its
 * missing source, never a guessed number. The raw end-of-day close is
 * never displayed (free-provider terms): the header and key figure
 * show only the price-data labelling (getLatestPriceInfo: as-of date,
 * provider, currency, staleness) next to figures calculated from the
 * stored bars, with loading, error and no-data as three distinct
 * states. Day/52-week ranges, candlesticks, fair value and
 * Value/Quality/Growth scores (D69), 13F ownership, analyst counts
 * and insider filings have no connected source. The summary is the
 * deterministic line set built from the
 * fetched report (D79) — no /explain POST on mount. A plain-words
 * explanation is available only through an explicit button, labelled
 * with where the verified figures are sent.
 */

const CHART_HEIGHT = 260;

const CompanyTrailChart = lazy(() =>
  import("recharts").then((recharts) => ({
    default: function CompanyTrailChartInner({
      data,
      label,
      formatValue,
    }: {
      data: { point: number | string; value: number | null }[];
      label: string;
      formatValue: (value: number) => string;
    }) {
      const { Line, LineChart, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } = recharts;
      return (
        <ResponsiveContainer width="100%" height={CHART_HEIGHT}>
          <LineChart data={data}>
            <XAxis dataKey="point" />
            <YAxis
              domain={["auto", "auto"]}
              tickFormatter={(value: number) => formatValue(value)}
            />
            <Tooltip
              formatter={(value) => [
                typeof value === "number" ? formatValue(value) : String(value ?? ""),
                label,
              ]}
            />
            <Legend />
            <Line type="monotone" dataKey="value" name={label} connectNulls={false} />
          </LineChart>
        </ResponsiveContainer>
      );
    },
  })),
);

type CompanyTab =
  "overview" | "financials" | "peers" | "valuation" | "ownership" | "filings" | "evidence";

function KeyFigure({
  label,
  figure,
  format,
  display,
  meaning,
  read,
}: {
  label: string;
  figure: Figure;
  format: (value: number) => string;
  meaning?: string;
  read?: string;
  /** Verbatim display text (e.g. price-data as-of labelling — never a
   * raw price); wins over the numeric format when present. */
  display?: string;
}) {
  const { t } = useTranslation();
  return (
    <div className="field">
      <span>{label}</span>
      {display !== undefined ? (
        <span className="number mono">{display}</span>
      ) : figure.value === null ? (
        <span className="muted">{t("analysis.notAvailable")}</span>
      ) : (
        <span className="number">{format(figure.value)}</span>
      )}
      <EvidenceChip source={figure.source} filedDate={figure.filedDate} figureName={label} />
      <FigureGuide meaning={meaning} read={read} />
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
          <span className="number">{formatNumber(figure.value, 1)}</span>
          <EvidenceChip source={figure.source} filedDate={figure.filedDate} figureName={label} />
        </>
      )}
      <FigureGuide meaning={t("figures.key.scores.meaning")} read={t("figures.key.scores.read")} />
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
  // Price-data labelling state machine: loading, loaded (info or null
  // for no stored bar) and error are three distinct states — an error
  // is never silently shown as "no data", and loading never as either.
  const [priceState, setPriceState] = useState<
    { kind: "loading" } | { kind: "loaded"; info: LatestPriceInfo | null } | { kind: "error" }
  >({ kind: "loading" });
  const [explanation, setExplanation] = useState<CompanyExplanation | null>(null);
  const [explainState, setExplainState] = useState<"idle" | "loading" | "error">("idle");
  const [peers, setPeers] = useState<PeerMetric[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<{ message: string; requestId: string } | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [tab, setTab] = useState<CompanyTab>("overview");

  const [reloadNonce, setReloadNonce] = useState(0);
  const [showAllPeriods, setShowAllPeriods] = useState(false);
  // The evidence modal (Mac, acef153): the modal itself is declared once
  // here, not inside the load effect, so it survives the review's single
  // merged effect above.
  const [evidenceModal, setEvidenceModal] = useState<{
    title: string;
    loading: boolean;
    evidence: FigureEvidence;
    /** Internal reference (metric/rule code) — shown only inside this
     * evidence receipt, labelled as a reference. */
    reference?: string;
  } | null>(null);

  useEffect(() => {
    // Reset the report state when the ticker (or reload) changes, so the
    // previous company's figures never linger under the new ticker. The
    // reset is synchronous state for the incoming load, not an external
    // subscription, so the effect-setState rule is disabled for these lines.
    /* eslint-disable react-hooks/set-state-in-effect */
    setDetail(null);
    setPriceState({ kind: "loading" });
    setExplanation(null);
    setExplainState("idle");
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

  // Price-data labelling, fetched once the company id is known. The
  // raw close is never fetched into the UI or displayed; only as-of
  // date, provider, currency and staleness label the calculated
  // figures. No stored bar (null) shows the Not available price note,
  // a failure shows the distinct price-error note — fail closed,
  // never a guessed price, and a price failure never breaks the rest
  // of the report.
  const companyId = detail?.companyId;
  useEffect(() => {
    if (!companyId) return;
    let active = true;
    void (async () => {
      try {
        const info = await getLatestPriceInfo(companyId);
        if (active) setPriceState({ kind: "loaded", info });
      } catch {
        if (active) setPriceState({ kind: "error" });
      }
    })();
    return () => {
      active = false;
    };
  }, [companyId, reloadNonce]);

  // Plain-words explanation: explicit user action only, never on
  // mount (D79). The deterministic summary lines above stay as they
  // are; this adds the model-written (or fallback) explanation below.
  const handleExplain = () => {
    if (!detail?.companyId || explainState === "loading") return;
    setExplainState("loading");
    void (async () => {
      try {
        const loaded = await explainCompany(detail.companyId!);
        setExplanation(loaded);
        setExplainState("idle");
      } catch {
        setExplainState("error");
      }
    })();
  };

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
        // No saved-list endpoint exists yet (D67): name that inline
        // instead of a generic failure.
        if (err instanceof ApiError && err.code === "not_available") {
          setSaveError(t("notAvailable.saved"));
        } else if (err instanceof ApiError) {
          setSaveError(err.displayMessage(t, i18n.language));
        } else {
          setSaveError(t("notAvailable.saved"));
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
          retryFocusKey="company"
        />
      </div>
    );
  }

  // Plain display helpers: registered metrics take their i18n plain
  // name; values go through the shared formatting layer; periods are
  // human dates. Codes never render outside the evidence receipt.
  const plainMetricName = (metricId: string, fallback: string): string => {
    const slug = metricSlug(metricId);
    return slug ? t(`figures.metrics.${slug}.name`) : plainDisplayText(fallback);
  };
  const fmtMetric = (metricId: string, value: number, unit: string): string =>
    formatMetricValue(metricId, value, unit, {
      language: i18n.language,
      scoreLabel: (v, max) => t("figures.scoreOf", { value: v, max }),
    });
  const periodLabel = (periodEnd: string): string =>
    periodEnd ? t("figures.periodEnded", { date: formatIsoDate(periodEnd, i18n.language) }) : "";

  const keyFigures: {
    label: string;
    figure: Figure;
    format: (value: number) => string;
    display?: string;
    meaning: string;
    read: string;
  }[] = [
    {
      // No raw price is ever shown: the key figure carries the
      // price-data as-of labelling; calculated price figures (P/E and
      // friends) live in the computed-metrics list with evidence.
      label: t("company.priceLabel"),
      figure:
        priceState.kind === "loaded" && priceState.info !== null
          ? {
              value: null,
              source: priceState.info.provider || detail.price.source,
              filedDate: null,
            }
          : detail.price,
      format: (value) => formatFigure(value, "currency", { language: i18n.language }),
      meaning: t("figures.key.price.meaning"),
      read: t("figures.key.price.read"),
      display:
        priceState.kind === "loading"
          ? t("company.priceLoading")
          : priceState.kind === "error"
            ? t("company.priceError")
            : priceState.info !== null && priceState.info.asOfDate !== ""
              ? t("company.priceDataAsOf", {
                  date: formatIsoDate(priceState.info.asOfDate, i18n.language),
                })
              : priceState.info !== null
                ? t("company.priceDelayedNote")
                : undefined,
    },
    {
      label: t("company.marketCapLabel"),
      figure: detail.marketCap,
      // No currency rides on this figure, so none is assumed.
      format: (value) => formatFigure(value, "currency", { language: i18n.language }),
      meaning: t("figures.key.marketCap.meaning"),
      read: t("figures.key.marketCap.read"),
    },
    {
      label: t("figures.metrics.priceToEarnings.name"),
      figure: detail.pe,
      format: (value) => formatFigure(value, "multiple"),
      meaning: t("figures.metrics.priceToEarnings.meaning"),
      read: t("figures.metrics.priceToEarnings.read"),
    },
    {
      label: t("company.epsGrowthLabel"),
      figure: detail.epsGrowth1y,
      format: (value) => formatFigure(value, "signedPercent"),
      meaning: t("figures.key.epsGrowth.meaning"),
      read: t("figures.key.epsGrowth.read"),
    },
  ];

  const scoreAreas: { label: string; figure: Figure }[] = [
    { label: t("analysis.value"), figure: detail.scores.value },
    { label: t("company.qualityLabel"), figure: detail.scores.quality },
    { label: t("company.growthLabel"), figure: detail.scores.growth },
  ];

  const openFigureEvidence = (
    figureId: string,
    title: string,
    fallback: FigureEvidence,
    reference?: string,
  ) => {
    setEvidenceModal({
      title,
      loading: Boolean(detail?.companyId && detail?.reportId),
      evidence: fallback,
      reference,
    });
    if (detail?.companyId && detail?.reportId) {
      void (async () => {
        try {
          const fresh = await getFigureEvidence(detail.companyId!, detail.reportId!, figureId);
          setEvidenceModal((prev) =>
            prev && prev.title === title
              ? { title, loading: false, evidence: fresh, reference: prev.reference }
              : prev,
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
  const chartLabel = chartMetric
    ? plainMetricName(chartMetric.metric, chartMetric.label)
    : fallbackSeries
      ? plainMetricName(fallbackSeries.metricId, fallbackSeries.name)
      : "";
  const chartFormat = (value: number): string =>
    chartMetric
      ? fmtMetric(chartMetric.metric, value, chartMetric.unit ?? "")
      : fallbackSeries
        ? fmtMetric(fallbackSeries.metricId, value, fallbackSeries.unit)
        : formatNumber(value, 2);
  const chartData: { point: string | number; value: number | null }[] = chartMetric
    ? chartMetric.trail.map((value, index) => ({ point: index + 1, value }))
    : fallbackSeries
      ? fallbackSeries.values.map((value, index) => ({
          point: fallbackSeries.periods[index]
            ? formatIsoDate(fallbackSeries.periods[index], i18n.language)
            : String(index + 1),
          value,
        }))
      : [];
  // The text alternative names every point (M-P3-01): positions 1–5 for a
  // peer trail, the real backend periods for a fallback series.
  const chartText = chartMetric
    ? `${chartLabel} — ${t("numberLine.trail5y")}: ${chartMetric.trail
        .map(
          (value, index) =>
            `${index + 1}: ${value === null ? t("analysis.notAvailable") : chartFormat(value)}`,
        )
        .join(", ")}.`
    : fallbackSeries
      ? `${chartLabel}: ${fallbackSeries.values
          .map(
            (value, index) =>
              `${
                fallbackSeries.periods[index]
                  ? formatIsoDate(fallbackSeries.periods[index], i18n.language)
                  : String(index + 1)
              }: ${value === null ? t("analysis.notAvailable") : chartFormat(value)}`,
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

  const tabs: { id: CompanyTab; label: string }[] = [
    { id: "overview", label: t("company.tabOverview") },
    { id: "financials", label: t("company.tabFinancials") },
    { id: "peers", label: t("company.tabPeers") },
    { id: "valuation", label: t("company.tabValuation") },
    { id: "ownership", label: t("company.tabOwnership") },
    { id: "filings", label: t("company.tabFilings") },
    { id: "evidence", label: t("company.tabEvidence") },
  ];

  const allMetrics = [...(detail.computedMetrics ?? [])].sort((a, b) =>
    b.periodEnd.localeCompare(a.periodEnd),
  );
  const latestAllMetricsMap = new Map<string, ComputedMetric>();
  for (const metric of allMetrics) {
    const prev = latestAllMetricsMap.get(metric.metricId);
    if (!prev) {
      latestAllMetricsMap.set(metric.metricId, metric);
      continue;
    }
    const prevComputed = prev.status === "computed";
    const nextComputed = metric.status === "computed";
    if (
      (nextComputed && !prevComputed) ||
      (nextComputed === prevComputed && metric.periodEnd > prev.periodEnd)
    ) {
      latestAllMetricsMap.set(metric.metricId, metric);
    }
  }
  const latestAllMetrics = Array.from(latestAllMetricsMap.values());
  const tableMetrics = showAllPeriods ? allMetrics : latestAllMetrics;
  // Filings tab: the filing/field references the stored report's own
  // evidence records carry — no filings-list endpoint exists yet.
  const filingRefs = [
    ...new Map(
      [...allMetrics, ...riskFindings]
        .filter((item) => item.evidence.filingOrField !== "")
        .map((item) => [
          `${item.evidence.source}|${item.evidence.filingOrField}|${item.periodEnd}`,
          {
            source: item.evidence.source,
            filingOrField: item.evidence.filingOrField,
            periodEnd: item.periodEnd,
          },
        ]),
    ).values(),
  ];

  const renderFairValue = () => (
    <section className="panel" aria-label={t("company.fairValueHeading")}>
      <h2>{t("company.fairValueHeading")}</h2>
      <p className="muted">{t("company.fairValueNote")}</p>
      {detail.fairValue === null ? (
        <>
          <p role="status" className="muted">
            {t("notAvailable.fairValue")}
          </p>
        </>
      ) : (
        // Future UI pending D69: renders when the backend provides a
        // fair value. mapReportToDetail sets fairValue: null today.
        <>
          <div className="card-grid">
            <div className="field">
              <span>{t("company.fairValueCautious")}</span>
              <span className="number">
                {formatFigure(detail.fairValue.cautious, "currency", { language: i18n.language })}
              </span>
            </div>
            <div className="field">
              <span>{t("company.fairValueBase")}</span>
              <span className="number">
                {formatFigure(detail.fairValue.base, "currency", { language: i18n.language })}
              </span>
            </div>
            <div className="field">
              <span>{t("company.fairValueOptimistic")}</span>
              <span className="number">
                {formatFigure(detail.fairValue.optimistic, "currency", { language: i18n.language })}
              </span>
            </div>
          </div>
          <FigureGuide
            meaning={t("figures.key.fairValue.meaning")}
            read={t("figures.key.fairValue.read")}
          />
          <h3>{t("company.fairValueAssumptions")}</h3>
          <div className="stack">
            {detail.fairValue.assumptions.map((assumption) => (
              <p key={assumption}>{plainDisplayText(assumption)}</p>
            ))}
          </div>
        </>
      )}
    </section>
  );

  const renderScores = () => (
    <section className="panel" aria-label={t("company.scoresHeading")}>
      <h2>{t("company.scoresHeading")}</h2>
      <p className="muted">{t("company.scoresNote")}</p>
      <div className="stack">
        {scoreAreas.map((score) => (
          <ScoreFigure key={score.label} label={score.label} figure={score.figure} />
        ))}
      </div>
    </section>
  );

  const summarySection = (
    <section className="panel" aria-label={t("company.summaryHeading")}>
      <h2>{t("company.summaryHeading")}</h2>
      {detail.summary === "" ? (
        <ErrorState
          message={`${t("analysis.explanationHeading")}: ${t("analysis.notAvailable")}`}
          retryLabel={t("common.retry")}
          onRetry={handleRetry}
          retryFocusKey="company"
        />
      ) : (
        <>
          <p>{plainDisplayText(detail.summary)}</p>
          <p role="status">
            <span className="verifier-badge">
              <Icon name="check" size={14} />
              {detail.summaryVerifierPassed
                ? t("company.verifierPassed")
                : t("company.verifierFailed")}
            </span>
          </p>
          <p className="muted small">{t("company.summaryDeterministicNote")}</p>
          <div className="stack">
            <button
              type="button"
              className="pill"
              onClick={handleExplain}
              disabled={explainState === "loading" || !detail.companyId}
            >
              {explainState === "loading"
                ? t("company.explainLoading")
                : t("company.explainButton")}
            </button>
            <p className="muted small">{t("company.explainDisclosure")}</p>
            {explainState === "error" ? (
              <p role="alert" className="muted">
                {t("company.explainError")}
              </p>
            ) : null}
            {explanation !== null ? (
              <div className="stack">
                <h3>{t("company.explainHeading")}</h3>
                <p>{plainDisplayText(explanation.text)}</p>
                <p className="muted small">
                  {explanation.mode === "llm_verified"
                    ? t("company.explainModeLlm")
                    : t("company.explainModeFallback")}
                </p>
                <p role="status">
                  <span className="verifier-badge">
                    <Icon name="check" size={14} />
                    {explanation.verifierPassed
                      ? t("company.verifierPassed")
                      : t("company.verifierFailed")}
                  </span>
                </p>
              </div>
            ) : null}
          </div>
          {!detail.summaryVerifierPassed && verifiedFigures.length > 0 ? (
            <div className="stack">
              {verifiedFigures.map((metric) => (
                <div key={metric.metric} className="stack">
                  <p className="row">
                    <span>{plainMetricName(metric.metric, metric.label)}</span>
                    <span className="number">
                      {fmtMetric(metric.metric, metric.companyValue, metric.unit ?? "")}
                    </span>
                  </p>
                  {metric.periodEnd ? (
                    <p className="small muted">{periodLabel(metric.periodEnd)}</p>
                  ) : null}
                  <MetricGuide metricId={metric.metric} />
                </div>
              ))}
            </div>
          ) : null}
        </>
      )}
    </section>
  );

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
              <h1 className="screen-heading" tabIndex={-1} data-retry-focus="company">
                <span className="ticker number">{detail.ticker}</span>
              </h1>
              <p>{detail.name}</p>
              {priceState.kind === "loading" ? (
                <p role="status" className="muted">
                  {t("company.priceLoading")}
                </p>
              ) : priceState.kind === "error" ? (
                <p role="alert" className="muted">
                  {t("company.priceError")}{" "}
                  <EvidenceChip
                    source={detail.price.source}
                    filedDate={detail.price.filedDate}
                    figureName={t("company.priceLabel")}
                  />
                </p>
              ) : priceState.info === null ? (
                <p role="status" className="muted">
                  {t("company.priceNote")}{" "}
                  <EvidenceChip
                    source={detail.price.source}
                    filedDate={detail.price.filedDate}
                    figureName={t("company.priceLabel")}
                  />
                </p>
              ) : (
                <p role="status" className="muted">
                  {priceState.info.asOfDate !== "" && priceState.info.provider !== "" ? (
                    <bdi>
                      {t("company.priceAsOf", {
                        date: formatIsoDate(priceState.info.asOfDate, i18n.language),
                        provider: priceState.info.provider,
                        currency: priceState.info.currency,
                      })}
                    </bdi>
                  ) : (
                    t("company.priceDelayedNote")
                  )}{" "}
                  {priceState.info.stale ? <span>{t("company.priceStale")} </span> : null}
                  <EvidenceChip
                    source={
                      priceState.info.provider
                        ? `${priceState.info.provider} · ${formatIsoDate(priceState.info.asOfDate, i18n.language)}`
                        : detail.price.source
                    }
                    filedDate={null}
                    figureName={t("company.priceLabel")}
                  />
                </p>
              )}
              <p className="muted small">
                {t("company.rangeDay")}: {t("analysis.notAvailable")} · {t("company.range52Week")}:{" "}
                {t("analysis.notAvailable")} — {t("company.rangeNote")}
              </p>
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
          {saveError !== null ? (
            <p role="status" className="muted">
              {saveError}
            </p>
          ) : null}
        </div>

        <div className="tabs" role="tablist" aria-label={t("company.tabsLabel")}>
          {tabs.map((item) => (
            <button
              key={item.id}
              type="button"
              role="tab"
              id={`company-tab-${item.id}`}
              aria-selected={tab === item.id}
              aria-controls={`company-panel-${item.id}`}
              className="tab"
              onClick={() => setTab(item.id)}
            >
              {item.label}
            </button>
          ))}
        </div>

        <div className="company-layout">
          <div
            className="stack"
            role="tabpanel"
            id={`company-panel-${tab}`}
            aria-labelledby={`company-tab-${tab}`}
          >
            {tab === "overview" ? (
              <>
                <section className="panel">
                  <h2>{t("company.keyFiguresHeading")}</h2>
                  <div className="card-grid">
                    {keyFigures.map((figure) => (
                      <KeyFigure
                        key={figure.label}
                        label={figure.label}
                        figure={figure.figure}
                        format={figure.format}
                        display={figure.display}
                        meaning={figure.meaning}
                        read={figure.read}
                      />
                    ))}
                  </div>
                </section>

                <section className="panel">
                  <h2>
                    {chartLabel
                      ? `${chartLabel}: ${t("numberLine.trail5y")}`
                      : t("numberLine.trail5y")}
                  </h2>
                  {chartData.length === 0 ? (
                    <ErrorState
                      message={t("notAvailable.chart")}
                      retryLabel={t("common.retry")}
                      onRetry={handleRetry}
                      retryFocusKey="company"
                    />
                  ) : (
                    <>
                      <div
                        role="img"
                        aria-label={`${chartLabel}, ${t("numberLine.trail5y")}`}
                        aria-describedby="company-chart-text"
                      >
                        <Suspense fallback={<p role="status">{t("common.loading")}</p>}>
                          <CompanyTrailChart
                            data={chartData}
                            label={chartLabel}
                            formatValue={chartFormat}
                          />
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
                            <span className="small muted">{periodLabel(metric.periodEnd)}</span>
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
                          <h3>{plainMetricName(metric.metricId, metric.name)}</h3>
                          <p className="stat-card-value number">
                            <bdi>
                              {metric.value === null
                                ? t("analysis.notAvailable")
                                : fmtMetric(metric.metricId, metric.value, metric.unit)}
                            </bdi>
                          </p>
                          <MetricGuide metricId={metric.metricId} />
                          {metric.value === null && metric.reason ? (
                            <p className="small muted">{plainDisplayText(metric.reason)}</p>
                          ) : null}
                          <div className="row-between">
                            <span className="small muted">{t("figures.approxNote")}</span>
                            <button
                              type="button"
                              className="evidence-chip"
                              onClick={() =>
                                openFigureEvidence(
                                  `metric:${metric.metricId}:${metric.periodEnd}`,
                                  plainMetricName(metric.metricId, metric.name),
                                  metric.evidence,
                                  metric.metricId,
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
                            <span className="small muted">{periodLabel(finding.periodEnd)}</span>
                            <span
                              className={`badge ${finding.triggered ? "badge-coral" : "badge-mint"}`}
                            >
                              {finding.triggered
                                ? t("analysis.triggered")
                                : t("analysis.notTriggered")}
                            </span>
                          </div>
                          <h3>{plainDisplayText(finding.name)}</h3>
                          <p className="small muted">{plainDisplayText(finding.reason)}</p>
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
                                  plainDisplayText(finding.name),
                                  finding.evidence,
                                  finding.ruleId,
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
                      <p className="muted">{plainDisplayText(detail.dataQuality.reason)}</p>
                    ) : null}
                  </section>
                ) : null}
              </>
            ) : null}

            {tab === "financials" ? (
              <section className="panel stack">
                <div className="row-between">
                  <h2>{t("company.financialsHeading")}</h2>
                  {allMetrics.length > latestAllMetrics.length ? (
                    <button
                      type="button"
                      className="pill"
                      onClick={() => setShowAllPeriods((prev) => !prev)}
                    >
                      {showAllPeriods
                        ? t("company.showLatestPeriods", { count: latestAllMetrics.length })
                        : t("company.showAllPeriods", { count: allMetrics.length })}
                    </button>
                  ) : null}
                </div>
                <p className="muted">{t("company.financialsNote")}</p>
                {tableMetrics.length === 0 ? (
                  <p role="status" className="muted">
                    {t("analysis.noMetrics")}
                  </p>
                ) : (
                  <div
                    className="table-scroll"
                    tabIndex={0}
                    role="region"
                    aria-label={t("company.financialsHeading")}
                  >
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th scope="col">{t("company.metricColumn")}</th>
                          <th scope="col">{t("analysis.period")}</th>
                          <th scope="col">{t("analysis.value")}</th>
                          <th scope="col">{t("company.statusColumn")}</th>
                          <th scope="col">{t("evidence.heading")}</th>
                        </tr>
                      </thead>
                      <tbody>
                        {tableMetrics.map((metric) => (
                          <tr key={`${metric.metricId}-${metric.periodEnd}`}>
                            <th scope="row">
                              {plainMetricName(metric.metricId, metric.name)}
                              <MetricGuide metricId={metric.metricId} />
                            </th>
                            <td>{periodLabel(metric.periodEnd)}</td>
                            <td className="number">
                              <bdi>
                                {metric.value === null
                                  ? t("analysis.notAvailable")
                                  : fmtMetric(metric.metricId, metric.value, metric.unit)}
                              </bdi>
                            </td>
                            <td>
                              {metric.status === "computed"
                                ? t("analysis.statusComputed")
                                : metric.status === "insufficient_data"
                                  ? t("analysis.statusInsufficientData")
                                  : t("analysis.statusNotApplicable")}
                            </td>
                            <td>
                              <button
                                type="button"
                                className="evidence-chip"
                                aria-label={`${t("analysis.viewEvidence")}: ${plainMetricName(metric.metricId, metric.name)} ${periodLabel(metric.periodEnd)}`}
                                onClick={() =>
                                  openFigureEvidence(
                                    `metric:${metric.metricId}:${metric.periodEnd}`,
                                    plainMetricName(metric.metricId, metric.name),
                                    metric.evidence,
                                    metric.metricId,
                                  )
                                }
                              >
                                {plainDisplayText(metric.evidence.source)}
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>
            ) : null}

            {tab === "peers" ? (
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
                        label={plainMetricName(metric.metric, metric.label)}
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
                        formatValue={(value) => fmtMetric(metric.metric, value, metric.unit ?? "")}
                        meaning={
                          metricSlug(metric.metric)
                            ? t(`figures.metrics.${metricSlug(metric.metric)}.meaning`)
                            : null
                        }
                        read={
                          metricSlug(metric.metric)
                            ? t(`figures.metrics.${metricSlug(metric.metric)}.read`)
                            : null
                        }
                        periodLabel={metric.periodEnd ? periodLabel(metric.periodEnd) : undefined}
                      />
                    ))}
                  </div>
                )}
              </section>
            ) : null}

            {tab === "valuation" ? (
              <>
                {renderFairValue()}
                {renderScores()}
                <NotAvailableCard
                  heading={t("company.analystHeading")}
                  note={t("notAvailable.analysts")}
                />
              </>
            ) : null}

            {tab === "ownership" ? (
              <>
                <NotAvailableCard
                  heading={t("company.ownershipHeading")}
                  note={t("notAvailable.ownership")}
                />
                <NotAvailableCard
                  heading={t("company.insidersHeading")}
                  note={t("notAvailable.insiders")}
                />
              </>
            ) : null}

            {tab === "filings" ? (
              <section className="panel stack">
                <h2>{t("company.filingsHeading")}</h2>
                <p className="muted">{t("company.filingsNote")}</p>
                {filingRefs.length === 0 ? (
                  <>
                    <p role="status" className="muted">
                      {t("company.filingsEmpty")}
                    </p>
                    <div>
                      <button
                        type="button"
                        className="pill"
                        aria-label={`${t("common.retry")}: ${t("company.filingsHeading")}`}
                        onClick={handleRetry}
                      >
                        {t("common.retry")}
                      </button>
                    </div>
                  </>
                ) : (
                  <ul className="stack">
                    {filingRefs.map((ref) => (
                      <li
                        key={`${ref.source}-${ref.filingOrField}-${ref.periodEnd}`}
                        className="row"
                      >
                        <EvidenceChip source={ref.source} filedDate={null} />
                        <span>{plainDisplayText(ref.filingOrField)}</span>
                        <span className="muted small">{periodLabel(ref.periodEnd)}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            ) : null}

            {tab === "evidence" ? (
              <section className="panel stack">
                <div className="row-between">
                  <h2>{t("company.evidenceTabHeading")}</h2>
                  {allMetrics.length > latestAllMetrics.length ? (
                    <button
                      type="button"
                      className="pill"
                      onClick={() => setShowAllPeriods((prev) => !prev)}
                    >
                      {showAllPeriods
                        ? t("company.showLatestPeriods", { count: latestAllMetrics.length })
                        : t("company.showAllPeriods", { count: allMetrics.length })}
                    </button>
                  ) : null}
                </div>
                {tableMetrics.length === 0 && riskFindings.length === 0 ? (
                  <p role="status" className="muted">
                    {t("company.evidenceEmpty")}
                  </p>
                ) : (
                  <ul className="stack">
                    {tableMetrics.map((metric) => (
                      <li key={`${metric.metricId}-${metric.periodEnd}`} className="row-between">
                        <span>
                          {plainMetricName(metric.metricId, metric.name)}{" "}
                          <span className="muted small">{periodLabel(metric.periodEnd)}</span>
                        </span>
                        <span className="number">
                          <bdi>
                            {metric.value === null
                              ? t("analysis.notAvailable")
                              : fmtMetric(metric.metricId, metric.value, metric.unit)}
                          </bdi>
                        </span>
                        <button
                          type="button"
                          className="evidence-chip"
                          aria-label={`${t("analysis.viewEvidence")}: ${plainMetricName(metric.metricId, metric.name)} ${periodLabel(metric.periodEnd)}`}
                          onClick={() =>
                            openFigureEvidence(
                              `metric:${metric.metricId}:${metric.periodEnd}`,
                              plainMetricName(metric.metricId, metric.name),
                              metric.evidence,
                              metric.metricId,
                            )
                          }
                        >
                          {plainDisplayText(metric.evidence.source)} ·{" "}
                          {plainDisplayText(metric.evidence.filingOrField)}
                        </button>
                      </li>
                    ))}
                    {riskFindings.map((finding) => (
                      <li key={finding.findingId} className="row-between">
                        <span>
                          {plainDisplayText(finding.name)}{" "}
                          <span className="muted small">{periodLabel(finding.periodEnd)}</span>
                        </span>
                        <button
                          type="button"
                          className="evidence-chip"
                          aria-label={`${t("analysis.viewEvidence")}: ${plainDisplayText(finding.name)}`}
                          onClick={() =>
                            openFigureEvidence(
                              `finding:${finding.ruleId}`,
                              plainDisplayText(finding.name),
                              finding.evidence,
                              finding.ruleId,
                            )
                          }
                        >
                          {plainDisplayText(finding.evidence.source)} ·{" "}
                          {plainDisplayText(finding.evidence.filingOrField)}
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            ) : null}
          </div>

          <aside className="right-rail">
            {renderScores()}
            {renderFairValue()}
            {summarySection}
            <section className="panel stack" aria-label={t("company.askDesk")}>
              <h2>{t("company.askDesk")}</h2>
              <p className="muted">{t("assistant.guardrails")}</p>
              <div>
                <button
                  type="button"
                  className="btn-accent"
                  onClick={() => onOpenAssistant(detail.ticker)}
                >
                  <Icon name="message" /> {t("company.askDesk")}
                </button>
              </div>
            </section>
            <section className="panel stack" aria-label={t("company.evidenceTraceHeading")}>
              <h2>{t("company.evidenceTraceHeading")}</h2>
              <p className="muted">{t("company.evidenceTraceBody")}</p>
              <div>
                <button type="button" className="pill" onClick={() => setTab("evidence")}>
                  {t("company.openEvidence")}
                </button>
              </div>
            </section>
          </aside>
        </div>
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
            {evidenceModal.reference ? (
              <p className="small muted">
                {t("figures.reference")}: <bdi>{evidenceModal.reference}</bdi>
              </p>
            ) : null}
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
                      {/* D99 defence in depth: the raw close is never
                          displayed, even if an older payload carries a
                          share_price evidence input. Provenance keys
                          (share_price_provider, trade date, ...) stay. */}
                      {Object.entries(evidenceModal.evidence.inputs)
                        .filter(([key]) => key !== "share_price" && !key.endsWith(".share_price"))
                        .map(([key, val]) => (
                          <tr key={key}>
                            <th>{key.replaceAll("_", " ")}</th>
                            <td className="number">
                              {/^\d{4}-\d{2}-\d{2}/.test(val)
                                ? formatIsoDate(val, i18n.language)
                                : val}
                            </td>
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
