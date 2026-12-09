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

/** Peer-comparison table (median and range only, never a ranking) shared by
 * the analysis dashboard and the report view. */
export function PeerTable({ comparison }: { comparison: PeerComparison }) {
  const { t } = useTranslation();
  if (!comparison.comparisons || comparison.comparisons.length === 0) {
    return <p>{t("analysis.noPeers")}</p>;
  }
  return (
    <div className="table-scroll">
      <table>
        <caption>{t("analysis.peersHeading")}</caption>
        <thead>
          <tr>
            <th scope="col">{t("analysis.metricsHeading")}</th>
            <th scope="col">{t("analysis.peersHeading")}</th>
            <th scope="col">{t("analysis.peerMedian")}</th>
            <th scope="col">{t("analysis.peerMin")}</th>
            <th scope="col">{t("analysis.peerMax")}</th>
          </tr>
        </thead>
        <tbody>
          {comparison.comparisons.map((peer) => (
            <tr key={peer.metric_id}>
              <td>{peer.name}</td>
              <td>
                {t(PEER_STATUS_KEYS[peer.status] ?? "")}
                {peer.target_position ? ` — ${t(POSITION_KEYS[peer.target_position] ?? "")}` : ""}
                {peer.reason ? ` — ${peer.reason}` : ""}
              </td>
              <td>{peer.peer_median ?? "—"}</td>
              <td>{peer.peer_min ?? "—"}</td>
              <td>{peer.peer_max ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
