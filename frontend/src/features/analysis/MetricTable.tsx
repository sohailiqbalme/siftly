import { useTranslation } from "react-i18next";
import type { Company, MetricResult } from "../../api/apiClient";

const DIRECTION_KEYS: Record<string, string> = {
  up: "analysis.directionUp",
  down: "analysis.directionDown",
  flat: "analysis.directionFlat",
};

export function metricFigureId(metric: MetricResult): string {
  return `metric:${metric.metric_id}:${metric.period_end}`;
}

/** Metrics table shared by the analysis dashboard and the report view. */
export function MetricTable({
  metrics,
  reportId,
  company,
  onOpenEvidence,
}: {
  metrics: MetricResult[];
  reportId: string | null;
  company: Company;
  onOpenEvidence: (company: Company, reportId: string, figureId: string) => void;
}) {
  const { t } = useTranslation();
  return (
    <table>
      <thead>
        <tr>
          <th>{t("analysis.metricsHeading")}</th>
          <th>{t("analysis.value")}</th>
          <th>{t("analysis.period")}</th>
          <th>{t("analysis.direction")}</th>
          <th>{t("analysis.evidenceHeading")}</th>
        </tr>
      </thead>
      <tbody>
        {metrics.map((metric) => (
          <tr key={`${metric.metric_id}-${metric.period_end}`}>
            <td>{metric.name}</td>
            <td>
              {metric.status === "computed" ? (
                (metric.value ?? t("analysis.notAvailable"))
              ) : (
                <>
                  {t(
                    metric.status === "not_applicable"
                      ? "analysis.statusNotApplicable"
                      : "analysis.statusInsufficientData",
                  )}
                  {metric.reason ? ` — ${metric.reason}` : ""}
                </>
              )}
            </td>
            <td>{metric.period_end}</td>
            <td>{metric.direction ? t(DIRECTION_KEYS[metric.direction] ?? "") : "—"}</td>
            <td>
              <small>
                {metric.evidence.source} — {metric.evidence.formula}
              </small>{" "}
              {reportId ? (
                <button
                  type="button"
                  onClick={() => onOpenEvidence(company, reportId, metricFigureId(metric))}
                >
                  {t("analysis.viewEvidence")}
                </button>
              ) : null}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
