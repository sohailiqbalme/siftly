import { useTranslation } from "react-i18next";
import type { ThresholdDistanceItem } from "../../api/types";
import { formatMetricValue, metricSlug } from "../../components/metricGuide";
import { formatMultiple, formatNumber } from "../../components/formatNumber";

/**
 * "What would have to change?" lines for one risk finding (T10A):
 * the deterministic distance of each figure to the limit set for its
 * check. Where no limit is set yet the line says so plainly — no
 * distance is invented. Arithmetic only, never advice.
 */
export function CompanyThresholdDistance({ distances }: { distances: ThresholdDistanceItem[] }) {
  const { t, i18n } = useTranslation();

  const metricName = (distance: ThresholdDistanceItem): string => {
    const slug = distance.metricId ? metricSlug(distance.metricId) : null;
    if (!slug) return t("company.thresholdDistance.thisFigure");
    const name = t(`figures.metrics.${slug}.name`);
    return name.startsWith("figures.metrics.") ? t("company.thresholdDistance.thisFigure") : name;
  };

  const formatValue = (distance: ThresholdDistanceItem, value: number): string => {
    if (distance.valueKind === "periods") return formatNumber(value, 0);
    if (!distance.metricId) return formatNumber(value, 2);
    return formatMetricValue(distance.metricId, value, "", { language: i18n.language });
  };

  const formatDifference = (distance: ThresholdDistanceItem): string => {
    const difference = distance.difference ?? 0;
    if (distance.valueKind === "percent") {
      return t("company.thresholdDistance.percentagePoints", {
        value: formatNumber(difference * 100, 1),
      });
    }
    if (distance.valueKind === "periods") return formatNumber(difference, 0);
    return formatMultiple(difference);
  };

  const line = (distance: ThresholdDistanceItem): string => {
    const metric = metricName(distance);
    switch (distance.status) {
      case "limit_not_set":
        return t("company.thresholdDistance.limitNotSet", { metric });
      case "figure_not_available":
        return t("company.thresholdDistance.figureNotAvailable", { metric });
      case "not_enough_periods":
        return t("company.thresholdDistance.notEnoughPeriods", { metric });
      case "no_limit_for_this_check":
        return t("company.thresholdDistance.noLimit");
      case "distance_available": {
        const values = {
          metric,
          value: formatValue(distance, distance.value ?? 0),
          limit: formatValue(distance, distance.threshold ?? 0),
          difference: formatDifference(distance),
        };
        if (distance.limitKind === "periods_in_a_row") {
          if (distance.direction === "at_limit") {
            return t("company.thresholdDistance.periodsAt", values);
          }
          return t(
            distance.direction === "above_limit"
              ? "company.thresholdDistance.periodsAbove"
              : "company.thresholdDistance.periodsBelow",
            values,
          );
        }
        if (distance.direction === "at_limit") {
          return t("company.thresholdDistance.atLimit", values);
        }
        const key =
          distance.limitKind === "maximum"
            ? distance.direction === "above_limit"
              ? "company.thresholdDistance.maximumAbove"
              : "company.thresholdDistance.maximumBelow"
            : distance.direction === "above_limit"
              ? "company.thresholdDistance.minimumAbove"
              : "company.thresholdDistance.minimumBelow";
        const main = t(key, values);
        return distance.percentOfLimit === null
          ? main
          : `${main} ${t("company.thresholdDistance.percentOfLimit", {
              percent: `${formatNumber(distance.percentOfLimit, 1)}%`,
            })}`;
      }
    }
  };

  return (
    <div className="stack">
      <p className="small">
        <strong>{t("company.thresholdDistance.heading")}</strong>
      </p>
      {distances.length === 0 ? (
        <p className="small muted">{t("company.thresholdDistance.notAvailable")}</p>
      ) : (
        distances.map((distance, index) => (
          <p key={`${distance.thresholdKey}-${index}`} className="small muted">
            {line(distance)}
          </p>
        ))
      )}
      <p className="small muted">{t("company.thresholdDistance.note")}</p>
    </div>
  );
}
