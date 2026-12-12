import { StyleSheet, View } from "react-native";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";
import type { ThemeFonts } from "../../theme/ThemeContext";
import type { ThemePalette } from "../../theme/tokens";
import { useTranslation } from "react-i18next";
import type { VerifiedExplanation } from "../../api/apiClient";
import { plainBackendText, plainTextLabels } from "../../components/formatFigure";

function makeStyles(palette: ThemePalette, fonts: ThemeFonts) {
  return StyleSheet.create({
    heading: { fontFamily: fonts.display, fontSize: 18, fontWeight: "bold", marginTop: 16 },
    notice: { color: palette.textMuted, fontSize: 14, marginTop: 12 },
  });
}

export function ExplainPanel({ explanation }: { explanation: VerifiedExplanation }) {
  const { palette, fonts } = useTheme();
  const styles = makeStyles(palette, fonts);
  const { t } = useTranslation();
  return (
    <View accessibilityLabel={t("analysis.explanationHeading")}>
      <Text accessibilityRole="header" style={styles.heading}>
        {t("analysis.explanationHeading")}
      </Text>
      <Text>{plainBackendText(explanation.answer_text, plainTextLabels(t))}</Text>
      {explanation.claims && explanation.claims.length > 0
        ? explanation.claims.map((claim) => (
            <Text key={claim.claim_text}>
              {plainBackendText(claim.claim_text, plainTextLabels(t))}
            </Text>
          ))
        : null}
      {explanation.cited_evidence && explanation.cited_evidence.length > 0 ? (
        <View>
          <Text accessibilityRole="header">{t("assistant.citationsHeading")}</Text>
          {explanation.cited_evidence.map((evidence) => (
            <Text key={`${evidence.source}-${evidence.filing_or_field}-${evidence.result}`}>
              {evidence.source} — {plainBackendText(evidence.filing_or_field, plainTextLabels(t))}
            </Text>
          ))}
        </View>
      ) : null}
      <Text style={styles.notice}>{t("app.educationalNotice")}</Text>
    </View>
  );
}
