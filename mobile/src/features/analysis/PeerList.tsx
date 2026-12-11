import { StyleSheet, View } from "react-native";
import { ThemedText as Text } from "../../theme/ThemedText";
import { useTheme } from "../../theme/ThemeContext";
import type { ThemeFonts } from "../../theme/ThemeContext";
import type { ThemePalette } from "../../theme/tokens";
import { useTranslation } from "react-i18next";
import type { PeerComparison } from "../../api/apiClient";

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
  const { t } = useTranslation();
  if (!comparison.comparisons || comparison.comparisons.length === 0) {
    return <Text>{t("analysis.noPeers")}</Text>;
  }
  return (
    <View>
      {comparison.comparisons.map((peer) => (
        <View key={peer.metric_id} style={styles.row}>
          <Text>
            {peer.name} — {t(PEER_STATUS_KEYS[peer.status] ?? "")}
            {peer.target_position ? ` — ${t(POSITION_KEYS[peer.target_position] ?? "")}` : ""}
            {peer.reason ? ` — ${peer.reason}` : ""}
          </Text>
          <Text>
            {t("analysis.peerMedian")}: {peer.peer_median ?? "—"} — {t("analysis.peerMin")}:{" "}
            {peer.peer_min ?? "—"} — {t("analysis.peerMax")}: {peer.peer_max ?? "—"}
          </Text>
        </View>
      ))}
    </View>
  );
}
