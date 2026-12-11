import { useEffect, useState } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";
import type { ThemeFonts } from "../../theme/ThemeContext";
import type { ThemePalette } from "../../theme/tokens";
import { useTranslation } from "react-i18next";
import { ApiError, fetchFigureEvidence, type Company, type Evidence } from "../../api/apiClient";
import { Icon } from "../../components/Icon";

const OUTPUT_LABEL_KEYS: Record<string, string> = {
  provider_retrieved: "evidence.outputProvider",
  system_calculated: "evidence.outputCalculated",
  rule_produced: "evidence.outputRule",
  llm_generated: "evidence.outputLlm",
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
    error: { color: palette.error, fontSize: 14, fontWeight: "bold", marginTop: 8 },
    fieldLabel: { fontSize: 16, fontWeight: "bold", marginTop: 8 },
    heading: { fontFamily: fonts.display, fontSize: 20, fontWeight: "bold" },
  });
}

/** Full Evidence record for one figure in a stored report (FR-9, FR-10). */
export function EvidenceScreen({
  company,
  reportId,
  figureId,
  onBack,
}: {
  company: Company;
  reportId: string;
  figureId: string;
  onBack: () => void;
}) {
  const { palette, fonts } = useTheme();
  const styles = makeStyles(palette, fonts);
  const { t, i18n } = useTranslation();
  const [evidence, setEvidence] = useState<Evidence | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    void fetchFigureEvidence(company.company_id, reportId, figureId).then(
      (data) => {
        if (active) {
          setEvidence(data);
          setLoading(false);
        }
      },
      (err: unknown) => {
        if (active) {
          if (err instanceof ApiError) setError(err);
          setLoading(false);
        }
      },
    );
    return () => {
      active = false;
    };
  }, [company.company_id, reportId, figureId]);

  return (
    <View accessibilityLabel={t("evidence.heading")}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("common.back")}
        onPress={onBack}
        style={styles.backButton}
      >
        <View style={styles.buttonContent}>
          <Icon name="back" />
          <Text style={styles.buttonText}>{t("common.back")}</Text>
        </View>
      </Pressable>
      <Text accessibilityRole="header" style={styles.heading}>
        {t("evidence.heading")}
      </Text>
      <Text>
        {company.name} — {figureId}
      </Text>

      {loading ? <Text accessibilityLiveRegion="polite">{t("evidence.loading")}</Text> : null}
      {error ? (
        <Text accessibilityLiveRegion="assertive" style={styles.error}>
          {error.localizedMessage(i18n.language)}
        </Text>
      ) : null}
      {evidence === null && !error && !loading ? <Text>{t("evidence.notAvailable")}</Text> : null}

      {evidence !== null ? (
        <View>
          <Text style={styles.fieldLabel}>{t("evidence.source")}</Text>
          <Text>{evidence.source}</Text>
          <Text style={styles.fieldLabel}>{t("evidence.filing")}</Text>
          <Text>{evidence.filing_or_field}</Text>
          <Text style={styles.fieldLabel}>{t("evidence.formula")}</Text>
          <Text>{evidence.formula}</Text>
          <Text style={styles.fieldLabel}>{t("evidence.inputs")}</Text>
          {evidence.inputs && Object.keys(evidence.inputs).length > 0 ? (
            Object.entries(evidence.inputs).map(([name, value]) => (
              <Text key={name}>
                {name}: {value}
              </Text>
            ))
          ) : (
            <Text>—</Text>
          )}
          <Text style={styles.fieldLabel}>{t("evidence.result")}</Text>
          <Text>{evidence.result}</Text>
          <Text style={styles.fieldLabel}>{t("evidence.version")}</Text>
          <Text>{evidence.version}</Text>
          <Text style={styles.fieldLabel}>{t("evidence.outputLabel")}</Text>
          <Text>{t(OUTPUT_LABEL_KEYS[evidence.output_label] ?? "")}</Text>
        </View>
      ) : null}
    </View>
  );
}
