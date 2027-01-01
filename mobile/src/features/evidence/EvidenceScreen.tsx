import { useEffect, useState } from "react";
import { Linking, Pressable, StyleSheet, View } from "react-native";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";
import type { ThemeFonts } from "../../theme/ThemeContext";
import type { ThemePalette } from "../../theme/tokens";
import { useTranslation } from "react-i18next";
import { fetchFigureEvidence, type Company, type Evidence } from "../../api/apiClient";
import { ErrorWithRetry } from "../../components/ErrorWithRetry";
import { pressedStyle } from "../../components/pressedStyle";
import { loadErrorMessage } from "../../api/loadErrorMessage";
import { Icon } from "../../components/Icon";
import { formatIsoDate } from "@siftly/shared";
import {
  formatExactNumber,
  plainBackendText,
  plainTextLabels,
  plainFieldName,
  plainFieldValue,
  plainFigureId,
} from "../../components/formatFigure";

const FACT_KIND_KEYS: Record<string, string> = {
  provider_fact: "evidence.factProvider",
  derived: "evidence.factDerived",
  project_rule: "evidence.factRule",
  user_assumption: "evidence.factAssumption",
  explanation: "evidence.factExplanation",
};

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
    card: {
      backgroundColor: palette.panel,
      borderColor: palette.border,
      borderRadius: 16,
      borderWidth: 1,
      marginTop: 12,
      overflow: "hidden",
      padding: 16,
    },
    fieldLabel: {
      color: palette.olive,
      fontFamily: fonts.mono,
      fontSize: 13,
      fontWeight: "700",
      marginTop: 14,
    },
    fieldValue: { fontFamily: fonts.mono, fontSize: 14, marginTop: 2 },
    figureId: { color: palette.sidebarMuted, fontFamily: fonts.mono, fontSize: 13, marginTop: 4 },
    heading: {
      color: palette.sidebarText,
      fontFamily: fonts.display,
      fontSize: 22,
      fontWeight: "bold",
    },
    sheetHeader: {
      backgroundColor: palette.sidebarFrom,
      borderRadius: 16,
      marginTop: 8,
      padding: 16,
    },
  });
}

/**
 * Evidence trace for one figure in a stored report (FR-9, FR-10),
 * presented as the v6 sheet: forest header band, then source, filing,
 * formula, inputs, result, version and output label in mono rows. A
 * true swipe-up bottom sheet is phase two; the trace content and order
 * already match the web evidence modal.
 */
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
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);

  const retryLoad = () => {
    setLoading(true);
    setError("");
    setAttempt((count) => count + 1);
  };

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
          setError(loadErrorMessage(err, i18n.language, t("auth.genericError")));
          setLoading(false);
        }
      },
    );
    return () => {
      active = false;
    };
    // t/i18n.language only localise error text.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [company.company_id, reportId, figureId, attempt]);

  return (
    <View accessibilityLabel={t("evidence.heading")}>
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
      <View style={styles.sheetHeader}>
        <Text accessibilityRole="header" style={styles.heading}>
          {t("evidence.heading")}
        </Text>
        <Text style={styles.figureId}>
          {company.name} — {plainFigureId(figureId, i18n.language, plainTextLabels(t))}
        </Text>
      </View>

      {loading ? <Text accessibilityLiveRegion="polite">{t("evidence.loading")}</Text> : null}
      {error ? (
        <ErrorWithRetry message={error} onRetry={retryLoad} retryDisabled={loading} />
      ) : null}
      {evidence === null && !error && !loading ? <Text>{t("evidence.notAvailable")}</Text> : null}

      {evidence !== null ? (
        <View style={styles.card}>
          <Text style={styles.fieldLabel}>{t("evidence.publisher")}</Text>
          <Text style={styles.fieldValue}>
            {plainBackendText(evidence.source, plainTextLabels(t))}
          </Text>
          <Text style={styles.fieldLabel}>{t("evidence.source")}</Text>
          <Text style={styles.fieldValue}>
            {plainBackendText(evidence.source, plainTextLabels(t))}
          </Text>
          <Text style={styles.fieldLabel}>{t("evidence.filing")}</Text>
          <Text style={styles.fieldValue}>
            {plainBackendText(evidence.filing_or_field, plainTextLabels(t))}
          </Text>
          <Text style={styles.fieldLabel}>{t("evidence.exactLocation")}</Text>
          <Text style={styles.fieldValue}>
            {plainBackendText(evidence.filing_or_field, plainTextLabels(t))}
          </Text>
          {evidence.source_url ? (
            <Pressable
              accessibilityRole="link"
              accessibilityLabel={t("cover.fe06ConceptOpenOriginal")}
              onPress={() => void Linking.openURL(evidence.source_url as string)}
              style={({ pressed }: { pressed: boolean }) => pressedStyle(pressed)}
            >
              <Text style={styles.fieldValue}>{t("cover.fe06ConceptOpenOriginal")}</Text>
            </Pressable>
          ) : (
            <Text accessibilityLiveRegion="polite" style={styles.fieldValue}>
              {t("evidence.noLinkNote", {
                reason: evidence.link_reason || t("evidence.noLinkReasonDefault"),
              })}
            </Text>
          )}
          <Text style={styles.fieldLabel}>{t("evidence.formula")}</Text>
          <Text style={styles.fieldValue}>
            {plainBackendText(evidence.formula, plainTextLabels(t))}
          </Text>
          <Text style={styles.fieldLabel}>{t("evidence.inputs")}</Text>
          {evidence.inputs && Object.keys(evidence.inputs).length > 0 ? (
            // D99 defence in depth: never render a raw-close input, even
            // if an older payload carries one. Provenance keys stay.
            Object.entries(evidence.inputs)
              .filter(([name]) => name !== "share_price" && !name.endsWith(".share_price"))
              .map(([name, value]) => (
                <Text key={name} style={styles.fieldValue}>
                  {plainFieldName(name)}: {plainFieldValue(value, i18n.language)}
                </Text>
              ))
          ) : (
            <Text>—</Text>
          )}
          <Text style={styles.fieldLabel}>{t("evidence.result")}</Text>
          {/* Exact value belongs here, in the evidence detail view. */}
          <Text style={styles.fieldValue}>
            {formatExactNumber(evidence.result, i18n.language) ??
              plainBackendText(evidence.result, plainTextLabels(t))}
          </Text>
          <Text style={styles.fieldValue}>
            {t("evidence.recordedOn", {
              date: formatIsoDate(evidence.timestamp, i18n.language),
            })}
          </Text>
          <Text style={styles.fieldLabel}>{t("evidence.freshness")}</Text>
          <Text style={styles.fieldValue}>{formatIsoDate(evidence.timestamp, i18n.language)}</Text>
          <Text style={styles.fieldLabel}>{t("evidence.rounding")}</Text>
          <Text style={styles.fieldValue}>{t("evidence.defaultRounding")}</Text>
          <Text style={styles.fieldLabel}>{t("evidence.assumptions")}</Text>
          <Text style={styles.fieldValue}>{t("evidence.defaultAssumptions")}</Text>
          <Text style={styles.fieldLabel}>{t("evidence.applicability")}</Text>
          <Text style={styles.fieldValue}>{t("evidence.defaultApplicability")}</Text>
          <Text style={styles.fieldLabel}>{t("evidence.limitsLabel")}</Text>
          <Text style={styles.fieldValue}>{t("evidence.defaultLimit")}</Text>
          <Text style={styles.fieldLabel}>{t("evidence.factKind")}</Text>
          <Text>
            {evidence.fact_kind && FACT_KIND_KEYS[evidence.fact_kind]
              ? t(FACT_KIND_KEYS[evidence.fact_kind] as string)
              : t("analysis.notAvailable")}
          </Text>
          <Text style={styles.fieldLabel}>{t("evidence.outputLabel")}</Text>
          <Text>
            {OUTPUT_LABEL_KEYS[evidence.output_label]
              ? t(OUTPUT_LABEL_KEYS[evidence.output_label] as string)
              : evidence.output_label}
          </Text>
        </View>
      ) : null}
    </View>
  );
}
