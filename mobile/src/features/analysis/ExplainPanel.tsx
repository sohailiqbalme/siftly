import { StyleSheet, Text, View } from "react-native";
import { useTranslation } from "react-i18next";
import type { VerifiedExplanation } from "../../api/apiClient";

const styles = StyleSheet.create({
  heading: { fontSize: 18, fontWeight: "bold", marginTop: 16 },
  notice: { fontSize: 14, marginTop: 12 },
});

export function ExplainPanel({ explanation }: { explanation: VerifiedExplanation }) {
  const { t } = useTranslation();
  return (
    <View accessibilityLabel={t("analysis.explanationHeading")}>
      <Text accessibilityRole="header" style={styles.heading}>
        {t("analysis.explanationHeading")}
      </Text>
      <Text>{explanation.answer_text}</Text>
      {explanation.claims && explanation.claims.length > 0
        ? explanation.claims.map((claim) => <Text key={claim.claim_text}>{claim.claim_text}</Text>)
        : null}
      {explanation.cited_evidence && explanation.cited_evidence.length > 0 ? (
        <View>
          <Text accessibilityRole="header">{t("assistant.citationsHeading")}</Text>
          {explanation.cited_evidence.map((evidence) => (
            <Text key={`${evidence.source}-${evidence.filing_or_field}-${evidence.result}`}>
              {evidence.source} — {evidence.filing_or_field} — {evidence.result}
            </Text>
          ))}
        </View>
      ) : null}
      <Text style={styles.notice}>{t("app.educationalNotice")}</Text>
    </View>
  );
}
