import { lazy, Suspense } from "react";
import { useTranslation } from "react-i18next";
import { formatIsoDate } from "@siftly/shared";
import type { CompanyDetail, PeerMetric } from "../../api/types";
import { ErrorState } from "../../components/ScreenStates";
import { formatNumber } from "../../components/formatNumber";
import { useMetricDisplay } from "./useMetricDisplay";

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

/**
 * Five-year trail chart for the first metric with a real value, with
 * a text alternative naming every point. No sector or index line is
 * invented; without a real series the section says so.
 */
export function CompanyChartSection({
  detail,
  peers,
  handleRetry,
}: {
  detail: CompanyDetail;
  peers: PeerMetric[];
  handleRetry: () => void;
}) {
  const { t, i18n } = useTranslation();
  const { plainMetricName, fmtMetric } = useMetricDisplay();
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

  return (
    <section className="panel">
      <h2>{chartLabel ? `${chartLabel}: ${t("numberLine.trail5y")}` : t("numberLine.trail5y")}</h2>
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
              <CompanyTrailChart data={chartData} label={chartLabel} formatValue={chartFormat} />
            </Suspense>
          </div>
          <p id="company-chart-text" className="small muted">
            {chartText}
          </p>
          <div
            className="table-scroll"
            role="region"
            aria-label={t("evidence.chartDataTable")}
            tabIndex={0}
          >
            <table className="data-table">
              <caption>{`${chartLabel} — ${t("evidence.chartDataTable")}`}</caption>
              <thead>
                <tr>
                  <th scope="col">{t("evidence.chartPoint")}</th>
                  <th scope="col">{t("evidence.chartValue")}</th>
                </tr>
              </thead>
              <tbody>
                {chartData.map((point) => (
                  <tr key={String(point.point)}>
                    <th scope="row">{point.point}</th>
                    <td className="number" data-numeric="">
                      <bdi>
                        {point.value === null
                          ? t("analysis.notAvailable")
                          : chartFormat(point.value)}
                      </bdi>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}
