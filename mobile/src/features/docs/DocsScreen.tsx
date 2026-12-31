import { Pressable, StyleSheet, View } from "react-native";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";
import type { ThemeFonts } from "../../theme/ThemeContext";
import type { ThemePalette } from "../../theme/tokens";
import { useTranslation } from "react-i18next";
import { Icon } from "../../components/Icon";
import { pressedStyle } from "../../components/pressedStyle";
import { plainBackendText, plainTextLabels } from "../../components/formatFigure";

type DocsFormula = {
  id: string;
  name: string;
  measures: string;
  formula: string;
  inputs: string;
  source: string;
  example: string;
  limitations?: string;
  adaptation?: string;
};

type DocsRiskRule = {
  id: string;
  name: string;
  checks: string;
  test: string;
  threshold: "provisional" | "none";
  source: string;
};

function makeStyles(palette: ThemePalette, fonts: ThemeFonts) {
  return StyleSheet.create({
    backButton: {
      backgroundColor: palette.softFill,
      borderColor: palette.olive,
      borderRadius: 12,
      borderWidth: 1,
      marginBottom: 8,
      minHeight: 44,
      paddingHorizontal: 16,
      paddingVertical: 12,
    },
    buttonText: { fontSize: 16, fontWeight: "600" },
    buttonContent: { alignItems: "center", flexDirection: "row", gap: 8 },
    fieldLabel: { fontSize: 16, fontWeight: "bold", marginTop: 8 },
    heading: { fontFamily: fonts.display, fontSize: 20, fontWeight: "bold" },
    itemHeading: { fontFamily: fonts.display, fontSize: 17, fontWeight: "bold", marginTop: 12 },
    sectionHeading: { fontFamily: fonts.display, fontSize: 18, fontWeight: "bold", marginTop: 16 },
  });
}

/** Public documentation (FR-21): the 26-formula catalogue, the 8 risk
 * rules, how the system works, its limits and its references. */
export function DocsScreen({ onBack }: { onBack?: () => void }) {
  const { palette, fonts } = useTheme();
  const styles = makeStyles(palette, fonts);
  const { t } = useTranslation();
  const formulas = t("docs.formulas", { returnObjects: true }) as unknown as DocsFormula[];
  const riskRules = t("docs.riskRules", { returnObjects: true }) as unknown as DocsRiskRule[];
  const steps = t("cover.howSteps", { returnObjects: true }) as unknown as string[];
  return (
    <View accessibilityLabel={t("docs.heading")}>
      {onBack ? (
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={t("common.back")}
          onPress={onBack}
          style={({ pressed }: { pressed: boolean }) => [styles.backButton, pressedStyle(pressed)]}
        >
          <View style={styles.buttonContent}>
            <Icon name="back" />
            <Text style={styles.buttonText}>{t("common.back")}</Text>
          </View>
        </Pressable>
      ) : null}
      <Text accessibilityRole="header" style={styles.heading}>
        {t("docs.heading")}
      </Text>
      <Text>{t("docs.intro")}</Text>

      <Text accessibilityRole="header" style={styles.sectionHeading}>
        {t("docs.howHeading")}
      </Text>
      {steps.map((step) => (
        <Text key={step}>• {step}</Text>
      ))}

      <Text accessibilityRole="header" style={styles.sectionHeading}>
        {t("docs.formulasHeading")}
      </Text>
      <Text>{t("docs.formulasIntro")}</Text>
      {formulas.map((formula) => (
        <View key={formula.id}>
          <Text accessibilityRole="header" style={styles.itemHeading}>
            {formula.name}
          </Text>
          <Text style={styles.fieldLabel}>{t("docs.whatItMeasures")}</Text>
          <Text>{formula.measures}</Text>
          <Text style={styles.fieldLabel}>{t("docs.formula")}</Text>
          <Text>{formula.formula}</Text>
          <Text style={styles.fieldLabel}>{t("docs.inputs")}</Text>
          <Text>{formula.inputs}</Text>
          <Text style={styles.fieldLabel}>{t("docs.source")}</Text>
          <Text>{plainBackendText(formula.source, plainTextLabels(t))}</Text>
          <Text style={styles.fieldLabel}>{t("docs.example")}</Text>
          <Text>
            {plainBackendText(formula.example, plainTextLabels(t))} {t("docs.exampleNote")}
          </Text>
          {formula.limitations ? (
            <>
              <Text style={styles.fieldLabel}>{t("docs.limitations")}</Text>
              <Text>{formula.limitations}</Text>
            </>
          ) : null}
          {formula.adaptation ? (
            <>
              <Text style={styles.fieldLabel}>{t("docs.adaptation")}</Text>
              <Text>{formula.adaptation}</Text>
            </>
          ) : null}
        </View>
      ))}

      <Text accessibilityRole="header" style={styles.sectionHeading}>
        {t("docs.riskRulesHeading")}
      </Text>
      <Text>{t("docs.riskRulesIntro")}</Text>
      {riskRules.map((rule) => (
        <View key={rule.id}>
          <Text accessibilityRole="header" style={styles.itemHeading}>
            {rule.name}
          </Text>
          <Text style={styles.fieldLabel}>{t("docs.whatItChecks")}</Text>
          <Text>{rule.checks}</Text>
          <Text style={styles.fieldLabel}>{t("docs.test")}</Text>
          <Text>{plainBackendText(rule.test, plainTextLabels(t))}</Text>
          <Text style={styles.fieldLabel}>{t("docs.threshold")}</Text>
          <Text>
            {rule.threshold === "provisional"
              ? t("docs.thresholdProvisional")
              : t("docs.thresholdNone")}
          </Text>
          <Text style={styles.fieldLabel}>{t("docs.source")}</Text>
          <Text>{plainBackendText(rule.source, plainTextLabels(t))}</Text>
        </View>
      ))}

      <Text accessibilityRole="header" style={styles.sectionHeading}>
        {t("docs.limitsHeading")}
      </Text>
      <Text>{t("docs.limitsText")}</Text>
      <Text>{t("app.educationalNotice")}</Text>

      <Text accessibilityRole="header" style={styles.sectionHeading}>
        {t("docs.referencesHeading")}
      </Text>
      <Text>{t("docs.referencesText")}</Text>
    </View>
  );
}
