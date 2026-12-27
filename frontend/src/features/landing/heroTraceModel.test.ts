import { describe, expect, test } from "vitest";
import { initI18n } from "@siftly/shared";
import type { PublicCompanyTrace } from "../../api/client";
import {
  authorizedSourceUrl,
  buildHeroTraceScene,
  buildInspectorDetail,
  formatStatementCell,
} from "./heroTraceModel";

const i18n = initI18n();
const t = (key: string, vars?: Record<string, string>) => (vars ? i18n.t(key, vars) : i18n.t(key));

function makeTrace(overrides: Partial<PublicCompanyTrace> = {}): PublicCompanyTrace {
  return {
    ticker: "SYN1",
    companyName: "Synthetic Alpha Corp",
    marketCode: "US",
    sector: "Technology",
    statements: [
      {
        statementId: "st-2024",
        filingType: "10-K",
        periodEnd: "2024-12-31",
        periodType: "annual",
        currency: "USD",
        provider: "SEC EDGAR",
        filingReference: "https://www.sec.gov/Archives/edgar/data/1/2024-10k.htm",
        filedAt: "2025-02-10T00:00:00Z",
        supersedesStatementId: null,
        items: { revenue: "126", net_income: "18" },
      },
      {
        statementId: "st-2023",
        filingType: "10-K",
        periodEnd: "2023-12-31",
        periodType: "annual",
        currency: "USD",
        provider: "SEC EDGAR",
        filingReference: "https://www.sec.gov/Archives/edgar/data/1/2023-10k.htm",
        filedAt: "2024-02-10T00:00:00Z",
        supersedesStatementId: null,
        items: { revenue: "140", net_income: "20" },
      },
    ],
    metrics: [],
    chartSeries: [],
    peers: [],
    ...overrides,
  };
}

describe("F35 + F36 heroTraceModel financial and evidence integrity", () => {
  test("never binds 2023 +40% growth onto a 2024 statement with sales 140 -> 126", () => {
    const trace = makeTrace({
      metrics: [
        {
          metricId: "MET-001",
          name: "Revenue growth",
          periodEnd: "2023-12-31",
          periodType: "annual",
          status: "computed",
          value: 0.4,
          previousValue: 100,
          change: 40,
          direction: "up",
          unit: "ratio",
          reason: "",
          evidence: {
            source: "SEC EDGAR",
            filingOrField: "10-K",
            formula: "(revenue_current - revenue_prior) / revenue_prior",
            inputs: { revenue_current: "140", revenue_prior: "100" },
          },
        },
      ],
    });
    const scene = buildHeroTraceScene(trace, null);
    expect(scene.kind).toBe("reported_only");
    expect(scene.periodEnd).toBe("2024-12-31");
    expect(scene.priorPeriodEnd).toBe("2023-12-31");
    expect(scene.options[0]?.signedResult).toBe("—");
    expect(scene.options[0]?.withheldCode).toBe("unmatched_period");
    expect(JSON.stringify(scene)).not.toContain("+40");
  });

  test("shows validated 2024 decline of -10.0% when complete 2024 evidence matches 140 -> 126", () => {
    const trace = makeTrace({
      metrics: [
        {
          metricId: "MET-001",
          name: "Revenue growth",
          periodEnd: "2024-12-31",
          periodType: "annual",
          status: "computed",
          value: -0.1,
          previousValue: 140,
          change: -14,
          direction: "down",
          unit: "ratio",
          reason: "",
          evidence: {
            source: "SEC EDGAR",
            filingOrField: "10-K",
            formula: "(revenue_current - revenue_prior) / revenue_prior",
            inputs: { revenue_current: "126", revenue_prior: "140" },
          },
        },
      ],
    });
    const scene = buildHeroTraceScene(trace, null);
    expect(scene.kind).toBe("verified");
    expect(scene.options[0]?.signedResult).toBe("−10.0%");
    expect(scene.options[0]?.absChangeText).toBe("−14");
    expect(scene.filingDate).toBe("2025-02-10");
  });

  test("rejects negative or zero prior denominator and preserves valid flat zero", () => {
    const negBase = makeTrace({
      statements: [
        {
          statementId: "s2",
          filingType: "10-K",
          periodEnd: "2024-12-31",
          periodType: "annual",
          currency: "USD",
          provider: "SEC EDGAR",
          filingReference: "0001",
          filedAt: "2025-02-01T00:00:00Z",
          supersedesStatementId: null,
          items: { revenue: "20" },
        },
        {
          statementId: "s1",
          filingType: "10-K",
          periodEnd: "2023-12-31",
          periodType: "annual",
          currency: "USD",
          provider: "SEC EDGAR",
          filingReference: "0000",
          filedAt: "2024-02-01T00:00:00Z",
          supersedesStatementId: null,
          items: { revenue: "-50" },
        },
      ],
      metrics: [
        {
          metricId: "MET-001",
          name: "Revenue growth",
          periodEnd: "2024-12-31",
          periodType: "annual",
          status: "computed",
          value: 1.4,
          previousValue: -50,
          change: 70,
          direction: "up",
          unit: "ratio",
          reason: "",
          evidence: {
            source: "SEC EDGAR",
            filingOrField: "10-K",
            formula: "(revenue_current - revenue_prior) / abs(revenue_prior)",
            inputs: { revenue_current: "20", revenue_prior: "-50" },
          },
        },
      ],
    });
    expect(buildHeroTraceScene(negBase, null).kind).toBe("reported_only");
    expect(buildHeroTraceScene(negBase, null).options[0]?.withheldCode).toBe("invalid_denominator");

    expect(formatStatementCell(0, "0", 1)).toBe("0");
    expect(formatStatementCell(0, "0", 1_000_000)).toBe("0.0");
  });

  test("prefers 10-K/A amendments cleanly and blocks ambiguous equal-rank duplicates", () => {
    const amended = makeTrace({
      statements: [
        {
          statementId: "st-2024-orig",
          filingType: "10-K",
          periodEnd: "2024-12-31",
          periodType: "annual",
          currency: "USD",
          provider: "SEC EDGAR",
          filingReference: "",
          filedAt: "2025-02-01T00:00:00Z",
          supersedesStatementId: null,
          items: { revenue: "120" },
        },
        {
          statementId: "st-2024-amd",
          filingType: "10-K/A",
          periodEnd: "2024-12-31",
          periodType: "annual",
          currency: "USD",
          provider: "SEC EDGAR",
          filingReference: "",
          filedAt: "2025-03-01T00:00:00Z",
          supersedesStatementId: "st-2024-orig",
          items: { revenue: "126" },
        },
        {
          statementId: "st-2023",
          filingType: "10-K",
          periodEnd: "2023-12-31",
          periodType: "annual",
          currency: "USD",
          provider: "SEC EDGAR",
          filingReference: "",
          filedAt: "2024-02-01T00:00:00Z",
          supersedesStatementId: null,
          items: { revenue: "140" },
        },
      ],
    });
    const sceneAmended = buildHeroTraceScene(amended, null);
    expect(sceneAmended.restatedNote).toBe(true);
    expect(sceneAmended.rows[0]?.currentNum).toBe(126);

    const conflicting = makeTrace({
      statements: [
        {
          statementId: "st-a",
          filingType: "10-K",
          periodEnd: "2024-12-31",
          periodType: "annual",
          currency: "USD",
          provider: "SEC EDGAR",
          filingReference: "",
          filedAt: "2025-02-01T00:00:00Z",
          supersedesStatementId: null,
          items: { revenue: "126" },
        },
        {
          statementId: "st-b",
          filingType: "10-K",
          periodEnd: "2024-12-31",
          periodType: "annual",
          currency: "USD",
          provider: "SEC EDGAR",
          filingReference: "",
          filedAt: "2025-02-01T00:00:00Z",
          supersedesStatementId: null,
          items: { revenue: "130" },
        },
      ],
    });
    const conflictScene = buildHeroTraceScene(conflicting, null);
    expect(conflictScene.statementConflict).toBe(true);
    expect(conflictScene.kind).toBe("reported_only");
  });

  test("downgrades computed metrics with incomplete provenance and never fabricates SEC EDGAR", () => {
    const unsourced = makeTrace({
      statements: [],
      metrics: [
        {
          metricId: "MET-011",
          name: "Debt to equity",
          periodEnd: "2024-12-31",
          periodType: "annual",
          status: "computed",
          value: 0.85,
          previousValue: null,
          change: null,
          direction: null,
          unit: "ratio",
          reason: "",
          evidence: {
            source: "",
            filingOrField: "10-K",
            formula: "",
            inputs: {},
          },
        },
      ],
    });
    const scene = buildHeroTraceScene(unsourced, null);
    expect(scene.kind).toBe("reported_only");
    expect(scene.sourceName).toBe("");
    const detail = buildInspectorDetail(scene, scene.options[0] ?? null, true, t);
    expect(detail.source).not.toContain("SEC EDGAR");

    const edu = buildHeroTraceScene(null, null);
    expect(edu.sourceName).toBe("");
  });

  test("only accepts HTTPS links on authorized public domains", () => {
    expect(authorizedSourceUrl("https://www.sec.gov/Archives/edgar/data/1/10k.htm")).toBe(
      "https://www.sec.gov/Archives/edgar/data/1/10k.htm",
    );
    expect(authorizedSourceUrl("http://www.sec.gov/Archives/edgar/data/1/10k.htm")).toBeNull();
    expect(authorizedSourceUrl("javascript:alert(1)")).toBeNull();
    expect(authorizedSourceUrl("https://evil-sec.gov.example.com/10k")).toBeNull();
  });
});
