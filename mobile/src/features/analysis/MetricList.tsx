import { Pressable, StyleSheet, Text, View } from "react-native";
import { useTranslation } from "react-i18next";
import type { Company, MetricResult } from "../../api/apiClient";

const DIRECTION_KEYS: Record<string, string> = {
  up: "analysis.directionUp",
  down: "analysis.directionDown",
  flat: "analysis.directionFlat",
};

const styles = StyleSheet.create({
  button: {
    backgroundColor: "#dbeafe",
    borderColor: "#005fcc",
    borderRadius: 8,
    borderWidth: 1,
    marginTop: 8,
    minHeight: 44,
    paddingHorizontal: 16,
    paddingVertical: 12,
  },
  buttonText: { fontSize: 16, fontWeight: "600" },
  row: { marginTop: 8 },
  small: { color: "#444444", fontSize: 14 },
});

export function metricFigureId(metric: MetricResult): string {
  return `metric:${metric.metric_id}:${metric.period_end}`;
}

/** Metrics list shared by the analysis dashboard and the report view. */
export function MetricList({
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
    <View>
      {metrics.map((metric) => (
        <View key={`${metric.metric_id}-${metric.period_end}`} style={styles.row}>
          <Text>
            {metric.name} —{" "}
            {metric.status === "computed"
              ? (metric.value ?? t("analysis.notAvailable"))
              : `${t(
                  metric.status === "not_applicable"
                    ? "analysis.statusNotApplicable"
                    : "analysis.statusInsufficientData",
                )}${metric.reason ? ` — ${metric.reason}` : ""}`}
          </Text>
          <Text style={styles.small}>
            {metric.period_end}
            {metric.direction ? ` — ${t(DIRECTION_KEYS[metric.direction] ?? "")}` : ""}
          </Text>
          <Text style={styles.small}>
            {metric.evidence.source} — {metric.evidence.formula}
          </Text>
          {reportId ? (
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={`${t("analysis.viewEvidence")} ${metricFigureId(metric)}`}
              onPress={() => onOpenEvidence(company, reportId, metricFigureId(metric))}
              style={styles.button}
            >
              <Text style={styles.buttonText}>{t("analysis.viewEvidence")}</Text>
            </Pressable>
          ) : null}
        </View>
      ))}
    </View>
  );
}
