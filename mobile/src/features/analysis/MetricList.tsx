import { Pressable, StyleSheet, View } from "react-native";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";
import type { ThemeFonts } from "../../theme/ThemeContext";
import type { ThemePalette } from "../../theme/tokens";
import { useTranslation } from "react-i18next";
import type { Company, MetricResult } from "../../api/apiClient";
import { FigureMeaning, usePlainMetricName } from "../../components/FigureMeaning";
import { pressedStyle } from "../../components/pressedStyle";
import { formatIsoDate } from "@siftly/shared";
import {
  formatMetricValue,
  plainBackendText,
  plainTextLabels,
} from "../../components/formatFigure";

const DIRECTION_KEYS: Record<string, string> = {
  up: "analysis.directionUp",
  down: "analysis.directionDown",
  flat: "analysis.directionFlat",
};

function makeStyles(palette: ThemePalette, fonts: ThemeFonts) {
  return StyleSheet.create({
    button: {
      backgroundColor: palette.softFill,
      borderColor: palette.olive,
      borderRadius: 12,
      borderWidth: 1,
      marginTop: 8,
      minHeight: 44,
      paddingHorizontal: 16,
      paddingVertical: 12,
    },
    buttonText: { fontSize: 16, fontWeight: "600" },
    row: { marginTop: 8 },
    small: { color: palette.textMuted, fontFamily: fonts.mono, fontSize: 13 },
  });
}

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
  const { palette, fonts } = useTheme();
  const styles = makeStyles(palette, fonts);
  const { t, i18n } = useTranslation();
  const plainName = usePlainMetricName();
  return (
    <View>
      <Text style={styles.small}>{t("figures.approxNote")}</Text>
      {metrics.map((metric) => (
        <View key={`${metric.metric_id}-${metric.period_end}`} style={styles.row}>
          <Text>
            {plainName(metric.metric_id, metric.name)} —{" "}
            {metric.status === "computed"
              ? (formatMetricValue({
                  metricId: metric.metric_id,
                  value: metric.value,
                  unit: metric.unit,
                  language: i18n.language,
                  scoreOf: (value, max) => t("figures.scoreOf", { value, max }),
                  scaleWord: (scale) => t(`figures.currencyScale.${scale}`),
                }) ?? t("analysis.notAvailable"))
              : `${t(
                  metric.status === "not_applicable"
                    ? "analysis.statusNotApplicable"
                    : "analysis.statusInsufficientData",
                )}${metric.reason ? ` — ${plainBackendText(metric.reason, plainTextLabels(t))}` : ""}`}
          </Text>
          <FigureMeaning metricId={metric.metric_id} />
          <Text style={styles.small}>
            {t("figures.periodEnded", { date: formatIsoDate(metric.period_end, i18n.language) })}
            {metric.direction && DIRECTION_KEYS[metric.direction]
              ? ` — ${t(DIRECTION_KEYS[metric.direction] as string)}`
              : ""}
          </Text>
          <Text style={styles.small}>
            {metric.evidence.source} —{" "}
            {plainBackendText(metric.evidence.formula, plainTextLabels(t))}
          </Text>
          {reportId ? (
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={`${t("analysis.viewEvidence")} ${plainName(metric.metric_id, metric.name)}`}
              onPress={() => onOpenEvidence(company, reportId, metricFigureId(metric))}
              style={({ pressed }: { pressed: boolean }) => [styles.button, pressedStyle(pressed)]}
            >
              <Text style={styles.buttonText}>{t("analysis.viewEvidence")}</Text>
            </Pressable>
          ) : null}
        </View>
      ))}
    </View>
  );
}
