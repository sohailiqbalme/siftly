import { Linking } from "react-native";
import { describe, expect, test, vi } from "vitest";

vi.mock("react-native", () => ({
  Linking: { openURL: vi.fn(async () => undefined) },
}));
import { isAuthorizedSourceUrl, openAuthorizedSource, parseDeepLink } from "./deepLinks";

describe("parseDeepLink (P03-035)", () => {
  test("evidence, report, company, market and docs routes parse", () => {
    expect(parseDeepLink("siftly://evidence/company-1/report-9/metric:MET-005:2024-09-30")).toEqual(
      {
        view: "evidence",
        companyId: "company-1",
        reportId: "report-9",
        figureId: "metric:MET-005:2024-09-30",
      },
    );
    expect(parseDeepLink("siftly://report/company-1")).toEqual({
      view: "report",
      companyId: "company-1",
    });
    expect(parseDeepLink("siftly://company/company-1")).toEqual({
      view: "company",
      companyId: "company-1",
    });
    expect(parseDeepLink("siftly://market")).toEqual({ view: "market" });
    expect(parseDeepLink("siftly://docs")).toEqual({ view: "docs" });
  });

  test("unsafe or unknown links are rejected, never guessed", () => {
    for (const bad of [
      "https://evidence/company-1/report-9/figure",
      "siftly://evidence/company-1/report-9",
      "siftly://evidence/../report-9/figure",
      "siftly://evidence/company-1/report-9/figure?token=abc",
      "siftly://user:pass@evidence/company-1/report-9/figure",
      "siftly://unknown/company-1",
      "siftly://market/extra",
      "not a url",
      "",
    ]) {
      expect(parseDeepLink(bad), bad).toBeNull();
    }
  });
});

describe("authorised source links (P03-039)", () => {
  test("only https official hosts are authorised", () => {
    expect(isAuthorizedSourceUrl("https://www.sec.gov/Archives/edgar/data/1/0001/test.htm")).toBe(
      true,
    );
    expect(isAuthorizedSourceUrl("https://www.psx.com.pk/company")).toBe(true);
    for (const bad of [
      "http://www.sec.gov/Archives/edgar/data/1/0001/test.htm",
      "https://sec.gov.evil.example/Archives",
      "https://www.sec.gov@evil.example/Archives",
      "https://www.sec.gov/Archives?api_key=secret",
      "javascript:alert(1)",
    ]) {
      expect(isAuthorizedSourceUrl(bad), bad).toBe(false);
    }
  });

  test("openAuthorizedSource clicks through only for authorised links", async () => {
    const openURL = vi.mocked(Linking.openURL);
    openURL.mockClear();
    await expect(
      openAuthorizedSource("https://www.sec.gov/Archives/edgar/data/1/0001/test.htm"),
    ).resolves.toBe(true);
    expect(openURL).toHaveBeenCalledTimes(1);
    await expect(openAuthorizedSource("https://evil.example/phish")).resolves.toBe(false);
    expect(openURL).toHaveBeenCalledTimes(1);
  });
});
