import { useTranslation } from "react-i18next";
import { formatIsoDate } from "@siftly/shared";
import { formatMetricValue, metricSlug } from "../../components/metricGuide";
import { plainDisplayText } from "../../components/plainText";

/**
 * Plain display helpers for company figures: registered metrics take
 * their i18n plain name; values go through the shared formatting
 * layer; periods are human dates. Codes never render outside the
 * evidence receipt.
 */
export function useMetricDisplay() {
  const { t, i18n } = useTranslation();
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
  return { plainMetricName, fmtMetric, periodLabel };
}
