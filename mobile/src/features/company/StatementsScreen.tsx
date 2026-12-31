import { useEffect, useState } from "react";
import { Linking, Pressable, StyleSheet, View } from "react-native";
import { useTranslation } from "react-i18next";
import {
  fetchFilingEvents,
  fetchStatements,
  type Company,
  type FilingEventCheck,
  type FinancialStatement,
} from "../../api/apiClient";
import { loadErrorMessage } from "../../api/loadErrorMessage";
import { ErrorWithRetry } from "../../components/ErrorWithRetry";
import { pressedStyle } from "../../components/pressedStyle";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";

/** Statements + filing-events parity (slice 4): the same stored
 * statements and OBS-001 filing-event check the web company screen
 * shows. Honest states only: no statements / not checked / load error
 * are never rendered as a clean result, and no figure is invented. */
export function StatementsScreen({ company, onBack }: { company: Company; onBack: () => void }) {
  const { palette, fonts } = useTheme();
  const { t, i18n } = useTranslation();
  const [statements, setStatements] = useState<FinancialStatement[] | null>(null);
  const [check, setCheck] = useState<FilingEventCheck | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    void Promise.allSettled([
      fetchStatements(company.company_id),
      fetchFilingEvents(company.company_id),
    ]).then(([statementsResult, checkResult]) => {
      if (!active) return;
      if (statementsResult.status === "fulfilled") {
        setStatements(statementsResult.value);
      } else {
        setStatements(null);
        setError(
          loadErrorMessage(statementsResult.reason, i18n.language, t("parity.statementsError")),
        );
      }
      // A failed filing-event load is not_available, never "none found".
      setCheck(checkResult.status === "fulfilled" ? checkResult.value : null);
      setLoading(false);
    });
    return () => {
      active = false;
    };
    // t/i18n.language only localise error text.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [company.company_id, attempt]);

  const styles = StyleSheet.create({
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
    heading: { fontFamily: fonts.display, fontSize: 20, fontWeight: "bold" },
    sectionHeading: { fontFamily: fonts.display, fontSize: 18, fontWeight: "bold", marginTop: 16 },
    small: { color: palette.textMuted, fontSize: 14 },
    linkButton: {
      backgroundColor: palette.softFill,
      borderColor: palette.olive,
      borderRadius: 12,
      borderWidth: 1,
      marginTop: 6,
      minHeight: 44,
      paddingHorizontal: 16,
      paddingVertical: 12,
    },
  });

  return (
    <View accessibilityLabel={t("parity.statementsHeading")}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("common.back")}
        onPress={onBack}
        style={({ pressed }: { pressed: boolean }) => [styles.backButton, pressedStyle(pressed)]}
      >
        <Text style={styles.buttonText}>{t("common.back")}</Text>
      </Pressable>
      <Text accessibilityRole="header" style={styles.heading}>
        {t("parity.statementsHeading")} — {company.name}
      </Text>
      <Text>{t("app.educationalNotice")}</Text>
      {loading ? (
        <Text accessibilityLiveRegion="polite">{t("parity.statementsLoading")}</Text>
      ) : null}
      {error ? (
        <ErrorWithRetry
          message={error}
          onRetry={() => {
            setLoading(true);
            setError("");
            setAttempt((count) => count + 1);
          }}
          retryDisabled={loading}
        />
      ) : null}
      {!loading && !error && statements !== null && statements.length === 0 ? (
        <Text>{t("parity.statementsEmpty")}</Text>
      ) : null}
      {(statements ?? []).map((statement) => (
        <View key={statement.statement_id}>
          <Text accessibilityRole="header" style={styles.sectionHeading}>
            {statement.filing_type} — {statement.period_type} —{" "}
            {t("parity.periodEnded", { date: statement.period_end })}
          </Text>
          <Text style={styles.small}>
            {t("parity.filedOn", { date: String(statement.filed_at).slice(0, 10) })} ·{" "}
            {statement.currency} · {t("parity.source", { source: statement.provider })} ·{" "}
            {statement.filing_reference}
          </Text>
          {Object.entries(statement.items ?? {}).map(([key, value]) => (
            <Text key={key} style={styles.small}>
              {key}: {String(value)} {statement.currency}
              {statement.item_sources?.[key] ? ` (${statement.item_sources[key]})` : ""}
            </Text>
          ))}
        </View>
      ))}

      <Text accessibilityRole="header" style={styles.sectionHeading}>
        {t("company.filingEvents.heading")}
      </Text>
      <Text style={styles.small}>{t("company.filingEvents.note")}</Text>
      {loading ? (
        <Text accessibilityLiveRegion="polite">{t("company.filingEvents.loading")}</Text>
      ) : check === null || check.status === "not_available" ? (
        <Text>{t("company.filingEvents.notAvailable")}</Text>
      ) : check.status === "none_found" ? (
        <Text>
          {t("company.filingEvents.noneFound", {
            from: check.checked_from ?? "",
            to: check.checked_to ?? "",
          })}
        </Text>
      ) : (
        <>
          <Text>
            {t("company.filingEvents.foundSummary", {
              from: check.checked_from ?? "",
              to: check.checked_to ?? "",
              count: (check.events ?? []).length,
            })}
          </Text>
          {(check.events ?? []).map((event) => (
            <View key={event.event_id}>
              <Text accessibilityRole="header">
                {t(`company.filingEvents.kinds.${event.kind}.title`)}
              </Text>
              <Text style={styles.small}>
                {t("company.filingEvents.filedOn", { date: event.filing_date })} · {event.form}
                {event.item
                  ? ` · ${t("company.filingEvents.itemLabel", { item: event.item })}`
                  : ""}{" "}
                · {event.source}
              </Text>
              <Text style={styles.small}>
                {t("company.filingEvents.whatThisMeans")}:{" "}
                {t(`company.filingEvents.kinds.${event.kind}.meaning`)}
              </Text>
              <Pressable
                accessibilityRole="link"
                accessibilityLabel={t("company.filingEvents.viewFiling")}
                onPress={() => void Linking.openURL(event.filing_url)}
                style={({ pressed }: { pressed: boolean }) => [
                  styles.linkButton,
                  pressedStyle(pressed),
                ]}
              >
                <Text style={styles.buttonText}>{t("company.filingEvents.viewFiling")}</Text>
              </Pressable>
            </View>
          ))}
        </>
      )}
    </View>
  );
}
