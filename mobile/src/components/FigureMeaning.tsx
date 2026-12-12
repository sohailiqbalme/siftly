import { StyleSheet, View } from "react-native";
import { useTranslation } from "react-i18next";
import { ThemedText as Text } from "../theme/ThemedText";
import { useTheme } from "../theme/ThemeContext";
import type { ThemePalette } from "../theme/tokens";
import { metricSlug, plainBackendText } from "./formatFigure";

type CatalogueFormula = {
  id: string;
  name: string;
  measures: string;
  example: string;
};

function makeStyles(palette: ThemePalette) {
  return StyleSheet.create({
    example: { color: palette.textMuted, fontSize: 13, marginTop: 2 },
    meaning: { color: palette.textMuted, fontSize: 14, marginTop: 2 },
  });
}

/**
 * Plain name support for one figure: the one-line meaning from the
 * published formula catalogue (docs.formulas, English and Urdu) and
 * its worked example as the how-to-read line, labelled illustrative.
 * No new wording is invented here; a figure outside the catalogue
 * shows nothing rather than a guessed meaning.
 */
export function FigureMeaning({ metricId }: { metricId: string }) {
  const { palette } = useTheme();
  const styles = makeStyles(palette);
  const { t } = useTranslation();
  const slug = metricSlug(metricId);
  if (!slug) return null;
  const formulas = t("docs.formulas", { returnObjects: true }) as unknown as CatalogueFormula[];
  const formula = Array.isArray(formulas) ? formulas.find((item) => item.id === slug) : undefined;
  if (!formula) return null;
  return (
    <View>
      <Text style={styles.meaning}>{formula.measures}</Text>
      <Text style={styles.example}>
        {t("docs.example")}: {plainBackendText(formula.example)} {t("docs.exampleNote")}
      </Text>
    </View>
  );
}
