import { useState } from "react";
import { Pressable, StyleSheet, TextInput, View } from "react-native";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";
import type { ThemeFonts } from "../../theme/ThemeContext";
import type { ThemePalette } from "../../theme/tokens";
import { useTranslation } from "react-i18next";
import { Icon } from "../../components/Icon";
import {
  ApiError,
  askQuestion,
  fetchHistoryEntry,
  type AssistantAnswer,
  type Company,
} from "../../api/apiClient";
import { ExplainPanel } from "../analysis/ExplainPanel";
import { plainBackendText, plainTextLabels } from "../../components/formatFigure";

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
      paddingHorizontal: 12,
      paddingVertical: 8,
    },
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
  const [askError, setAskError] = useState<ApiError | null>(null);
  const [asking, setAsking] = useState(false);

  const submit = () => {
    const text = question.trim();
    if (text === "" || asking) return;
    setAsking(true);
    setAskError(null);
    setAnswer(null);
    setTranscript(null);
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
          () => undefined,
        );
      },
      (err: unknown) => {
        if (err instanceof ApiError) setAskError(err);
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
        style={styles.backButton}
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
        style={styles.input}
      />
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("assistant.askButton")}
        accessibilityState={{ disabled: asking }}
        onPress={submit}
        disabled={asking}
        style={({ pressed }: { pressed: boolean }) => [
          styles.button,
          pressed ? styles.buttonPressed : null,
          asking ? styles.buttonDisabled : null,
        ]}
      >
        <View style={styles.buttonContent}>
          <Icon name="document" />
          <Text style={styles.buttonText}>{t("assistant.askButton")}</Text>
        </View>
      </Pressable>

      {asking ? <Text accessibilityLiveRegion="polite">{t("assistant.loading")}</Text> : null}
      {askError ? (
        <Text accessibilityLiveRegion="assertive" style={styles.error}>
          {askError.localizedMessage(i18n.language)}
        </Text>
      ) : null}

      {transcript !== null ? (
        <View>
          <Text accessibilityRole="header" style={styles.sectionHeading}>
            {t("assistant.questionLabel")}
          </Text>
          <Text>{transcript}</Text>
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
