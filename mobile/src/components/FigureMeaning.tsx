import { StyleSheet, View } from "react-native";
import { useTranslation } from "react-i18next";
import { ThemedText as Text } from "../theme/ThemedText";
import { useTheme } from "../theme/ThemeContext";
import type { ThemePalette } from "../theme/tokens";
import { metricGuideKey } from "./formatFigure";

function makeStyles(palette: ThemePalette) {
  return StyleSheet.create({
    meaning: { color: palette.textMuted, fontSize: 14, marginTop: 2 },
    read: { color: palette.textMuted, fontSize: 13, marginTop: 2 },
  });
}

/**
 * Plain-words guide for one figure: the one-line meaning and the
 * how-to-read line from figures.metrics (English and Urdu, shared
 * with web). No wording is invented here; a figure outside the
 * catalogue shows nothing rather than a guessed meaning.
 */
export function FigureMeaning({ metricId }: { metricId: string }) {
  const { palette } = useTheme();
  const styles = makeStyles(palette);
  const { t } = useTranslation();
  const guideKey = metricGuideKey(metricId);
  if (!guideKey) return null;
  const meaning = t(`figures.metrics.${guideKey}.meaning`);
  const read = t(`figures.metrics.${guideKey}.read`);
  if (meaning.startsWith("figures.metrics.")) return null;
  return (
    <View>
      <Text style={styles.meaning}>{meaning}</Text>
      <Text style={styles.read}>
        {t("figures.howToRead")}: {read}
      </Text>
    </View>
  );
}

/** Localised plain name for a catalogue metric, falling back to the
 * name the payload carries for figures outside the catalogue. */
export function usePlainMetricName(): (metricId: string, fallback: string) => string {
  const { t } = useTranslation();
  return (metricId, fallback) => {
    const guideKey = metricGuideKey(metricId);
    if (!guideKey) return fallback;
    const name = t(`figures.metrics.${guideKey}.name`);
    return name.startsWith("figures.metrics.") ? fallback : name;
  };
}
