import { StyleSheet, View } from "react-native";
import { useTranslation } from "react-i18next";
import { ScreenTitle } from "../../components/ScreenTitle";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";

export type LegalKind = "privacy" | "terms" | "disclosures";

type LegalSection = { heading: string; body: string };

/**
 * Legal pages (mirroring web): the full privacy / terms / disclosures
 * text from shared i18n, describing actual behaviour today. The drafts
 * still need team/supervisor review before any public launch (T14
 * note); the page carries the same plain last-updated date as the web.
 */
export function LegalScreen({ kind }: { kind: LegalKind }) {
  const { palette, fonts } = useTheme();
  const { t } = useTranslation();
  const sections = t(`legal.${kind}.sections`, {
    returnObjects: true,
  }) as unknown as LegalSection[];
  const styles = StyleSheet.create({
    body: { fontSize: 15, marginTop: 6 },
    heading: { fontFamily: fonts.display, fontSize: 18, fontWeight: "bold", marginTop: 18 },
    updated: { color: palette.textMuted, fontSize: 13, marginTop: 12 },
  });
  return (
    <View accessibilityLabel={t(`legal.${kind}.title`)}>
      <ScreenTitle title={t(`legal.${kind}.title`)} subtitle={t(`legal.${kind}.intro`)} />
      <Text style={styles.updated}>{t("legal.lastUpdated", { date: t("legal.updatedDate") })}</Text>
      {sections.map((section) => (
        <View key={section.heading}>
          <Text accessibilityRole="header" style={styles.heading}>
            {section.heading}
          </Text>
          <Text style={styles.body}>{section.body}</Text>
        </View>
      ))}
    </View>
  );
}
