import { Pressable, StyleSheet, View } from "react-native";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";
import type { ThemeFonts } from "../../theme/ThemeContext";
import type { ThemePalette } from "../../theme/tokens";
import { useTranslation } from "react-i18next";
import type { Company, RiskFinding } from "../../api/apiClient";
import { formatIsoDate } from "@siftly/shared";
import { plainBackendText, plainTextLabels } from "../../components/formatFigure";
import { ThresholdDistanceLines } from "./ThresholdDistanceLines";
import { pressedStyle } from "../../components/pressedStyle";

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
    buttonDisabled: { backgroundColor: palette.beige, borderColor: palette.sage },
    buttonText: { fontSize: 16, fontWeight: "600" },
    row: { marginTop: 8 },
    small: { color: palette.textMuted, fontFamily: fonts.mono, fontSize: 13 },
    triggeredLabel: { fontWeight: "bold" },
    triggeredRow: { borderStartColor: palette.olive, borderStartWidth: 4, paddingStart: 8 },
  });
}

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
  explaining = false,
}: {
  findings: RiskFinding[];
  reportId: string | null;
  company: Company;
  onOpenEvidence: (company: Company, reportId: string, figureId: string) => void;
  onExplainFinding?: (ruleId: string) => void;
  explaining?: boolean;
}) {
  const { palette, fonts } = useTheme();
  const styles = makeStyles(palette, fonts);
  const { t, i18n } = useTranslation();
  const riskRules = t("docs.riskRules", { returnObjects: true }) as unknown as {
    id: string;
    checks: string;
  }[];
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
          {Array.isArray(riskRules) ? (
            <Text style={styles.small}>
              {riskRules.find((rule) => rule.id === finding.rule_id)?.checks ?? ""}
            </Text>
          ) : null}
          <Text>{plainBackendText(finding.reason, plainTextLabels(t))}</Text>
          <ThresholdDistanceLines distances={finding.threshold_distances} />
          <Text style={styles.small}>
            {t("figures.periodEnded", { date: formatIsoDate(finding.period_end, i18n.language) })}
          </Text>
          <Text style={styles.small}>
            {finding.evidence.source} —{" "}
            {plainBackendText(finding.evidence.formula, plainTextLabels(t))}
          </Text>
          {reportId ? (
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={`${t("analysis.viewEvidence")} ${finding.name}`}
              onPress={() => onOpenEvidence(company, reportId, findingFigureId(finding))}
              style={({ pressed }: { pressed: boolean }) => [styles.button, pressedStyle(pressed)]}
            >
              <Text style={styles.buttonText}>{t("analysis.viewEvidence")}</Text>
            </Pressable>
          ) : null}
          {onExplainFinding ? (
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={`${t("analysis.explainFinding")} ${finding.name}`}
              accessibilityState={{ disabled: explaining }}
              onPress={() => onExplainFinding(finding.rule_id)}
              disabled={explaining}
              style={({ pressed }: { pressed: boolean }) => [
                styles.button,
                pressedStyle(pressed),
                explaining ? styles.buttonDisabled : null,
              ]}
            >
              <Text style={styles.buttonText}>{t("analysis.explainFinding")}</Text>
            </Pressable>
          ) : null}
        </View>
      ))}
    </View>
  );
}
