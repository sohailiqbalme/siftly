import { createServer, type Server } from "node:http";
import { readFileSync } from "node:fs";
import { expect, test, type Page } from "@playwright/test";

/**
 * Round-2 live-browser evidence (Phase 03/11): Chromium only.
 * Firefox/WebKit/native/screen-reader gates stay BLOCKED in the
 * round-2 report — not passed by proxy here.
 *
 * Link-click test: a local fixture server (127.0.0.1, ephemeral
 * port) serves the "original filing" document. The app only links
 * to authorised https hosts, so Playwright intercepts that host and
 * fulfils it from the local fixture server — a real browser click
 * and popup navigation, with zero external network.
 */

const FILING_HTML = `<!doctype html><html><head><title>Synthetic filing</title></head>
<body><h1>Synthetic 10-K filing (local fixture)</h1>
<p id="revenue">Revenue 1070 for the period ended 2025-12-31.</p>
</body></html>`;

let fixtureServer: Server;
let fixtureBase = "";

test.beforeAll(async () => {
  fixtureServer = createServer((_req, res) => {
    res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
    res.end(FILING_HTML);
  });
  await new Promise<void>((resolve) => fixtureServer.listen(0, "127.0.0.1", resolve));
  const address = fixtureServer.address();
  fixtureBase = `http://127.0.0.1:${typeof address === "object" && address ? address.port : 0}`;
});

test.afterAll(async () => {
  await new Promise<void>((resolve) => fixtureServer.close(() => resolve()));
});

function statements() {
  return {
    statements: [
      {
        statement_id: "st-syn1-2025",
        filing_type: "10-K",
        period_end: "2025-12-31",
        period_type: "annual",
        currency: "USD",
        provider: "SEC EDGAR",
        filing_reference: "https://www.sec.gov/Archives/edgar/data/1/syn1-2025-10k.htm",
        filed_at: "2026-02-15T00:00:00Z",
        supersedes_statement_id: null,
        items: {
          revenue: "1070",
          operating_income: "214",
          net_income: "107",
          debt: "450",
          equity: "500",
        },
      },
      {
        statement_id: "st-syn1-2024",
        filing_type: "10-K",
        period_end: "2024-12-31",
        period_type: "annual",
        currency: "USD",
        provider: "SEC EDGAR",
        filing_reference: "https://www.sec.gov/Archives/edgar/data/1/syn1-2024-10k.htm",
        filed_at: "2025-02-15T00:00:00Z",
        supersedes_statement_id: null,
        items: {
          revenue: "1000",
          operating_income: "180",
          net_income: "95",
          debt: "400",
          equity: "480",
        },
      },
    ],
  };
}

function report() {
  const values: Record<string, number> = {
    "MET-025": 2.5,
    "MET-008": 0.35,
    "MET-020": 12.5,
    "MET-001": 0.07,
    "MET-011": 0.9,
  };
  const names: Record<string, string> = {
    "MET-025": "Altman Z-Score",
    "MET-008": "Return on Capital",
    "MET-020": "P/E",
    "MET-001": "Revenue Growth (5Y)",
    "MET-011": "Debt / Equity",
  };
  return {
    report_id: "r-syn1",
    company_id: "c-syn1",
    created_at: "2026-12-10T00:00:00Z",
    metrics: {
      status: "available",
      reason: "",
      results: Object.entries(values).map(([metric_id, value]) => ({
        metric_id,
        name: names[metric_id],
        period_end: "2025-12-31",
        period_type: "annual",
        status: "computed",
        value,
        previous_value: metric_id === "MET-001" ? 1000 : undefined,
        change: metric_id === "MET-001" ? 70 : undefined,
        direction: metric_id === "MET-001" ? "up" : undefined,
        unit: "ratio",
        reason: "",
        evidence: {
          source: "SEC EDGAR",
          filing_or_field: "10-K",
          formula:
            metric_id === "MET-001"
              ? "(revenue_current - revenue_prior) / revenue_prior"
              : "synthetic test formula",
          inputs:
            metric_id === "MET-001"
              ? { revenue_current: "1070", revenue_prior: "1000" }
              : { synthetic_input: String(value) },
        },
      })),
      chart_series: [],
    },
    findings: { status: "available", reason: "", findings: [] },
    peers: { status: "available", reason: "", comparison: null },
    data_quality: {
      status: "available",
      reason: "",
      provenance_complete: true,
      provenance_gaps: [],
    },
    contract_version: "1.0.0",
  };
}

async function mockApi(page: Page, failCandidates = false): Promise<void> {
  await page.route("https://fonts.googleapis.com/**", (route) => route.abort());
  await page.route("https://fonts.gstatic.com/**", (route) => route.abort());
  await page.route(
    (url) => url.pathname.startsWith("/api/"),
    async (route) => {
      const path = new URL(route.request().url()).pathname;
      const json = (status: number, body: unknown) =>
        route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
      if (path === "/api/v1/auth/me")
        return json(401, {
          error: "unauthorized",
          message: "",
          message_ur: "",
          request_id: "req-r2",
        });
      if (path === "/api/v1/acquisition/companies/candidates") {
        if (failCandidates)
          return json(500, {
            error: "internal_error",
            message: "Candidates unavailable.",
            message_ur: "",
            request_id: "req-r2",
          });
        return json(200, {
          prototype_test_set: ["SYN1"],
          sectors: { "Synthetic Sector": ["SYN1", "SYN2"], "Other Sector": ["SYN3"] },
        });
      }
      if (path === "/api/v1/acquisition/companies/search")
        return json(200, {
          companies: [
            {
              company_id: "c-syn1",
              name: "Synthetic SYN1",
              sector: "Synthetic Sector",
              market_code: "US",
              fiscal_year_end_month: 12,
              external_ids: { ticker: "SYN1", sec_cik: "0000000001" },
              contract_version: "1.0.0",
            },
          ],
        });
      if (/^\/api\/v1\/acquisition\/companies\/[^/]+\/statements$/.test(path))
        return json(200, statements());
      if (/^\/api\/v1\/evidence\/companies\/[^/]+$/.test(path)) return json(200, report());
      return json(404, { error: "not_found", message: "", message_ur: "", request_id: "req-r2" });
    },
  );
}

test("link click: source panel opens the original filing from the local fixture server", async ({
  page,
  context,
}) => {
  const externalHosts = new Set<string>();
  page.on("request", (request) => {
    const host = new URL(request.url()).hostname;
    if (
      ![
        "localhost",
        "127.0.0.1",
        "www.sec.gov",
        "fonts.googleapis.com",
        "fonts.gstatic.com",
      ].includes(host)
    )
      externalHosts.add(host);
  });
  // Authorised filing host is fulfilled from the local fixture server.
  await context.route("https://www.sec.gov/**", async (route) => {
    const fixture = await fetch(`${fixtureBase}/filing.htm`);
    await route.fulfill({
      status: 200,
      contentType: "text/html; charset=utf-8",
      body: await fixture.text(),
    });
  });
  await mockApi(page);
  await page.goto("/");
  const hero = page.getByRole("figure", { name: "Filing statement excerpt" });
  await expect(hero).toContainText("+7.0%");
  await hero.getByRole("button", { name: "Check the calculation" }).click();
  const drawer = page.getByRole("dialog");
  await expect(drawer).toBeVisible();
  // Screen-reader announcement region (real reader gate stays blocked).
  const announcement = page.getByTestId("evidence-announcement");
  await expect(announcement).toHaveAttribute("aria-live", "polite");
  await expect(announcement).toContainText("SEC EDGAR");
  const link = drawer.locator("a.drawer-source-link");
  await expect(link).toHaveAttribute("href", /sec\.gov\/Archives/);
  await expect(link).toHaveAttribute("rel", /noopener/);
  const popupPromise = page.waitForEvent("popup");
  await link.click();
  const popup = await popupPromise;
  await popup.waitForLoadState("domcontentloaded");
  await expect(popup.getByRole("heading", { name: /Synthetic 10-K filing/ })).toBeVisible();
  await expect(popup.locator("#revenue")).toContainText("Revenue 1070");
  expect(popup.url()).toContain("sec.gov/Archives");
  await popup.close();
  expect([...externalHosts]).toEqual([]);
});

test("accessibility: axe finds no critical or serious violations on landing + drawer", async ({
  page,
}) => {
  test.setTimeout(180_000);
  await mockApi(page);
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /Trace the\s+numbers\./ })).toBeVisible();
  const axeSource = readFileSync(
    new URL("../../node_modules/axe-core/axe.min.js", import.meta.url),
    "utf8",
  );
  await page.addScriptTag({ content: axeSource });
  const runAxe = () =>
    page.evaluate(async () => {
      const axe = (
        window as unknown as {
          axe: { run: () => Promise<{ violations: { id: string; impact: string }[] }> };
        }
      ).axe;
      const results = await (
        axe as unknown as {
          run: (ctx: Element) => Promise<{ violations: { id: string; impact: string }[] }>;
        }
      ).run(document.querySelector("main") ?? document.body);
      return results.violations
        .filter((v) => v.impact === "critical" || v.impact === "serious")
        .map(
          (v) =>
            `${v.impact}:${v.id}:` +
            (v as unknown as { nodes: { target: string[]; html: string }[] }).nodes
              .map((n) => `${n.target.join(" ")} ${n.html.slice(0, 160)}`)
              .join(" | "),
        );
    });
  expect(await runAxe()).toEqual([]);
  const scrollable = await page.evaluate(async () => {
    const axe = (
      window as unknown as {
        axe: {
          run: (
            ctx: Element,
            opts: unknown,
          ) => Promise<{
            violations: { id: string; nodes: { target: string[]; html: string }[] }[];
          }>;
        };
      }
    ).axe;
    const results = await axe.run(document.body, {
      runOnly: { type: "rule", values: ["scrollable-region-focusable"] },
    });
    return results.violations.flatMap((v) =>
      v.nodes.map((n) => `${n.target.join(" ")} ${n.html.slice(0, 200)}`),
    );
  });
  expect(scrollable).toEqual([]);
  const hero = page.getByRole("figure", { name: "Filing statement excerpt" });
  await hero.getByRole("button", { name: "Check the calculation" }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  expect(await runAxe()).toEqual([]);
});

test("narrow/wide, keyboard, themes, EN-UR and error state", async ({ page }) => {
  await mockApi(page);
  for (const width of [360, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");
    await expect(page.getByRole("heading", { name: /Trace the\s+numbers\./ })).toBeVisible();
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow, `horizontal overflow at ${width}px`).toBeLessThanOrEqual(1);
  }
  // Keyboard: drawer opens, source link reachable, Escape restores focus.
  const hero = page.getByRole("figure", { name: "Filing statement excerpt" });
  const calc = hero.getByRole("button", { name: "Check the calculation" });
  await calc.focus();
  await page.keyboard.press("Enter");
  const drawer = page.getByRole("dialog");
  await expect(drawer).toBeVisible();
  await drawer.locator("a.drawer-source-link").focus();
  await expect(drawer.locator("a.drawer-source-link")).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(drawer).toBeHidden();
  await expect(calc).toBeFocused();
  // Themes both ways.
  await page.getByRole("banner").getByRole("button", { name: "Light theme" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.getByRole("banner").getByRole("button", { name: "Dark theme" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  // EN -> UR RTL -> EN.
  await page.getByRole("banner").getByRole("button", { name: "اردو" }).first().click();
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await page.getByRole("banner").getByRole("button", { name: "EN", exact: true }).first().click();
  await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
});

test("error state: candidates failure shows retry, then recovers", async ({ page }) => {
  let fail = true;
  await page.route("https://fonts.googleapis.com/**", (route) => route.abort());
  await page.route("https://fonts.gstatic.com/**", (route) => route.abort());
  await page.route(
    (url) => url.pathname.startsWith("/api/"),
    async (route) => {
      const path = new URL(route.request().url()).pathname;
      const json = (status: number, body: unknown) =>
        route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
      if (path === "/api/v1/auth/me")
        return json(401, {
          error: "unauthorized",
          message: "",
          message_ur: "",
          request_id: "req-r2",
        });
      if (path === "/api/v1/acquisition/companies/candidates") {
        if (fail)
          return json(500, {
            error: "internal_error",
            message: "Candidates unavailable.",
            message_ur: "",
            request_id: "req-r2",
          });
        return json(200, {
          prototype_test_set: ["SYN1"],
          sectors: { "Synthetic Sector": ["SYN1"] },
        });
      }
      if (path === "/api/v1/acquisition/companies/search")
        return json(200, {
          companies: [
            {
              company_id: "c-syn1",
              name: "Synthetic SYN1",
              sector: "Synthetic Sector",
              market_code: "US",
              fiscal_year_end_month: 12,
              external_ids: { ticker: "SYN1", sec_cik: "0000000001" },
              contract_version: "1.0.0",
            },
          ],
        });
      if (/statements$/.test(path)) return json(200, statements());
      if (/^\/api\/v1\/evidence\//.test(path)) return json(200, report());
      return json(404, { error: "not_found", message: "", message_ur: "", request_id: "req-r2" });
    },
  );
  await page.goto("/");
  const heroBefore = page.getByRole("figure", { name: "Filing statement excerpt" });
  await expect(heroBefore).toContainText("Verified public figures are unavailable");
  fail = false;
  await heroBefore.getByRole("button", { name: "Retry" }).click();
  const hero = page.getByRole("figure", { name: "Filing statement excerpt" });
  await expect(hero).toContainText("+7.0%");
});
