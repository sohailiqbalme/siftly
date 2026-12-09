import { StyleSheet, Text, View } from "react-native";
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

const styles = StyleSheet.create({
  row: { marginTop: 8 },
});

/** Peer-comparison list (median and range only, never a ranking) shared by
 * the analysis dashboard and the report view. */
export function PeerList({ comparison }: { comparison: PeerComparison }) {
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
