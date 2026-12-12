import { describe, expect, it } from "vitest";
import type { ComputedMetric, PeerMetric, RiskFindingItem } from "../../api/types";
import {
  comparedPeerMetricIds,
  filingReferences,
  latestMetricPerId,
  metricsByPeriodDesc,
} from "./companyMetrics";

function metric(
  metricId: string,
  periodEnd: string,
  status: ComputedMetric["status"] = "computed",
  filingOrField = "10-K",
): ComputedMetric {
  return {
    metricId,
    name: metricId,
    periodEnd,
    status,
    value: status === "computed" ? 1 : null,
    unit: "ratio",
    reason: "",
    evidence: { source: "SEC EDGAR", filingOrField, formula: "", inputs: {} },
  };
}

describe("latestMetricPerId", () => {
  it("keeps the latest period per metric", () => {
    const rows = latestMetricPerId([
      metric("roe", "2024-12-31"),
      metric("roe", "2025-12-31"),
      metric("roa", "2025-12-31"),
    ]);
    expect(rows.map((row) => `${row.metricId}@${row.periodEnd}`)).toEqual([
      "roe@2025-12-31",
      "roa@2025-12-31",
    ]);
  });

  it("prefers a computed row over a newer non-computed row", () => {
    const rows = latestMetricPerId([
      metric("roe", "2024-12-31", "computed"),
      metric("roe", "2025-12-31", "insufficient_data"),
    ]);
    expect(rows).toHaveLength(1);
    expect(rows[0].periodEnd).toBe("2024-12-31");
  });

  it("excludes the given metric ids", () => {
    const rows = latestMetricPerId(
      [metric("roe", "2025-12-31"), metric("roa", "2025-12-31")],
      new Set(["roe"]),
    );
    expect(rows.map((row) => row.metricId)).toEqual(["roa"]);
  });
});

describe("metricsByPeriodDesc", () => {
  it("sorts newest period first without mutating the input", () => {
    const input = [metric("roe", "2023-12-31"), metric("roe", "2025-12-31")];
    expect(metricsByPeriodDesc(input).map((row) => row.periodEnd)).toEqual([
      "2025-12-31",
      "2023-12-31",
    ]);
    expect(input[0].periodEnd).toBe("2023-12-31");
  });
});

describe("comparedPeerMetricIds", () => {
  it("keeps only metrics with peers and a median", () => {
    const peers = [
      { metric: "roe", peers: [{ ticker: "AAA", value: 1 }], median: 1 },
      { metric: "roa", peers: [], median: 1 },
      { metric: "debt", peers: [{ ticker: "AAA", value: 1 }], median: null },
    ] as unknown as PeerMetric[];
    expect([...comparedPeerMetricIds(peers)]).toEqual(["roe"]);
  });
});

describe("filingReferences", () => {
  it("dedupes references and drops empty filing fields", () => {
    const finding = {
      findingId: "f1",
      ruleId: "r1",
      name: "Finding",
      periodEnd: "2025-12-31",
      label: "risk_finding",
      triggered: true,
      reason: "",
      affectedPeriods: [],
      evidence: { source: "SEC EDGAR", filingOrField: "10-K", formula: "", inputs: {} },
      thresholdDistances: [],
    } satisfies RiskFindingItem;
    const refs = filingReferences(
      [metric("roe", "2025-12-31"), metric("roa", "2025-12-31", "computed", "")],
      [finding],
    );
    expect(refs).toEqual([{ source: "SEC EDGAR", filingOrField: "10-K", periodEnd: "2025-12-31" }]);
  });
});
