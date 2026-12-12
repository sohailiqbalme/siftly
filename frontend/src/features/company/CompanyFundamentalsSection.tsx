import { useTranslation } from "react-i18next";
import type { ComputedMetric } from "../../api/types";
import { MetricGuide } from "../../components/FigureGuide";
import { plainDisplayText } from "../../components/plainText";
import type { OpenFigureEvidence } from "./useCompanyReport";
import { useMetricDisplay } from "./useMetricDisplay";

/** Fundamentals tiles: one latest row per computed metric that is
 * not already compared against peers, with evidence receipts. */
export function CompanyFundamentalsSection({
  computedMetrics,
  openFigureEvidence,
}: {
  computedMetrics: ComputedMetric[];
  openFigureEvidence: OpenFigureEvidence;
}) {
  const { t } = useTranslation();
  const { plainMetricName, fmtMetric, periodLabel } = useMetricDisplay();
  if (computedMetrics.length === 0) return null;
  return (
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
                className={`badge ${metric.status === "computed" ? "badge-mint" : "badge-amber"}`}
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
  );
}
