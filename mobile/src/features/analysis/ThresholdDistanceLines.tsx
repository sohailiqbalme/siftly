import { View } from "react-native";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTranslation } from "react-i18next";
import type { ThresholdDistance } from "../../api/apiClient";
import { formatMetricValue, metricGuideKey } from "../../components/formatFigure";

/**
 * "What would have to change?" lines for one risk finding (T10A):
 * the deterministic distance of each figure to the limit set for its
 * check. Where no limit is set yet the line says so plainly — no
 * distance is invented. Arithmetic only, never advice.
 */
export function ThresholdDistanceLines({
  distances,
}: {
  distances: ThresholdDistance[] | undefined;
}) {
  const { t, i18n } = useTranslation();

  const metricName = (distance: ThresholdDistance): string => {
    const guideKey = metricGuideKey(distance.metric_id);
    if (!guideKey) return t("company.thresholdDistance.thisFigure");
    const name = t(`figures.metrics.${guideKey}.name`);
    return name.startsWith("figures.metrics.") ? t("company.thresholdDistance.thisFigure") : name;
  };

  const formatValue = (distance: ThresholdDistance, value: string | null | undefined): string => {
    if (value === null || value === undefined) return "";
    if (distance.value_kind === "periods" || !distance.metric_id) {
      const parsed = Number(value);
      return Number.isFinite(parsed) ? String(Math.round(parsed)) : "";
    }
    return (
      formatMetricValue({
        metricId: distance.metric_id,
        value,
        unit: "",
        language: i18n.language,
      }) ?? ""
    );
  };

  const formatDifference = (distance: ThresholdDistance): string => {
    const parsed = Number(distance.difference);
    if (!Number.isFinite(parsed)) return "";
    if (distance.value_kind === "percent") {
      return t("company.thresholdDistance.percentagePoints", {
        value: (parsed * 100).toFixed(1),
      });
    }
    if (distance.value_kind === "periods") return String(Math.round(parsed));
    return `${parsed.toFixed(2)}×`;
  };

  const line = (distance: ThresholdDistance): string => {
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
        // Fail closed like the web validator: a distance line needs a
        // real value, limit and difference. Missing pieces show the
        // not-available line — never a defaulted 0 or blank figure.
        const complete = [distance.value, distance.threshold, distance.difference].every(
          (piece) => piece !== null && piece !== undefined && Number.isFinite(Number(piece)),
        );
        if (!complete) {
          return t("company.thresholdDistance.figureNotAvailable", { metric });
        }
        const values = {
          metric,
          value: formatValue(distance, distance.value),
          limit: formatValue(distance, distance.threshold),
          difference: formatDifference(distance),
        };
        if (distance.limit_kind === "periods_in_a_row") {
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
          distance.limit_kind === "maximum"
            ? distance.direction === "above_limit"
              ? "company.thresholdDistance.maximumAbove"
              : "company.thresholdDistance.maximumBelow"
            : distance.direction === "above_limit"
              ? "company.thresholdDistance.minimumAbove"
              : "company.thresholdDistance.minimumBelow";
        const main = t(key, values);
        const percent = Number(distance.percent_of_limit);
        return distance.percent_of_limit === null ||
          distance.percent_of_limit === undefined ||
          !Number.isFinite(percent)
          ? main
          : `${main} ${t("company.thresholdDistance.percentOfLimit", {
              percent: `${percent.toFixed(1)}%`,
            })}`;
      }
    }
  };

  return (
    <View>
      <Text>{t("company.thresholdDistance.heading")}</Text>
      {!distances || distances.length === 0 ? (
        <Text>{t("company.thresholdDistance.notAvailable")}</Text>
      ) : (
        distances.map((distance, index) => (
          <Text key={`${distance.threshold_key}-${index}`}>{line(distance)}</Text>
        ))
      )}
      <Text>{t("company.thresholdDistance.note")}</Text>
    </View>
  );
}
