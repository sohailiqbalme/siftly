import { Pressable, StyleSheet, View } from "react-native";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";
import type { ThemeFonts } from "../../theme/ThemeContext";
import type { ThemePalette } from "../../theme/tokens";
import { useTranslation } from "react-i18next";
import { Icon } from "../../components/Icon";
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
    buttonText: { fontSize: 16, fontWeight: "600" },
    buttonContent: { alignItems: "center", flexDirection: "row", gap: 8 },
    heading: { fontFamily: fonts.display, fontSize: 20, fontWeight: "bold" },
    sectionHeading: { fontFamily: fonts.display, fontSize: 18, fontWeight: "bold", marginTop: 16 },
  });
}

/** Public cover page (FR-20): what it does, how it works, limits and the
 * educational notice. Deep analysis stays behind login. */
export function CoverPage({ onGoToLogin }: { onGoToLogin: () => void }) {
  const { palette, fonts } = useTheme();
  const styles = makeStyles(palette, fonts);
  const { t } = useTranslation();
  const steps = t("cover.howSteps", { returnObjects: true }) as unknown as string[];
  return (
    <View accessibilityLabel={t("cover.heading")}>
      <Text accessibilityRole="header" style={styles.heading}>
        {t("app.title")}
      </Text>
      <Text>{t("app.subtitle")}</Text>

      <Text accessibilityRole="header" style={styles.sectionHeading}>
        {t("cover.whatHeading")}
      </Text>
      <Text>{t("cover.whatText")}</Text>

      <Text accessibilityRole="header" style={styles.sectionHeading}>
        {t("cover.howHeading")}
      </Text>
      {steps.map((step) => (
        <Text key={step}>• {step}</Text>
      ))}

      <Text accessibilityRole="header" style={styles.sectionHeading}>
        {t("cover.limitsHeading")}
      </Text>
      <Text>{t("cover.limitsText")}</Text>
      <Text>{t("app.educationalNotice")}</Text>

      <Text accessibilityRole="header" style={styles.sectionHeading}>
        {t("cover.loginHeading")}
      </Text>
      <Text>{t("cover.loginText")}</Text>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("auth.signIn")}
        onPress={onGoToLogin}
        style={({ pressed }: { pressed: boolean }) => [styles.button, pressedStyle(pressed)]}
      >
        <View style={styles.buttonContent}>
          <Icon name="user" />
          <Text style={styles.buttonText}>{t("auth.signIn")}</Text>
        </View>
      </Pressable>
    </View>
  );
}
