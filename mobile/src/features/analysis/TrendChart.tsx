import { ScrollView, StyleSheet, View } from "react-native";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";
import type { ThemeFonts } from "../../theme/ThemeContext";
import type { ThemePalette } from "../../theme/tokens";
import { useTranslation } from "react-i18next";
import type { ChartSeries } from "../../api/apiClient";
import {
  formatMetricValue,
  plainBackendText,
  plainTextLabels,
} from "../../components/formatFigure";

// Plain-view trend chart from M6's chart_series (FR-10). No charting library
// (ADR-0012 OPEN). One bar per period; a period with a null value is an empty
// gap slot — never an invented bar. Labels read in the same plain
// format as the metric list (percent, ×, compact money); parsing the
// stored decimal is only for bar heights.
const MAX_BAR_HEIGHT = 120;
const MIN_BAR_HEIGHT = 8;

function makeStyles(palette: ThemePalette, fonts: ThemeFonts) {
  return StyleSheet.create({
    bar: { backgroundColor: palette.olive, width: 28 },
    barsRow: { alignItems: "flex-end", flexDirection: "row", gap: 8 },
    column: { alignItems: "center", minWidth: 56, paddingHorizontal: 2 },
    container: { marginTop: 8 },
    gap: { height: MAX_BAR_HEIGHT, width: 28 },
    periodLabel: { color: palette.textMuted, fontFamily: fonts.mono, fontSize: 13, marginTop: 4 },
    valueLabel: { fontFamily: fonts.mono, fontSize: 13, marginBottom: 4 },
  });
}

function numericValue(raw: string | null | undefined): number | null {
  if (raw === null || raw === undefined) {
    return null;
  }
  const parsed = Number(raw);
  return Number.isFinite(parsed) ? parsed : null;
}

export function TrendChart({ series }: { series: ChartSeries }) {
  const { palette, fonts } = useTheme();
  const styles = makeStyles(palette, fonts);
  const { t, i18n } = useTranslation();
  const periods = series.periods ?? [];
  const values = series.values ?? [];
  const points = periods.map((period, index) => ({
    period,
    label: formatMetricValue({
      metricId: series.metric_id,
      value: values[index],
      unit: series.unit,
      language: i18n.language,
      scaleWord: (scale) => t(`figures.currencyScale.${scale}`),
    }),
    value: numericValue(values[index]),
  }));
  const numeric = points.filter((p) => p.value !== null).map((p) => p.value as number);

  if (points.length === 0 || numeric.length === 0) {
    return <Text>{t("analysis.notAvailable")}</Text>;
  }

  const min = Math.min(...numeric);
  const max = Math.max(...numeric);
  const span = max - min;
  const heightFor = (value: number) =>
    span === 0 ? 60 : MIN_BAR_HEIGHT + ((value - min) / span) * (MAX_BAR_HEIGHT - MIN_BAR_HEIGHT);

  return (
    <View
      accessibilityLabel={plainBackendText(series.name, plainTextLabels(t))}
      style={styles.container}
    >
      <ScrollView horizontal>
        <View style={styles.barsRow}>
          {points.map((point) => (
            <View key={point.period} style={styles.column}>
              {point.value === null ? (
                <View accessible={false} style={styles.gap} />
              ) : (
                <>
                  <Text style={styles.valueLabel}>{point.label}</Text>
                  <View
                    accessibilityLabel={`${point.period}: ${point.label ?? ""}`}
                    style={[styles.bar, { height: heightFor(point.value) }]}
                  />
                </>
              )}
              <Text style={styles.periodLabel}>{point.period}</Text>
            </View>
          ))}
        </View>
      </ScrollView>
      <Text accessibilityRole="header" style={styles.valueLabel}>
        {t("evidence.chartDataTable")}
      </Text>
      {points.map((point) => (
        <Text
          key={`row-${point.period}`}
          accessibilityLabel={`${t("evidence.chartPoint")} ${point.period}: ${
            point.value === null ? t("analysis.notAvailable") : (point.label ?? "")
          }`}
          style={styles.periodLabel}
        >
          {point.period}: {point.value === null ? t("analysis.notAvailable") : point.label}
        </Text>
      ))}
    </View>
  );
}
