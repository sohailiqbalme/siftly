import { StyleSheet, View } from "react-native";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";
import type { ThemeFonts } from "../../theme/ThemeContext";
import type { ThemePalette } from "../../theme/tokens";
import { useTranslation } from "react-i18next";
import type { PeerComparison } from "../../api/apiClient";
import { FigureMeaning, usePlainMetricName } from "../../components/FigureMeaning";
import {
  formatMetricValue,
  plainBackendText,
  plainTextLabels,
} from "../../components/formatFigure";

const POSITION_KEYS: Record<string, string> = {
  above_median: "analysis.positionAbove",
  below_median: "analysis.positionBelow",
  at_median: "analysis.positionAt",
  not_comparable: "analysis.positionNotComparable",
};

const PEER_STATUS_KEYS: Record<string, string> = {
  comparable: "analysis.peerStatusComparable",
  insufficient_peers: "analysis.peerStatusInsufficientPeers",
  not_comparable: "analysis.peerStatusNotComparable",
};

function makeStyles(palette: ThemePalette, fonts: ThemeFonts) {
  return StyleSheet.create({
    row: {
      backgroundColor: palette.panel,
      borderColor: palette.border,
      borderRadius: 12,
      borderWidth: 1,
      fontFamily: fonts.body,
      marginTop: 8,
      padding: 12,
    },
  });
}

/** Peer-comparison list (median and range only, never a ranking) shared by
 * the analysis dashboard and the report view. */
export function PeerList({ comparison }: { comparison: PeerComparison }) {
  const { palette, fonts } = useTheme();
  const styles = makeStyles(palette, fonts);
  const { t, i18n } = useTranslation();
  const plainName = usePlainMetricName();
  if (!comparison.comparisons || comparison.comparisons.length === 0) {
    return <Text>{t("analysis.noPeers")}</Text>;
  }
  return (
    <View>
      {comparison.comparisons.map((peer) => {
        const peerFigure = (value: string | null | undefined) =>
          formatMetricValue({
            metricId: peer.metric_id,
            value,
            language: i18n.language,
            scoreOf: (score, max) => t("figures.scoreOf", { value: score, max }),
            scaleWord: (scale) => t(`figures.currencyScale.${scale}`),
          }) ?? "—";
        return (
          <View key={peer.metric_id} style={styles.row}>
            <Text>
              {plainName(peer.metric_id, peer.name)}
              {PEER_STATUS_KEYS[peer.status]
                ? ` — ${t(PEER_STATUS_KEYS[peer.status] as string)}`
                : ""}
              {peer.target_position && POSITION_KEYS[peer.target_position]
                ? ` — ${t(POSITION_KEYS[peer.target_position] as string)}`
                : ""}
              {peer.reason ? ` — ${plainBackendText(peer.reason, plainTextLabels(t))}` : ""}
            </Text>
            <FigureMeaning metricId={peer.metric_id} />
            <Text>
              {t("figures.medianRange", {
                median: peerFigure(peer.peer_median),
                min: peerFigure(peer.peer_min),
                max: peerFigure(peer.peer_max),
              })}
            </Text>
            <Text>
              {t("peers.eligibleCount", {
                eligible: peer.eligible_peer_count ?? 0,
                excluded: peer.excluded_peer_count ?? 0,
                minimum: peer.min_peers ?? 0,
              })}
            </Text>
            {peer.driver_note ? <Text>{peer.driver_note}</Text> : null}
            {peer.normalization ? (
              <Text>
                {t("peers.normalization")}: {peer.normalization}
              </Text>
            ) : null}
            {(peer.peer_values ?? []).map((peerValue) => (
              <Text key={peerValue.company_id}>
                {peerValue.ticker}: {peerFigure(peerValue.value)} — {peerValue.status}
                {peerValue.reason ? ` — ${peerValue.reason}` : ""}
              </Text>
            ))}
          </View>
        );
      })}
    </View>
  );
}
