import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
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

const styles = StyleSheet.create({
  backButton: {
    backgroundColor: "#dbeafe",
    borderColor: "#005fcc",
    borderRadius: 8,
    borderWidth: 1,
    marginBottom: 8,
    minHeight: 44,
    paddingHorizontal: 16,
    paddingVertical: 12,
  },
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
  heading: { fontSize: 20, fontWeight: "bold" },
  input: {
    borderColor: "#888888",
    borderRadius: 8,
    borderWidth: 1,
    marginTop: 4,
    minHeight: 44,
    paddingHorizontal: 12,
    paddingVertical: 8,
  },
  label: { fontSize: 16, fontWeight: "bold", marginTop: 8 },
  sectionHeading: { fontSize: 18, fontWeight: "bold", marginTop: 16 },
});

/** Voice on mobile (FR-18): a typed question with a spoken answer. Voice
 * recording needs a native recording library, which is not chosen for this
 * build — the record control says so instead of failing silently.
 * TODO(supervisor): choose the native audio library for recording and
 * playback on mobile. */
export function VoicePanel({ company, onBack }: { company: Company; onBack: () => void }) {
  const { t, i18n } = useTranslation();
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<AssistantAnswer | null>(null);
  const [transcript, setTranscript] = useState<string | null>(null);
  const [askError, setAskError] = useState<ApiError | null>(null);
  const [asking, setAsking] = useState(false);
  const [playError, setPlayError] = useState("");

  const submit = () => {
    const text = question.trim();
    if (text === "" || asking) return;
    setAsking(true);
    setAskError(null);
    setAnswer(null);
    setTranscript(null);
    setPlayError("");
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

  const playAnswer = () => {
    // No native audio playback in this build; the spoken text is shown above.
    setPlayError(t("voice.notAvailableSpeech"));
  };

  return (
    <View accessibilityLabel={t("voice.heading")}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("common.back")}
        onPress={onBack}
        style={styles.backButton}
      >
        <View>
          <Icon name="back" />
          <Text style={styles.buttonText}>{t("common.back")}</Text>
        </View>
      </Pressable>
      <Text style={styles.heading}>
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
        onPress={submit}
        disabled={asking}
        style={styles.button}
      >
        <View>
          <Icon name="search" />
          <Text style={styles.buttonText}>{t("assistant.askButton")}</Text>
        </View>
      </Pressable>

      {asking ? <Text>{t("assistant.loading")}</Text> : null}
      {askError ? <Text>{askError.localizedMessage(i18n.language)}</Text> : null}

      {transcript !== null ? (
        <View>
          <Text style={styles.sectionHeading}>{t("voice.transcriptHeading")}</Text>
          <Text>{transcript}</Text>
        </View>
      ) : null}

      {answer !== null ? (
        <View>
          <ExplainPanel explanation={answer.answer} />
          {answer.speak_text ? (
            <View>
              <Text style={styles.sectionHeading}>{t("voice.speakTextHeading")}</Text>
              <Text>{answer.speak_text}</Text>
            </View>
          ) : null}
          {answer.audio_base64 || answer.speak_text ? (
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={t("voice.playAnswer")}
              onPress={playAnswer}
              style={styles.button}
            >
              <View>
                <Icon name="play" />
                <Text style={styles.buttonText}>{t("voice.playAnswer")}</Text>
              </View>
            </Pressable>
          ) : (
            <Text>{t("voice.notAvailableAudio")}</Text>
          )}
          {playError ? <Text>{playError}</Text> : null}
        </View>
      ) : null}
    </View>
  );
}
