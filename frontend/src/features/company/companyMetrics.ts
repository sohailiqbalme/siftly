import type { ComputedMetric, PeerMetric, RiskFindingItem } from "../../api/types";

/** Metric ids already compared against peers (median present), so the
 * overview fundamentals list does not repeat them. */
export function comparedPeerMetricIds(peers: PeerMetric[]): Set<string> {
  return new Set(
    peers
      .filter((peer) => peer.peers.length > 0 && peer.median !== null)
      .map((peer) => peer.metric),
  );
}

/**
 * One representative row per metric, preferring a computed row and
 * then the latest period, so multi-year filings stay scannable.
 * Metrics in `excludeIds` are left out entirely.
 */
export function latestMetricPerId(
  metrics: ComputedMetric[],
  excludeIds: ReadonlySet<string> = new Set(),
): ComputedMetric[] {
  const latestByMetric = new Map<string, ComputedMetric>();
  for (const metric of metrics) {
    if (excludeIds.has(metric.metricId)) continue;
    const prev = latestByMetric.get(metric.metricId);
    if (!prev) {
      latestByMetric.set(metric.metricId, metric);
      continue;
    }
    const prevComputed = prev.status === "computed";
    const nextComputed = metric.status === "computed";
    if (
      (nextComputed && !prevComputed) ||
      (nextComputed === prevComputed && metric.periodEnd > prev.periodEnd)
    ) {
      latestByMetric.set(metric.metricId, metric);
    }
  }
  return Array.from(latestByMetric.values());
}

/** Every metric row, newest period first. */
export function metricsByPeriodDesc(metrics: ComputedMetric[]): ComputedMetric[] {
  return [...metrics].sort((a, b) => b.periodEnd.localeCompare(a.periodEnd));
}

export interface FilingReference {
  source: string;
  filingOrField: string;
  periodEnd: string;
}

/** The filing/field references the stored report's own evidence
 * records carry — no filings-list endpoint exists yet. */
export function filingReferences(
  metrics: ComputedMetric[],
  riskFindings: RiskFindingItem[],
): FilingReference[] {
  return [
    ...new Map(
      [...metrics, ...riskFindings]
        .filter((item) => item.evidence.filingOrField !== "")
        .map((item) => [
          `${item.evidence.source}|${item.evidence.filingOrField}|${item.periodEnd}`,
          {
            source: item.evidence.source,
            filingOrField: item.evidence.filingOrField,
            periodEnd: item.periodEnd,
          },
        ]),
    ).values(),
  ];
}
