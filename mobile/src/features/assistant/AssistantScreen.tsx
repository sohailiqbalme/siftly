import { useEffect, useState } from "react";
import { Pressable, StyleSheet, TextInput, View } from "react-native";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";
import type { ThemeFonts } from "../../theme/ThemeContext";
import type { ThemePalette } from "../../theme/tokens";
import { useTranslation } from "react-i18next";
import { Icon } from "../../components/Icon";
import {
  askQuestion,
  fetchHistory,
  type AssistantAnswer,
  type AssistantHistoryEntry,
  type Company,
} from "../../api/apiClient";
import { ExplainPanel } from "../analysis/ExplainPanel";
import { plainBackendText, plainTextLabels } from "../../components/formatFigure";
import { ErrorWithRetry } from "../../components/ErrorWithRetry";
import { pressedStyle } from "../../components/pressedStyle";
import { loadErrorMessage } from "../../api/loadErrorMessage";
import { formatIsoDate } from "@siftly/shared";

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
    buttonContent: { alignItems: "center", flexDirection: "row", gap: 8 },
    buttonDisabled: {
      backgroundColor: palette.beige,
      borderColor: palette.sage,
    },
    buttonPressed: {
      opacity: 0.7,
    },
    buttonText: { fontSize: 16, fontWeight: "600" },
    error: { color: palette.error, fontSize: 14, fontWeight: "bold", marginTop: 8 },
    heading: { fontFamily: fonts.display, fontSize: 20, fontWeight: "bold" },
    input: {
      backgroundColor: palette.panel,
      color: palette.text,
      borderColor: palette.sage,
      borderRadius: 12,
      borderWidth: 1,
      marginTop: 4,
      minHeight: 44,
      fontSize: 16,
      paddingHorizontal: 12,
      paddingVertical: 8,
    },
    hint: { color: palette.textMuted, fontSize: 14, marginTop: 4 },
    label: { fontSize: 16, fontWeight: "bold", marginTop: 8 },
    sectionHeading: { fontFamily: fonts.display, fontSize: 18, fontWeight: "bold", marginTop: 16 },
  });
}

/** Assistant (FR-17): ask a question about one company, see the verified
 * answer with its cited evidence, and browse the saved history for it. */
export function AssistantScreen({
  company,
  onBack,
  onOpenVoice,
}: {
  company: Company;
  onBack: () => void;
  onOpenVoice?: (company: Company) => void;
}) {
  const { palette, fonts } = useTheme();
  const styles = makeStyles(palette, fonts);
  const { t, i18n } = useTranslation();
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<AssistantAnswer | null>(null);
  const [asking, setAsking] = useState(false);
  const [askError, setAskError] = useState("");
  const [history, setHistory] = useState<AssistantHistoryEntry[] | null>(null);
  const [historyError, setHistoryError] = useState("");
  const [historyLoading, setHistoryLoading] = useState(true);
  const [historyAttempt, setHistoryAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    void fetchHistory().then(
      (entries) => {
        if (active) {
          setHistory(entries.filter((entry) => entry.company_id === company.company_id));
          setHistoryLoading(false);
        }
      },
      (err: unknown) => {
        if (active) {
          setHistoryError(loadErrorMessage(err, i18n.language, t("auth.genericError")));
          setHistoryLoading(false);
        }
      },
    );
    return () => {
      active = false;
    };
    // t/i18n.language only localise error text.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [company.company_id, historyAttempt]);

  const retryHistory = () => {
    setHistoryLoading(true);
    setHistoryError("");
    setHistoryAttempt((count) => count + 1);
  };

  const submit = () => {
    const text = question.trim();
    if (text === "" || asking) return;
    setAsking(true);
    setAskError("");
    // Keep the previous answer until the new one arrives; a failed
    // re-ask must not blank it.
    void askQuestion(company.company_id, {
      question: text,
      language: i18n.language === "ur" ? "ur" : "en",
      speakAnswer: false,
    }).then(
      (data) => {
        setAnswer(data);
        setAsking(false);
        void fetchHistory().then(
          (entries) =>
            setHistory(entries.filter((entry) => entry.company_id === company.company_id)),
          (err: unknown) =>
            setHistoryError(loadErrorMessage(err, i18n.language, t("auth.genericError"))),
        );
      },
      (err: unknown) => {
        setAskError(loadErrorMessage(err, i18n.language, t("auth.genericError")));
        setAsking(false);
      },
    );
  };

  return (
    <View accessibilityLabel={t("assistant.heading")}>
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
      <Text accessibilityRole="header" style={styles.heading}>
        {t("assistant.heading")} — {company.name}
      </Text>
      <Text>{t("app.educationalNotice")}</Text>
      {onOpenVoice ? (
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={t("voice.heading")}
          onPress={() => onOpenVoice(company)}
          style={({ pressed }: { pressed: boolean }) => [styles.button, pressedStyle(pressed)]}
        >
          <View style={styles.buttonContent}>
            <Icon name="microphone" />
            <Text style={styles.buttonText}>{t("voice.heading")}</Text>
          </View>
        </Pressable>
      ) : null}

      <Text style={styles.label}>{t("assistant.questionLabel")}</Text>
      <TextInput
        accessibilityLabel={t("assistant.questionLabel")}
        value={question}
        onChangeText={setQuestion}
        placeholder={t("assistant.questionPlaceholder")}
        placeholderTextColor={palette.textMuted}
        autoComplete="off"
        autoCapitalize="sentences"
        returnKeyType="send"
        onSubmitEditing={submit}
        style={styles.input}
      />
      {question.trim() === "" ? (
        <Text style={styles.hint}>{t("assistant.typeQuestionFirst")}</Text>
      ) : null}
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("assistant.askButton")}
        accessibilityState={{ disabled: asking || question.trim() === "" }}
        onPress={submit}
        disabled={asking || question.trim() === ""}
        style={({ pressed }: { pressed: boolean }) => [
          styles.button,
          pressed ? styles.buttonPressed : null,
          asking || question.trim() === "" ? styles.buttonDisabled : null,
        ]}
      >
        <View style={styles.buttonContent}>
          <Icon name="document" />
          <Text style={styles.buttonText}>{t("assistant.askButton")}</Text>
        </View>
      </Pressable>

      {asking ? <Text accessibilityLiveRegion="polite">{t("assistant.loading")}</Text> : null}
      {askError ? (
        <ErrorWithRetry message={askError} onRetry={submit} retryDisabled={asking} />
      ) : null}
      {answer !== null ? <ExplainPanel explanation={answer.answer} /> : null}

      <Text accessibilityRole="header" style={styles.sectionHeading}>
        {t("assistant.historyHeading")}
      </Text>
      {historyLoading ? (
        <Text accessibilityLiveRegion="polite">{t("assistant.loadingHistory")}</Text>
      ) : null}
      {historyError ? (
        <ErrorWithRetry
          message={historyError}
          onRetry={retryHistory}
          retryDisabled={historyLoading}
        />
      ) : null}
      {history !== null ? (
        history.length === 0 ? (
          <Text>{t("assistant.noHistory")}</Text>
        ) : (
          history.map((entry) => (
            <View key={entry.id}>
              <Text>
                {entry.question} —{" "}
                {t(
                  entry.input_method === "spoken"
                    ? "assistant.inputMethodSpoken"
                    : "assistant.inputMethodTyped",
                )}{" "}
                · {formatIsoDate(entry.created_at, i18n.language)}
              </Text>
              <Text>{plainBackendText(entry.answer.answer_text, plainTextLabels(t))}</Text>
            </View>
          ))
        )
      ) : null}
    </View>
  );
}
