import { Pressable, StyleSheet, Text, View } from "react-native";
import { useTranslation } from "react-i18next";
import type { Company, RiskFinding } from "../../api/apiClient";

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
  triggeredLabel: { fontWeight: "bold" },
  triggeredRow: { borderLeftColor: "#005fcc", borderLeftWidth: 4, paddingLeft: 8 },
});

export function findingFigureId(finding: RiskFinding): string {
  return `finding:${finding.rule_id}`;
}

/** Findings list shared by the analysis dashboard and the report view. */
export function FindingsList({
  findings,
  reportId,
  company,
  onOpenEvidence,
  onExplainFinding,
}: {
  findings: RiskFinding[];
  reportId: string | null;
  company: Company;
  onOpenEvidence: (company: Company, reportId: string, figureId: string) => void;
  onExplainFinding?: (ruleId: string) => void;
}) {
  const { t } = useTranslation();
  return (
    <View>
      {findings.map((finding) => (
        <View
          key={finding.finding_id}
          style={[styles.row, finding.triggered ? styles.triggeredRow : null]}
        >
          <Text>
            {finding.name} —{" "}
            {t(
              finding.label === "risk_finding"
                ? "analysis.labelRiskFinding"
                : "analysis.labelNeutral",
            )}{" "}
            (
            <Text style={finding.triggered ? styles.triggeredLabel : undefined}>
              {finding.triggered ? t("analysis.triggered") : t("analysis.notTriggered")}
            </Text>
            )
          </Text>
          <Text>{finding.reason}</Text>
          <Text style={styles.small}>
            {finding.evidence.source} — {finding.evidence.formula}
          </Text>
          {reportId ? (
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={`${t("analysis.viewEvidence")} ${findingFigureId(finding)}`}
              onPress={() => onOpenEvidence(company, reportId, findingFigureId(finding))}
              style={styles.button}
            >
              <Text style={styles.buttonText}>{t("analysis.viewEvidence")}</Text>
            </Pressable>
          ) : null}
          {onExplainFinding ? (
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={`${t("analysis.explainFinding")} ${finding.rule_id}`}
              onPress={() => onExplainFinding(finding.rule_id)}
              style={styles.button}
            >
              <Text style={styles.buttonText}>{t("analysis.explainFinding")}</Text>
            </Pressable>
          ) : null}
        </View>
      ))}
    </View>
  );
}
