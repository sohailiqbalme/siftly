import { useTranslation } from "react-i18next";
import type { ComputedMetric, RiskFindingItem } from "../../api/types";
import { plainDisplayText } from "../../components/plainText";
import type { OpenFigureEvidence } from "./useCompanyReport";
import { useMetricDisplay } from "./useMetricDisplay";

/** Evidence tab: every metric and risk finding with a button into
 * its evidence receipt. */
export function CompanyEvidenceTab({
  allMetrics,
  latestAllMetrics,
  tableMetrics,
  riskFindings,
  showAllPeriods,
  onTogglePeriods,
  openFigureEvidence,
}: {
  allMetrics: ComputedMetric[];
  latestAllMetrics: ComputedMetric[];
  tableMetrics: ComputedMetric[];
  riskFindings: RiskFindingItem[];
  showAllPeriods: boolean;
  onTogglePeriods: () => void;
  openFigureEvidence: OpenFigureEvidence;
}) {
  const { t } = useTranslation();
  const { plainMetricName, fmtMetric, periodLabel } = useMetricDisplay();
  return (
    <section className="panel stack">
      <div className="row-between">
        <h2>{t("company.evidenceTabHeading")}</h2>
        {allMetrics.length > latestAllMetrics.length ? (
          <button type="button" className="pill" onClick={() => onTogglePeriods()}>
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
  );
}
