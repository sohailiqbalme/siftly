import { describe, expect, it } from "vitest";
import { en, ur } from "@siftly/i18n";

/**
 * Every i18n key the v3 code uses must exist in English and Urdu. Add a
 * key here when a screen or component starts using it, in both languages.
 * This test also fails when a key exists in one language but not the other.
 */

const V3_KEYS = [
  "analysis.value",
  "apiErrors.invalid_response",
  "apiErrors.network_error",
  "apiErrors.not_available",
  "apiErrors.not_found",
  "apiErrors.timeout",
  "assistant.adviceReply",
  "assistant.guardrails",
  "assistant.noCompany",
  "assistant.sendTranscript",
  "assistant.starter1",
  "assistant.starter2",
  "assistant.starter3",
  "assistant.starterHeading",
  "assistant.voiceOff",
  "assistant.voiceOn",
  "auth.storageRule",
  "common.offline",
  "common.rateLimited",
  "common.retry",
  "company.analystHeading",
  "company.chartHeading",
  "company.epsGrowthLabel",
  "company.exportPdf",
  "company.fairValueAssumptions",
  "company.fairValueBase",
  "company.fairValueCautious",
  "company.fairValueHeading",
  "company.fairValueNote",
  "company.fairValueOptimistic",
  "company.growthLabel",
  "company.insidersHeading",
  "company.keyFiguresHeading",
  "company.marketCapLabel",
  "company.numberLinesHeading",
  "company.ownershipHeading",
  "company.priceLabel",
  "company.qualityLabel",
  "company.saveAnalysis",
  "company.scoresHeading",
  "company.scoresNote",
  "company.summaryHeading",
  "company.verifierFailed",
  "company.verifierPassed",
  "cover.liveNumberLine",
  "cover.v3heading",
  "cover.v3steps",
  "cover.v3subheading",
  "evidence.filed",
  "market.fredHeading",
  "market.heading",
  "market.riskMeterHeading",
  "market.sectorMovesHeading",
  "market.watchlistHeading",
  "nav.assistant",
  "nav.company",
  "nav.market",
  "nav.peers",
  "nav.saved",
  "nav.sources",
  "notAvailable.analysts",
  "notAvailable.chart",
  "notAvailable.fairValue",
  "notAvailable.fred",
  "notAvailable.insiders",
  "notAvailable.market",
  "notAvailable.ownership",
  "notAvailable.price",
  "notAvailable.riskMeter",
  "notAvailable.saved",
  "notAvailable.scores",
  "notAvailable.sectorMoves",
  "notAvailable.watchlist",
  "numberLine.ariaLabel",
  "numberLine.company",
  "numberLine.insufficientPeers",
  "numberLine.notAvailable",
  "numberLine.peerMedian",
  "numberLine.trail5y",
  "peers.addToWatchlist",
  "peers.allSectors",
  "peers.askButton",
  "peers.chooseCompany",
  "peers.heading",
  "peers.loading",
  "peers.metricAltman",
  "peers.metricDebtEquity",
  "peers.metricPe",
  "peers.metricRevenueGrowth",
  "peers.metricRoc",
  "peers.noMetrics",
  "peers.questionLabel",
  "peers.questionPlaceholder",
  "peers.removeFromWatchlist",
  "peers.watchlistOnly",
  "saved.browseCompanies",
  "saved.delete",
  "saved.empty",
  "saved.exportPdf",
  "saved.heading",
  "saved.immutableBadge",
  "saved.openLive",
  "saved.snapshotBanner",
  "search.allSectors",
  "search.clear",
  "search.empty",
  "search.verifiedOnly",
  "sources.cards",
  "sources.delayed",
  "sources.heading",
  "sources.live",
  "sources.neverHeading",
  "sources.neverList",
];

function lookup(bundle: unknown, key: string): unknown {
  return key.split(".").reduce<unknown>((current, part) => {
    if (current !== null && typeof current === "object") {
      return (current as Record<string, unknown>)[part];
    }
    return undefined;
  }, bundle);
}

describe("v3 i18n keys", () => {
  it("exist in English and Urdu with a non-empty value", () => {
    for (const key of V3_KEYS) {
      const enValue = lookup(en, key);
      const urValue = lookup(ur, key);
      expect(enValue, `en.${key}`).toBeDefined();
      expect(urValue, `ur.${key}`).toBeDefined();
      if (typeof enValue === "string") {
        expect(enValue.length).toBeGreaterThan(0);
        expect(typeof urValue === "string" && urValue.length).toBeGreaterThan(0);
      }
    }
  });

  it("has the same top-level keys in both languages", () => {
    expect(Object.keys(ur).sort()).toEqual(Object.keys(en).sort());
  });

  it("has five source cards in both languages", () => {
    const enCards = lookup(en, "sources.cards");
    const urCards = lookup(ur, "sources.cards");
    expect(Array.isArray(enCards) && enCards.length).toBe(5);
    expect(Array.isArray(urCards) && urCards.length).toBe(5);
  });
});
