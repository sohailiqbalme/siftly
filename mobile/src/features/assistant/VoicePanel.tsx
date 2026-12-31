import { useState } from "react";
import { Pressable, StyleSheet, TextInput, View } from "react-native";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";
import type { ThemeFonts } from "../../theme/ThemeContext";
import type { ThemePalette } from "../../theme/tokens";
import { useTranslation } from "react-i18next";
import { Icon } from "../../components/Icon";
import {
  askQuestion,
  fetchHistoryEntry,
  type AssistantAnswer,
  type Company,
} from "../../api/apiClient";
import { ExplainPanel } from "../analysis/ExplainPanel";
import { plainBackendText, plainTextLabels } from "../../components/formatFigure";
import { ErrorWithRetry } from "../../components/ErrorWithRetry";
import { pressedStyle } from "../../components/pressedStyle";
import { loadErrorMessage } from "../../api/loadErrorMessage";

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

/** Voice on mobile (FR-18): a typed question with a spoken answer. Voice
 * recording needs a native recording library, which is not chosen for this
 * build — the record control says so instead of failing silently.
 * TODO(supervisor): choose the native audio library for recording and
 * playback on mobile. */
export function VoicePanel({ company, onBack }: { company: Company; onBack: () => void }) {
  const { palette, fonts } = useTheme();
  const styles = makeStyles(palette, fonts);
  const { t, i18n } = useTranslation();
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<AssistantAnswer | null>(null);
  const [transcript, setTranscript] = useState<string | null>(null);
  const [askError, setAskError] = useState("");
  const [asking, setAsking] = useState(false);

  const submit = (rawText?: string) => {
    const text = (rawText ?? question).trim();
    if (text === "" || asking) return;
    setAsking(true);
    setAskError("");
    // Keep the previous answer and transcript until the new answer
    // arrives; a failed re-ask must not blank them.
    void askQuestion(company.company_id, {
      question: text,
      language: i18n.language === "ur" ? "ur" : "en",
      speakAnswer: true,
    }).then(
      (data) => {
        setAnswer(data);
        setAsking(false);
        void fetchHistoryEntry(data.history_id).then(
          (entry) => setTranscript(entry.question),
          // The typed question is the transcript the user sent; show
          // that rather than leaving a stale earlier transcript.
          () => setTranscript(text),
        );
      },
      (err: unknown) => {
        setAskError(loadErrorMessage(err, i18n.language, t("auth.genericError")));
        setAsking(false);
      },
    );
  };

  return (
    <View accessibilityLabel={t("voice.heading")}>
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
        {t("voice.heading")} — {company.name}
      </Text>
      <Text>{t("app.educationalNotice")}</Text>
      <Text>{t("voice.notAvailableMobileRecording")}</Text>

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
        onSubmitEditing={() => submit()}
        style={styles.input}
      />
      {question.trim() === "" ? (
        <Text style={styles.hint}>{t("assistant.typeQuestionFirst")}</Text>
      ) : null}
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("assistant.askButton")}
        accessibilityState={{ disabled: asking || question.trim() === "" }}
        onPress={() => submit()}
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
        <ErrorWithRetry message={askError} onRetry={() => submit()} retryDisabled={asking} />
      ) : null}

      {transcript !== null ? (
        <View>
          <Text accessibilityRole="header" style={styles.sectionHeading}>
            {t("voice.transcriptHeading")}
          </Text>
          <Text style={styles.hint}>{t("voice.transcriptEditHint")}</Text>
          <TextInput
            accessibilityLabel={t("voice.transcriptHeading")}
            value={transcript}
            onChangeText={setTranscript}
            autoComplete="off"
            autoCapitalize="sentences"
            style={styles.input}
          />
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t("voice.askEditedTranscript")}
            accessibilityState={{ disabled: asking || transcript.trim() === "" }}
            onPress={() => submit(transcript)}
            disabled={asking || transcript.trim() === ""}
            style={({ pressed }: { pressed: boolean }) => [
              styles.button,
              pressed ? styles.buttonPressed : null,
              asking || transcript.trim() === "" ? styles.buttonDisabled : null,
            ]}
          >
            <View style={styles.buttonContent}>
              <Icon name="document" />
              <Text style={styles.buttonText}>{t("voice.askEditedTranscript")}</Text>
            </View>
          </Pressable>
        </View>
      ) : null}

      {answer !== null ? (
        <View>
          <ExplainPanel explanation={answer.answer} />
          {answer.speak_text ? (
            <View>
              <Text accessibilityRole="header" style={styles.sectionHeading}>
                {t("voice.speakTextHeading")}
              </Text>
              <Text>{plainBackendText(answer.speak_text, plainTextLabels(t))}</Text>
            </View>
          ) : null}
          {answer.audio_base64 || answer.speak_text ? (
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={t("voice.notAvailableSpeech")}
              accessibilityState={{ disabled: true }}
              onPress={() => undefined}
              disabled
              style={[styles.button, styles.buttonDisabled]}
            >
              <View style={styles.buttonContent}>
                <Icon name="play" />
                <Text style={styles.buttonText}>{t("voice.notAvailableSpeech")}</Text>
              </View>
            </Pressable>
          ) : (
            <Text>{t("voice.notAvailableAudio")}</Text>
          )}
        </View>
      ) : null}
    </View>
  );
}
