import { Pressable, StyleSheet, View } from "react-native";
import { useTranslation } from "react-i18next";
import { NotAvailableCard } from "../../components/NotAvailableCard";
import { ScreenTitle } from "../../components/ScreenTitle";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";

/** Saved analyses (mirroring web): the backend does not store saved
 * snapshots yet (decision D67), so this fails closed naming that, with
 * the way back to browsing companies. No fake list, no offline copy. */
export function SavedScreen({ onBrowseCompanies }: { onBrowseCompanies: () => void }) {
  const { palette } = useTheme();
  const { t } = useTranslation();
  const styles = StyleSheet.create({
    button: {
      alignItems: "center",
      backgroundColor: palette.accentButtonBg,
      borderRadius: 999,
      justifyContent: "center",
      marginTop: 16,
      minHeight: 44,
      paddingHorizontal: 20,
    },
    buttonText: { color: palette.accentButtonText, fontSize: 16, fontWeight: "600" },
    empty: { color: palette.textMuted, fontSize: 15, marginTop: 12 },
  });
  return (
    <View accessibilityLabel={t("saved.heading")}>
      <ScreenTitle title={t("saved.heading")} subtitle={t("saved.subheading")} />
      <Text style={styles.empty}>{t("saved.empty")}</Text>
      <NotAvailableCard heading={t("saved.heading")} note={t("notAvailable.saved")} />
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("saved.browseCompanies")}
        onPress={onBrowseCompanies}
        style={styles.button}
      >
        <Text style={styles.buttonText}>{t("saved.browseCompanies")}</Text>
      </Pressable>
    </View>
  );
}
