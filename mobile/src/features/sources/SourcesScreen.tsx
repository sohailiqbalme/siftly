import { StyleSheet, View } from "react-native";
import { useTranslation } from "react-i18next";
import { ScreenTitle } from "../../components/ScreenTitle";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";

type SourceCard = {
  name: string;
  provides: string;
  freshness: string;
  does: string;
  neverDoes: string;
};

/**
 * Sources (mirroring web): the same truthful source cards from shared
 * i18n — licence basis and limits stated, planned sources named as
 * planned (licensed price provider B2; macro BLS / BEA / Treasury),
 * plus the adapter explainer. Nothing here claims a live source that
 * is not connected.
 */
export function SourcesScreen() {
  const { palette, fonts } = useTheme();
  const { t } = useTranslation();
  const cards = t("sources.cards", { returnObjects: true }) as unknown as SourceCard[];
  const neverList = t("sources.neverList", { returnObjects: true }) as unknown as string[];
  const styles = StyleSheet.create({
    body: { fontSize: 14, marginTop: 6 },
    card: {
      backgroundColor: palette.panel,
      borderColor: palette.border,
      borderRadius: 16,
      borderWidth: 1,
      marginTop: 12,
      padding: 16,
    },
    muted: { color: palette.textMuted, fontSize: 14, marginTop: 6 },
    name: { fontFamily: fonts.display, fontSize: 18, fontWeight: "bold" },
    sectionHeading: { fontFamily: fonts.display, fontSize: 20, fontWeight: "bold", marginTop: 20 },
  });
  return (
    <View accessibilityLabel={t("sources.heading")}>
      <ScreenTitle title={t("sources.heading")} subtitle={t("sources.subheading")} />
      {cards.map((card) => (
        <View key={card.name} style={styles.card}>
          <Text accessibilityRole="header" style={styles.name}>
            {card.name}
          </Text>
          <Text style={styles.body}>{card.provides}</Text>
          <Text style={styles.muted}>{card.freshness}</Text>
          <Text style={styles.body}>{card.does}</Text>
          <Text style={styles.muted}>{card.neverDoes}</Text>
        </View>
      ))}
      <Text accessibilityRole="header" style={styles.sectionHeading}>
        {t("sources.adapterHeading")}
      </Text>
      <Text style={styles.body}>{t("sources.adapterBody")}</Text>
      <Text style={styles.body}>{t("sources.adapterCurrency")}</Text>
      <Text accessibilityRole="header" style={styles.sectionHeading}>
        {t("sources.neverHeading")}
      </Text>
      {neverList.map((item) => (
        <Text key={item} style={styles.body}>
          • {item}
        </Text>
      ))}
    </View>
  );
}
