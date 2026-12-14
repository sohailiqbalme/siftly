import { useEffect, useState } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { useTranslation } from "react-i18next";
import { fetchMacro } from "../../api/apiClient";
import { loadErrorMessage } from "../../api/loadErrorMessage";
import { pressedStyle } from "../../components/pressedStyle";
import type { MacroData } from "../../api/apiClient";
import { formatIsoDate } from "@siftly/shared";
import { NotAvailableCard } from "../../components/NotAvailableCard";
import { formatMacroValue } from "../../components/formatFigure";
import { ScreenTitle } from "../../components/ScreenTitle";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";

/**
 * Market (v6 brief section 9, mirroring web section 8.1): the same
 * eight sections in the same order. Macro is real on mobile too:
 * fetchMacro() reads BLS / BEA / Treasury numbers with translated
 * units and reason codes, source/period/observed/retrieved dates and
 * attribution. Every other section has no connected source (the free
 * end-of-day price providers supply no index/sector feed) and fails
 * closed naming its missing source. No figure is invented here.
 */

const KNOWN_INDICATOR_IDS = new Set([
  "treasury_2y",
  "treasury_10y",
  "treasury_10y_2y_spread",
  "cpi_yoy",
  "core_cpi_yoy",
  "unemployment_rate",
  "real_gdp_growth",
  "pce_yoy",
  "core_pce_yoy",
]);

const KNOWN_UNIT_IDS = new Set(["percent", "percentage_points", "percent_annual_rate"]);

export function MarketScreen() {
  const { palette, fonts } = useTheme();
  const { t, i18n } = useTranslation();
  const [macro, setMacro] = useState<MacroData | null>(null);
  const [macroError, setMacroError] = useState("");
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const loaded = await fetchMacro();
        if (active) {
          setMacro(loaded);
          setMacroError("");
        }
      } catch (err) {
        if (active) {
          setMacro(null);
          setMacroError(loadErrorMessage(err, i18n.language, t("auth.genericError")));
        }
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
    // t/i18n.language only localise error text.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [attempt]);

  const styles = StyleSheet.create({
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
    card: {
      backgroundColor: palette.panel,
      borderColor: palette.border,
      borderRadius: 16,
      borderWidth: 1,
      marginTop: 12,
      padding: 16,
    },
    heading: { fontFamily: fonts.display, fontSize: 18, fontWeight: "bold" },
    muted: { color: palette.textMuted, fontSize: 14, marginTop: 6 },
    row: { fontSize: 15, marginTop: 10 },
  });

  const indicatorLabel = (id: string) =>
    KNOWN_INDICATOR_IDS.has(id) ? t(`market.macro.${id}`) : t("market.macroUnknownIndicator");
  const unitLabel = (unit: string) => {
    const normalized =
      unit === "%" ? "percent" : unit === "pp" ? "percentage_points" : unit.trim().toLowerCase();
    return KNOWN_UNIT_IDS.has(normalized)
      ? t(`market.macroUnits.${normalized}`)
      : t("market.macroUnits.unknown");
  };
  const reasonLabel = (code: string) =>
    t(`market.macroReasons.${code}`, { defaultValue: t("market.macroReasons.unknown") });

  const before = [
    { heading: t("market.indexHeading"), note: t("notAvailable.indexCards") },
    { heading: t("market.sectorMovesHeading"), note: t("notAvailable.sectorMoves") },
    { heading: t("market.breadthHeading"), note: t("notAvailable.breadth") },
    { heading: t("market.riskMeterHeading"), note: t("notAvailable.riskMeter") },
  ];
  const after = [
    { heading: t("market.earningsHeading"), note: t("notAvailable.earnings") },
    { heading: t("market.deskWireHeading"), note: t("notAvailable.deskWire") },
    { heading: t("market.watchlistHeading"), note: t("notAvailable.watchlist") },
  ];

  return (
    <View accessibilityLabel={t("nav.market")}>
      <ScreenTitle title={t("market.heading")} subtitle={t("market.subheading")} />
      {before.map((section) => (
        <NotAvailableCard key={section.heading} heading={section.heading} note={section.note} />
      ))}
      <View style={styles.card}>
        <Text accessibilityRole="header" style={styles.heading}>
          {t("market.macroHeading")}
        </Text>
        {loading ? (
          <Text accessibilityLiveRegion="polite" style={styles.muted}>
            {t("common.loading")}
          </Text>
        ) : macroError !== "" || macro === null ? (
          <>
            <Text accessibilityLiveRegion="assertive" style={styles.muted}>
              {macroError || t("notAvailable.macro")}
            </Text>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={t("common.retry")}
              onPress={() => {
                setLoading(true);
                setMacroError("");
                setAttempt((count) => count + 1);
              }}
              style={({ pressed }: { pressed: boolean }) => [styles.button, pressedStyle(pressed)]}
            >
              <Text style={styles.buttonText}>{t("common.retry")}</Text>
            </Pressable>
          </>
        ) : (
          <>
            {macro.indicators.length === 0 && macro.unavailable.length === 0 ? (
              <Text style={styles.muted}>{t("market.macroEmpty")}</Text>
            ) : null}
            {macro.indicators.map((indicator) => {
              const formatted = formatMacroValue(indicator.value, indicator.unit, i18n.language);
              return (
                <View key={indicator.id}>
                  <Text style={styles.row}>
                    {indicatorLabel(indicator.id)}
                    {indicator.derived ? ` · ${t("market.macroDerived")}` : ""}:{" "}
                    {formatted
                      ? `${formatted.text}${formatted.appendUnit ? ` ${unitLabel(indicator.unit)}` : ""}`
                      : t("analysis.notAvailable")}
                  </Text>
                  {KNOWN_INDICATOR_IDS.has(indicator.id) ? (
                    <Text style={styles.muted}>
                      {t(`figures.macro.${indicator.id}.meaning`)} {t("figures.howToRead")}:{" "}
                      {t(`figures.macro.${indicator.id}.read`)}
                    </Text>
                  ) : null}
                  <Text style={styles.muted}>
                    {[
                      indicator.source,
                      /^\d{4}-\d{2}-\d{2}$/.test(indicator.period)
                        ? formatIsoDate(indicator.period, i18n.language)
                        : indicator.period,
                      indicator.observedOn
                        ? t("market.macroObserved", {
                            date: formatIsoDate(indicator.observedOn, i18n.language),
                          })
                        : "",
                      indicator.retrievedAt
                        ? t("market.macroRetrieved", {
                            date: formatIsoDate(indicator.retrievedAt, i18n.language),
                          })
                        : "",
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                  </Text>
                </View>
              );
            })}
            {macro.unavailable.map((item) => (
              <Text key={item.id} style={styles.muted}>
                {t("market.macroUnavailable", {
                  label: indicatorLabel(item.id),
                  source: item.source,
                  reason: reasonLabel(item.reasonCode),
                })}
              </Text>
            ))}
          </>
        )}
        <Text style={styles.muted}>{t("market.macroAttribution")}</Text>
      </View>
      {after.map((section) => (
        <NotAvailableCard key={section.heading} heading={section.heading} note={section.note} />
      ))}
    </View>
  );
}
