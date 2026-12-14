import { Pressable, StyleSheet, View } from "react-native";
import { useTranslation } from "react-i18next";
import { normalizeLanguage } from "@siftly/i18n";
import { ScreenTitle } from "../../components/ScreenTitle";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";
import { pressedStyle } from "../../components/pressedStyle";

/**
 * Settings (mirroring web preferences): theme light/dark, language
 * EN/Urdu, and the account entry with sign out. The theme choice is
 * session-only for now (no storage dependency bundled; never device
 * storage for tokens). Profile editing, watchlist and delete-account
 * stay web-only until their mobile screens are built (phase two).
 */
export function SettingsScreen({
  signedIn,
  signingOut,
  onSwitchLanguage,
  onOpenAccount,
  onSignOut,
}: {
  signedIn: boolean;
  signingOut: boolean;
  onSwitchLanguage: () => void;
  onOpenAccount: () => void;
  onSignOut: () => void;
}) {
  const { mode, palette, fonts, setMode } = useTheme();
  const { t, i18n } = useTranslation();
  const language = normalizeLanguage(i18n.language);
  const styles = StyleSheet.create({
    button: {
      alignItems: "center",
      backgroundColor: palette.softFill,
      borderColor: palette.olive,
      borderRadius: 999,
      borderWidth: 1,
      justifyContent: "center",
      marginTop: 10,
      minHeight: 44,
      paddingHorizontal: 20,
    },
    buttonDisabled: { backgroundColor: palette.beige, borderColor: palette.sage },
    buttonSelected: { backgroundColor: palette.accentButtonBg },
    buttonText: { fontSize: 16, fontWeight: "600" },
    buttonTextSelected: { color: palette.accentButtonText },
    heading: { fontFamily: fonts.display, fontSize: 20, fontWeight: "bold", marginTop: 20 },
    label: { color: palette.textMuted, fontSize: 14, marginTop: 12 },
  });
  const choice = (label: string, selected: boolean, onPress: () => void, disabled = false) => (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ selected, disabled }}
      onPress={onPress}
      disabled={disabled}
      style={({ pressed }: { pressed: boolean }) => [
        styles.button,
        selected ? styles.buttonSelected : null,
        disabled ? styles.buttonDisabled : null,
        pressedStyle(pressed),
      ]}
    >
      <Text style={[styles.buttonText, selected ? styles.buttonTextSelected : null]}>{label}</Text>
    </Pressable>
  );
  return (
    <View accessibilityLabel={t("settings.heading")}>
      <ScreenTitle title={t("settings.heading")} />
      <Text accessibilityRole="header" style={styles.heading}>
        {t("settings.preferencesHeading")}
      </Text>
      <Text style={styles.label}>{t("settings.theme")}</Text>
      {choice(t("settings.themeLight"), mode === "light", () => setMode("light"))}
      {choice(t("settings.themeDark"), mode === "dark", () => setMode("dark"))}
      <Text style={styles.label}>{t("settings.language")}</Text>
      {choice(t("auth.languageEn"), language === "en", () => {
        if (language !== "en") onSwitchLanguage();
      })}
      {choice(t("auth.languageUr"), language === "ur", () => {
        if (language !== "ur") onSwitchLanguage();
      })}
      <Text accessibilityRole="header" style={styles.heading}>
        {t("settings.profileHeading")}
      </Text>
      {choice(t("nav.account"), false, onOpenAccount)}
      {signedIn
        ? choice(
            signingOut ? t("auth.pleaseWait") : t("settings.signOut"),
            false,
            onSignOut,
            signingOut,
          )
        : null}
    </View>
  );
}
