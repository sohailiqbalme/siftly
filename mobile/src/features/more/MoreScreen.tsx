import { Pressable, StyleSheet, View } from "react-native";
import { useTranslation } from "react-i18next";
import { Icon, type IconName } from "../../components/Icon";
import { ScreenTitle } from "../../components/ScreenTitle";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";

export type MoreDestination =
  | "saved"
  | "learn"
  | "docs"
  | "sources"
  | "settings"
  | "privacy"
  | "terms"
  | "disclosures"
  | "cover"
  | "account";

const ENTRIES: { destination: MoreDestination; icon: IconName; labelKey: string }[] = [
  { destination: "saved", icon: "document", labelKey: "nav.saved" },
  { destination: "learn", icon: "book", labelKey: "nav.learn" },
  { destination: "docs", icon: "book", labelKey: "nav.docs" },
  { destination: "sources", icon: "table", labelKey: "nav.sources" },
  { destination: "settings", icon: "user", labelKey: "nav.settings" },
  { destination: "privacy", icon: "document", labelKey: "nav.privacy" },
  { destination: "terms", icon: "document", labelKey: "nav.terms" },
  { destination: "disclosures", icon: "document", labelKey: "nav.disclosures" },
  { destination: "cover", icon: "home", labelKey: "nav.cover" },
  { destination: "account", icon: "user", labelKey: "nav.account" },
];

/** More tab (v6 brief section 9): Saved, Learn, Docs, Sources, Settings,
 * Legal and account entries, each at least 44px tall. Sign out lives in
 * Settings and on the account screen, as on the web. */
export function MoreScreen({ onOpen }: { onOpen: (destination: MoreDestination) => void }) {
  const { palette, fonts } = useTheme();
  const { t } = useTranslation();
  const styles = StyleSheet.create({
    entry: {
      alignItems: "center",
      backgroundColor: palette.panel,
      borderColor: palette.border,
      borderRadius: 12,
      borderWidth: 1,
      flexDirection: "row",
      gap: 12,
      marginTop: 10,
      minHeight: 52,
      paddingHorizontal: 16,
    },
    entryText: { fontFamily: fonts.body, fontSize: 16, fontWeight: "600" },
    notice: { color: palette.textMuted, fontSize: 13, marginTop: 20 },
  });
  return (
    <View accessibilityLabel={t("nav.more")}>
      <ScreenTitle title={t("nav.more")} subtitle={t("brand.tagline")} />
      {ENTRIES.map((entry) => (
        <Pressable
          key={entry.destination}
          accessibilityRole="button"
          accessibilityLabel={t(entry.labelKey)}
          onPress={() => onOpen(entry.destination)}
          style={({ pressed }: { pressed: boolean }) => [
            styles.entry,
            pressed ? { opacity: 0.7 } : null,
          ]}
        >
          <Icon name={entry.icon} color={palette.olive} />
          <Text style={styles.entryText}>{t(entry.labelKey)}</Text>
        </Pressable>
      ))}
      <Text style={styles.notice}>{t("app.educationalNotice")}</Text>
    </View>
  );
}
