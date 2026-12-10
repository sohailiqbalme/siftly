import { expect, test, type Page } from "@playwright/test";

/**
 * Smoke tests for the v3 web frontend (T061). Every test is hermetic: all
 * /api/** calls are intercepted with Playwright route handlers, so no
 * request ever reaches the dev server's /api proxy (no backend runs here).
 *
 * Fixtures are synthetic test numbers only — invented here for the test,
 * never real company figures and never brief section-5 numbers. Tickers
 * are plainly made up (SYN1/SYN2/SYN3, PEER-A/B/C).
 */

const SYNTHETIC_SECTORS: Record<string, string[]> = {
  "Synthetic Sector": ["SYN1", "SYN2"],
  "Other Sector": ["SYN3"],
};

function companyFor(ticker: string) {
  const sector =
    Object.entries(SYNTHETIC_SECTORS).find(([, tickers]) => tickers.includes(ticker))?.[0] ??
    "Synthetic Sector";
  return {
    company_id: `c-${ticker.toLowerCase()}`,
    name: `Synthetic ${ticker}`,
    sector,
    market_code: "US",
    fiscal_year_end_month: 12,
    external_ids: { ticker, sec_cik: "0000000001" },
    contract_version: "1.0.0",
  };
}

/** Synthetic company value per ticker per metric. */
const COMPANY_VALUES: Record<string, Record<string, number>> = {
  SYN1: { "MET-025": 2.5, "MET-008": 0.35, "MET-020": 12.5, "MET-001": 0.07, "MET-011": 0.9 },
  SYN2: { "MET-025": 3.3, "MET-008": 0.28, "MET-020": 9.9, "MET-001": 0.11, "MET-011": 1.2 },
  SYN3: { "MET-025": 4.4, "MET-008": 0.41, "MET-020": 15.5, "MET-001": 0.05, "MET-011": 0.6 },
};

/** Synthetic peer band per metric (three peers, so the median renders). */
const PEER_DATA: Record<
  string,
  { peers: { ticker: string; value: number }[]; median: number; min: number; max: number }
> = {
  "MET-025": {
    peers: [
      { ticker: "PEER-A", value: 1.1 },
      { ticker: "PEER-B", value: 2.2 },
      { ticker: "PEER-C", value: 3.3 },
    ],
    median: 2.2,
    min: 1.1,
    max: 3.3,
  },
  "MET-008": {
    peers: [
      { ticker: "PEER-A", value: 0.2 },
      { ticker: "PEER-B", value: 0.3 },
      { ticker: "PEER-C", value: 0.4 },
    ],
    median: 0.3,
    min: 0.2,
    max: 0.4,
  },
  "MET-020": {
    peers: [
      { ticker: "PEER-A", value: 8.8 },
      { ticker: "PEER-B", value: 11.6 },
      { ticker: "PEER-C", value: 14.4 },
    ],
    median: 11.6,
    min: 8.8,
    max: 14.4,
  },
  "MET-001": {
    peers: [
      { ticker: "PEER-A", value: 0.03 },
      { ticker: "PEER-B", value: 0.06 },
      { ticker: "PEER-C", value: 0.09 },
    ],
    median: 0.06,
    min: 0.03,
    max: 0.09,
  },
  "MET-011": {
    peers: [
      { ticker: "PEER-A", value: 0.5 },
      { ticker: "PEER-B", value: 1.0 },
      { ticker: "PEER-C", value: 1.5 },
    ],
    median: 1.0,
    min: 0.5,
    max: 1.5,
  },
};

const METRIC_NAMES: Record<string, string> = {
  "MET-025": "Altman Z-Score",
  "MET-008": "Return on Capital",
  "MET-020": "P/E",
  "MET-001": "Revenue Growth (5Y)",
  "MET-011": "Debt / Equity",
};

function reportFor(ticker: string) {
  const values = COMPANY_VALUES[ticker] ?? {};
  return {
    report_id: `r-${ticker.toLowerCase()}`,
    company_id: `c-${ticker.toLowerCase()}`,
    created_at: "2026-12-10T00:00:00Z",
    metrics: {
      status: "available",
      reason: "",
      results: Object.entries(values).map(([metric_id, value]) => ({
        metric_id,
        status: "computed",
        value,
      })),
      chart_series: Object.entries(values).map(([metric_id, value]) => ({
        metric_id,
        values: [null, null, null, null, value],
      })),
    },
    findings: { status: "available", reason: "", results: [] },
    peers: { status: "available", reason: "", comparison: null },
    data_quality: { status: "available", reason: "", provenance_complete: true },
    contract_version: "1.0.0",
  };
}

function comparisonsFor() {
  return {
    comparisons: Object.keys(METRIC_NAMES).map((metric_id) => ({
      metric_id,
      name: METRIC_NAMES[metric_id],
      peer_values: PEER_DATA[metric_id].peers,
      peer_median: PEER_DATA[metric_id].median,
      peer_min: PEER_DATA[metric_id].min,
      peer_max: PEER_DATA[metric_id].max,
    })),
  };
}

const SIGNED_IN_USER = {
  id: "u-test",
  name: "Sohail Iqbal",
  email: "test@example.com",
  role: "User",
  bio: "",
  language_preference: "en",
  email_verified: true,
  is_active: true,
  created_at: "2026-12-10T00:00:00Z",
};

function assistantAnswerPayload() {
  return {
    answer: {
      answer_text: "Synthetic test answer: the Altman Z-Score is shown with its evidence.",
      mode: "deterministic_fallback",
      claims: [{ claim_text: "synthetic test claim", supported: true, reason: "" }],
      cited_evidence: [
        {
          source: "SEC EDGAR",
          filing_or_field: "10-K",
          inputs: { synthetic_metric: "2.5" },
        },
      ],
    },
    history_id: "h-test-1",
    input_method: "typed",
    contract_version: "1.0.0",
  };
}

interface MockState {
  /** False = /auth/me answers 401 (signed out); true = a test user. */
  signedIn: boolean;
  /** While true, the candidates endpoint answers 500. */
  failCandidates: boolean;
}

/**
 * Intercept every /api/** request with synthetic fixtures. One dispatcher
 * (not one route per endpoint) so no ordering question can leave a
 * request unanswered: anything unrecognised gets a 404 JSON body.
 * External font requests are aborted — they carry no test meaning.
 */
async function mockApi(page: Page, state: MockState): Promise<void> {
  await page.route("https://fonts.googleapis.com/**", (route) => route.abort());
  await page.route("https://fonts.gstatic.com/**", (route) => route.abort());
  // A URL predicate, not a glob: a glob would also match Vite module
  // URLs such as /src/api/client.ts and break the app.
  await page.route(
    (url) => url.pathname.startsWith("/api/"),
    async (route) => {
      const url = new URL(route.request().url());
      const path = url.pathname;
      const method = route.request().method();
      const json = (status: number, body: unknown) =>
        route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
      const errorJson = (status: number, error: string, message: string) =>
        json(status, { error, message, message_ur: "", request_id: "req-e2e-1" });

      if (path === "/api/v1/auth/me") {
        if (state.signedIn) return json(200, { user: SIGNED_IN_USER });
        return errorJson(401, "unauthorized", "");
      }
      if (path === "/api/v1/auth/login" && method === "POST") {
        state.signedIn = true;
        return json(200, { user: SIGNED_IN_USER });
      }
      if (path === "/api/v1/acquisition/companies/candidates") {
        if (state.failCandidates)
          return errorJson(500, "internal_error", "Candidates unavailable.");
        return json(200, { prototype_test_set: ["SYN1"], sectors: SYNTHETIC_SECTORS });
      }
      if (path === "/api/v1/acquisition/companies/search") {
        const query = (url.searchParams.get("q") ?? "SYN1").toUpperCase();
        return json(200, { companies: [companyFor(query)] });
      }
      const evidenceMatch = path.match(/^\/api\/v1\/evidence\/companies\/([^/]+)$/);
      if (evidenceMatch) {
        const ticker = evidenceMatch[1].replace(/^c-/, "").toUpperCase();
        const report = reportFor(ticker);
        if (method === "POST") return json(200, { report });
        return json(200, report);
      }
      const peersMatch = path.match(/^\/api\/v1\/peers\/companies\/([^/]+)$/);
      if (peersMatch) {
        if (method === "POST") {
          return json(200, { snapshot_id: "s-test", comparison: comparisonsFor() });
        }
        return json(200, comparisonsFor());
      }
      if (path.match(/^\/api\/v1\/peers\/companies\/[^/]+\/suggestions$/)) {
        return json(200, []);
      }
      if (
        path.match(/^\/api\/v1\/(validation|analysis|risk)\/companies\/[^/]+$/) &&
        method === "POST"
      ) {
        return json(200, {});
      }
      if (path.match(/^\/api\/v1\/explain\/companies\/[^/]+\/reports$/) && method === "POST") {
        return json(200, {
          answer_text: "Synthetic test summary: the verified figures are shown with evidence.",
          mode: "deterministic_fallback",
          claims: [{ claim_text: "synthetic test claim", supported: true, reason: "" }],
        });
      }
      if (path === "/api/v1/assistant/history") {
        return json(200, []);
      }
      if (path.match(/^\/api\/v1\/assistant\/companies\/[^/]+\/ask$/) && method === "POST") {
        return json(200, assistantAnswerPayload());
      }
      return errorJson(404, "not_found", "");
    },
  );
}

/** Open the cover, then the Peers screen, so a company is selected. */
async function selectCompanyViaPeers(page: Page): Promise<void> {
  await page.getByRole("button", { name: "Peers", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Altman Z-Score" })).toBeVisible();
}

test("cover loads with the headline, the footer notice and no invented figures", async ({
  page,
}) => {
  await mockApi(page, { signedIn: false, failCandidates: false });
  await page.goto("/");

  await expect(
    page.getByRole("heading", { name: "See what the numbers actually say." }),
  ).toBeVisible();
  await expect(
    page
      .locator("footer")
      .getByText("Educational decision-support tool only — not regulated investment advice."),
  ).toBeVisible();
  // The live number line loads from the mocked backend too, and the only
  // figures on the cover are the fixture's own values — no invented data.
  await expect(page.getByRole("heading", { name: "Altman Z-Score" })).toBeVisible();
  await expect(page.getByText("Peer median: 2.2")).toBeVisible();
});

test("login gate: signed out, the Company pill shows the sign-in gate", async ({ page }) => {
  await mockApi(page, { signedIn: false, failCandidates: false });
  await page.goto("/");

  await page.getByRole("button", { name: "Company", exact: true }).click();

  await expect(page.getByRole("alert")).toContainText("Sign in required");
  await expect(page.getByRole("alert")).toContainText(
    "Deep analysis needs a login. Sign in or create an account to continue.",
  );
  await expect(page.getByRole("tab", { name: "Sign in" })).toBeVisible();
});

test("peers: signed in, the Altman number line shows the peer median", async ({ page }) => {
  await mockApi(page, { signedIn: true, failCandidates: false });
  await page.goto("/");

  await selectCompanyViaPeers(page);

  await expect(
    page.getByRole("heading", { name: "Where each company sits, not who's ahead." }),
  ).toBeVisible();
  await expect(page.getByText("Peer median: 2.2")).toBeVisible();
});

test("company report: signed in, the ticker and an evidence chip are shown", async ({ page }) => {
  await mockApi(page, { signedIn: true, failCandidates: false });
  await page.goto("/");

  await selectCompanyViaPeers(page);
  await page.getByRole("button", { name: "Company", exact: true }).click();

  await expect(page.getByRole("heading", { name: "SYN1" })).toBeVisible();
  // The evidence chips are plain spans here: the company screen passes
  // no opener, so there is no button to click.
  await expect(page.locator("span.evidence-chip", { hasText: "SEC EDGAR" }).first()).toBeVisible();
  await expect(page.getByText("Verifier: all figures matched")).toBeVisible();
});

test("assistant: signed in with a company, the answer appears with the verifier badge", async ({
  page,
}) => {
  await mockApi(page, { signedIn: true, failCandidates: false });
  await page.goto("/");

  await selectCompanyViaPeers(page);
  await page
    .getByRole("navigation")
    .getByRole("button", { name: "Assistant", exact: true })
    .click();

  await page.getByLabel("Your question").fill("What is the Altman Z-Score?");
  await page.getByRole("button", { name: "Ask", exact: true }).click();

  await expect(
    page.getByText("Synthetic test answer: the Altman Z-Score is shown with its evidence."),
  ).toBeVisible();
  await expect(page.getByText("Verifier: all figures matched")).toBeVisible();
});

test("login flow: signed out, the sign-in form signs the user in", async ({ page }) => {
  await mockApi(page, { signedIn: false, failCandidates: false });
  await page.goto("/");

  // The header sits inside <main>, so it is not a banner landmark in a
  // real browser; scope by the element, not the role.
  await page.locator("header").getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await page.getByLabel("Email").fill("test@example.com");
  await page.getByLabel("Password").fill("test-password-123");
  await page
    .locator("form")
    .filter({ has: page.getByLabel("Email") })
    .getByRole("button", { name: "Sign in", exact: true })
    .click();

  // The mocked login marks the session signed in, so later /auth/me calls
  // return the user: the header shows the user menu and the account view
  // shows the profile.
  await expect(page.getByRole("button", { name: "Sohail Iqbal" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Your profile" })).toBeVisible();
});

test("bottom bar at 360px: the five destinations show and navigate, the top pills hide", async ({
  page,
}) => {
  await mockApi(page, { signedIn: false, failCandidates: false });
  await page.setViewportSize({ width: 360, height: 800 });
  await page.goto("/");

  const bottomNav = page.getByRole("navigation", { name: "Bottom navigation" });
  await expect(bottomNav).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Main navigation" })).toBeHidden();
  for (const label of ["Market", "Peers", "Company", "Assistant", "More"]) {
    await expect(bottomNav.getByRole("button", { name: label, exact: true })).toBeVisible();
  }

  await bottomNav.getByRole("button", { name: "Peers", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Where each company sits, not who's ahead." }),
  ).toBeVisible();

  // More opens the remaining destinations: Sources is public.
  await bottomNav.getByRole("button", { name: "More", exact: true }).click();
  await bottomNav.getByRole("menuitem", { name: "Sources" }).click();
  await expect(page.getByText("SEC EDGAR").first()).toBeVisible();
});

test("API failure: a 500 on candidates shows an error state with Retry", async ({ page }) => {
  const state: MockState = { signedIn: false, failCandidates: true };
  await mockApi(page, state);
  await page.goto("/");

  await page.getByRole("button", { name: "Peers", exact: true }).click();

  await expect(page.getByText("Candidates unavailable.")).toBeVisible();
  const retry = page.getByRole("button", { name: "Retry", exact: true });
  await expect(retry).toBeVisible();

  // The retry re-requests: once the endpoint recovers, the screen loads.
  state.failCandidates = false;
  await retry.click();
  await expect(page.getByRole("heading", { name: "Altman Z-Score" })).toBeVisible();
});
