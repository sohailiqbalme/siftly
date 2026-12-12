import { useTranslation } from "react-i18next";
import type { ComputedMetric } from "../../api/types";
import { MetricGuide } from "../../components/FigureGuide";
import { plainDisplayText } from "../../components/plainText";
import type { OpenFigureEvidence } from "./useCompanyReport";
import { useMetricDisplay } from "./useMetricDisplay";

/** Financials tab: every computed metric in a table, latest period
 * per metric by default, all periods on request. */
export function CompanyFinancialsTab({
  allMetrics,
  latestAllMetrics,
  tableMetrics,
  showAllPeriods,
  onTogglePeriods,
  openFigureEvidence,
}: {
  allMetrics: ComputedMetric[];
  latestAllMetrics: ComputedMetric[];
  tableMetrics: ComputedMetric[];
  showAllPeriods: boolean;
  onTogglePeriods: () => void;
  openFigureEvidence: OpenFigureEvidence;
}) {
  const { t } = useTranslation();
  const { plainMetricName, fmtMetric, periodLabel } = useMetricDisplay();
  return (
    <section className="panel stack">
      <div className="row-between">
        <h2>{t("company.financialsHeading")}</h2>
        {allMetrics.length > latestAllMetrics.length ? (
          <button type="button" className="pill" onClick={() => onTogglePeriods()}>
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
  );
}
