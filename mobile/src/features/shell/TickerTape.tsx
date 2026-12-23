import { useEffect, useState } from "react";
import { Pressable, ScrollView, StyleSheet, View } from "react-native";
import { useTranslation } from "react-i18next";
import { fetchCandidateTickers, fetchMetrics, searchCompanies } from "../../api/apiClient";
import { ThemedText as Text } from "../../theme/ThemedText";
import { formatIsoDate } from "@siftly/shared";
import { formatMetricValue } from "../../components/formatFigure";
import { useTheme } from "../../theme/ThemeContext";
import { pressedStyle } from "../../components/pressedStyle";

interface TapeItem {
  ticker: string;
  metricLabel: string;
  value: string;
  periodEnd: string;
}

type TapeState =
  { kind: "loading" } | { kind: "ready"; items: TapeItem[] } | { kind: "unavailable" };

/** How many candidate companies the tape tries before failing closed. */
const MAX_CANDIDATES = 6;
const MAX_ITEMS = 6;

/**
 * Slim ticker tape under the header (v6 brief section 9), same honesty
 * as the web tape: raw prices are never displayed (free-provider
 * terms), so it never shows a price or a move. It shows real reported figures from the
 * backend — ticker, metric name, value, source named (SEC EDGAR) — via
 * the existing candidates, search and metrics endpoints. When no
 * reported figure can be loaded it fails closed with the Not-available
 * strip and a Retry that re-runs the real load.
 */
export function TickerTape() {
  const { palette, fonts } = useTheme();
  const { t, i18n } = useTranslation();
  const [state, setState] = useState<TapeState>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const tickers = await fetchCandidateTickers();
        const items: TapeItem[] = [];
        for (const ticker of tickers.slice(0, MAX_CANDIDATES)) {
          if (items.length >= MAX_ITEMS) break;
          try {
            const { companies: found } = await searchCompanies(ticker);
            const company = found[0];
            if (!company) continue;
            const metrics = await fetchMetrics(company.company_id);
            const valued = metrics.find(
              (metric) => metric.status === "computed" && Boolean(metric.value),
            );
            const formatted = valued
              ? formatMetricValue({
                  metricId: valued.metric_id,
                  value: valued.value,
                  unit: valued.unit,
                  language: i18n.language,
                  scaleWord: (scale) => t(`figures.currencyScale.${scale}`),
                })
              : null;
            if (valued && formatted) {
              items.push({
                ticker,
                metricLabel: valued.name,
                value: formatted,
                periodEnd: valued.period_end,
              });
            }
          } catch {
            // This candidate has no readable report: try the next one.
            continue;
          }
        }
        if (!active) return;
        setState(items.length > 0 ? { kind: "ready", items } : { kind: "unavailable" });
      } catch {
        if (active) setState({ kind: "unavailable" });
      }
    })();
    return () => {
      active = false;
    };
    // t only localises labels for the same backend reads.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [attempt, i18n.language]);

  const styles = StyleSheet.create({
    item: { color: palette.sidebarText, fontFamily: fonts.mono, fontSize: 13 },
    note: { color: palette.sidebarMuted, fontSize: 13 },
    retry: { justifyContent: "center", minHeight: 44, paddingHorizontal: 8 },
    retryText: { color: palette.gold, fontSize: 13, fontWeight: "700" },
    row: { alignItems: "center", flexDirection: "row", gap: 18, paddingHorizontal: 16 },
    strip: { backgroundColor: palette.sidebarTo, minHeight: 32 },
    ticker: { color: palette.gold, fontFamily: fonts.mono, fontSize: 13, fontWeight: "700" },
  });

  return (
    <View accessibilityLabel={t("tape.label")} style={styles.strip}>
      {state.kind === "ready" ? (
        <ScrollView horizontal>
          <View style={styles.row}>
            {state.items.map((item) => (
              <Text key={item.ticker} style={styles.item}>
                <Text style={styles.ticker}>{item.ticker}</Text> {item.metricLabel} {item.value} ·{" "}
                {formatIsoDate(item.periodEnd, i18n.language)} · SEC EDGAR
              </Text>
            ))}
            <Text style={styles.note}>{t("tape.priceNotAvailable")}</Text>
          </View>
        </ScrollView>
      ) : state.kind === "loading" ? (
        <View style={styles.row}>
          <Text accessibilityLiveRegion="polite" style={styles.note}>
            {t("common.loading")}
          </Text>
        </View>
      ) : (
        <View style={styles.row}>
          <Text style={styles.note}>{t("tape.notAvailable")}</Text>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t("tape.retry")}
            onPress={() => {
              setState({ kind: "loading" });
              setAttempt((count) => count + 1);
            }}
            style={({ pressed }: { pressed: boolean }) => [styles.retry, pressedStyle(pressed)]}
          >
            <Text style={styles.retryText}>{t("common.retry")}</Text>
          </Pressable>
        </View>
      )}
    </View>
  );
}
