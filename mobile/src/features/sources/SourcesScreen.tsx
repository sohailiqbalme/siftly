import { useEffect, useState } from "react";
import { StyleSheet, View } from "react-native";
import { fetchHealth } from "../../api/apiClient";
import { sourceConfigFromHealth, sourceStatusFor } from "../../api/sourceStatus";
import type { SourceConfigValue, SourceStatus } from "../../api/sourceStatus";
import { useTranslation } from "react-i18next";
import { ScreenTitle } from "../../components/ScreenTitle";
import { plainBackendText, plainTextLabels } from "../../components/formatFigure";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";

type SourceCard = {
  id: string;
  name: string;
  provides: string;
  freshness: string;
  does: string;
  neverDoes: string;
};

/**
 * Sources (mirroring web): the same truthful source cards from shared
 * i18n — licence basis and limits stated, honest status per card:
 * Live only when the backend health/config payload says the source is
 * configured (SEC EDGAR needs no key), "Partially live" for macro
 * while only the BEA key is missing, "Built — key needed" for other
 * key-dependent sources until then, Planned for unapproved ones.
 * Nothing here claims a live source that is not configured.
 */
export function SourcesScreen() {
  const { palette, fonts } = useTheme();
  const { t } = useTranslation();
  const cards = t("sources.cards", { returnObjects: true }) as unknown as SourceCard[];
  const [config, setConfig] = useState<ReadonlyMap<string, SourceConfigValue>>(new Map());
  useEffect(() => {
    let active = true;
    void fetchHealth().then(
      (health) => {
        if (active) setConfig(sourceConfigFromHealth(health));
      },
      () => undefined,
    );
    return () => {
      active = false;
    };
  }, []);
  const statusLabel = (status: SourceStatus) =>
    status === "live"
      ? t("sources.live")
      : status === "partial"
        ? t("sources.partial")
        : status === "builtKeyNeeded"
          ? t("sources.builtKeyNeeded")
          : t("sources.planned");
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
        <View key={card.id} style={styles.card}>
          <Text accessibilityRole="header" style={styles.name}>
            {card.name}
          </Text>
          <Text style={styles.muted}>{statusLabel(sourceStatusFor(card.id, config))}</Text>
          <Text style={styles.body}>{plainBackendText(card.provides, plainTextLabels(t))}</Text>
          <Text style={styles.muted}>{plainBackendText(card.freshness, plainTextLabels(t))}</Text>
          <Text style={styles.body}>{plainBackendText(card.does, plainTextLabels(t))}</Text>
          <Text style={styles.muted}>{plainBackendText(card.neverDoes, plainTextLabels(t))}</Text>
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
