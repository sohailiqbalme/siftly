import { StyleSheet, View } from "react-native";
import { useTranslation } from "react-i18next";
import { ScreenTitle } from "../../components/ScreenTitle";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";

type Lesson = { id: string; title: string; aim: string };

/**
 * Learn path (mirroring web): the 14 lessons from the shared i18n
 * catalogue, title and aim in order. Lesson bodies, check-yourself
 * questions and device progress are phase two on mobile — the web
 * carries them today; nothing here invents lesson content.
 */
export function LearnScreen() {
  const { palette, fonts } = useTheme();
  const { t } = useTranslation();
  const lessons = t("learn.lessons", { returnObjects: true }) as unknown as Lesson[];
  const styles = StyleSheet.create({
    aim: { color: palette.textMuted, fontSize: 14, marginTop: 4 },
    card: {
      backgroundColor: palette.panel,
      borderColor: palette.border,
      borderRadius: 16,
      borderWidth: 1,
      marginTop: 12,
      padding: 16,
    },
    lessonNumber: { color: palette.olive, fontFamily: fonts.mono, fontSize: 12 },
    pathHeading: { fontFamily: fonts.display, fontSize: 20, fontWeight: "bold", marginTop: 20 },
    title: { fontFamily: fonts.display, fontSize: 18, fontWeight: "bold", marginTop: 4 },
  });
  return (
    <View accessibilityLabel={t("learn.heading")}>
      <ScreenTitle title={t("learn.heading")} subtitle={t("learn.intro")} />
      <Text accessibilityRole="header" style={styles.pathHeading}>
        {t("learn.pathHeading")}
      </Text>
      {lessons.map((lesson, index) => (
        <View key={lesson.id} style={styles.card}>
          <Text style={styles.lessonNumber}>{t("learn.lessonNumber", { number: index + 1 })}</Text>
          <Text accessibilityRole="header" style={styles.title}>
            {lesson.title}
          </Text>
          <Text style={styles.aim}>{lesson.aim}</Text>
        </View>
      ))}
    </View>
  );
}
