import { expect, test, type Page } from "@playwright/test";

/**
 * Assistant responsive/a11y sweep (slice 2): the changed assistant
 * flow at 320/360/390/768/1024/1440 CSS px in Chromium. Hermetic:
 * /api/** is intercepted with synthetic fixtures, no backend runs.
 * Asserts no horizontal overflow, composer and Ask stay inside the
 * viewport, the answer renders, and captures a screenshot per width
 * for visual inspection. Firefox/WebKit/native stay BLOCKED.
 */

const WIDTHS = [320, 360, 390, 768, 1024, 1440] as const;

async function mockApi(page: Page): Promise<void> {
  await page.route("https://fonts.googleapis.com/**", (route) => route.abort());
  await page.route("https://fonts.gstatic.com/**", (route) => route.abort());
  await page.route(
    (url) => url.pathname.startsWith("/api/"),
    async (route) => {
      const path = new URL(route.request().url()).pathname;
      const json = (status: number, body: unknown) =>
        route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
      if (path === "/api/v1/auth/me") {
        return json(200, {
          user: {
            id: "u-test",
            name: "Test User",
            email: "test@example.com",
            role: "User",
            bio: "",
            language_preference: "en",
            email_verified: true,
            is_active: true,
            created_at: "2026-12-10T00:00:00Z",
          },
        });
      }
      if (path === "/api/v1/assistant/history") return json(200, []);
      if (path === "/api/v1/assistant/ask" && route.request().method() === "POST") {
        return json(200, {
          answer: {
            answer_text:
              "Debt, from the reported borrowing lines. Long-term debt for the period ended 30 September 2024: $400. Reported in the filing. Source: SEC EDGAR.",
            mode: "deterministic_fallback",
            language: "en",
            claims: [{ claim_text: "synthetic test claim", supported: true, reason: "" }],
            cited_evidence: [
              { source: "SEC EDGAR", filing_or_field: "10-K", inputs: { synthetic: "400" } },
            ],
          },
          history_id: "h-responsive",
          input_method: "typed",
          contract_version: "1.0.0",
        });
      }
      return json(404, { error: "not_found", message: "", message_ur: "", request_id: "req-r" });
    },
  );
}

for (const width of WIDTHS) {
  test(`assistant flow fits ${width}px without horizontal overflow`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await mockApi(page);
    await page.goto("/#/assistant");

    const composer = page.getByLabel("Your question");
    await expect(composer).toBeVisible();
    const composerBox = await composer.boundingBox();
    expect(composerBox).not.toBeNull();
    expect(composerBox!.x).toBeGreaterThanOrEqual(0);
    expect(composerBox!.x + composerBox!.width).toBeLessThanOrEqual(width + 1);

    await composer.fill("How much debt does the company have?");
    const ask = page.getByRole("button", { name: "Ask", exact: true });
    await expect(ask).toBeVisible();
    const askBox = await ask.boundingBox();
    expect(askBox).not.toBeNull();
    expect(askBox!.x + askBox!.width).toBeLessThanOrEqual(width + 1);
    // Touch target: at least 40px tall on every width.
    expect(askBox!.height).toBeGreaterThanOrEqual(40);

    await ask.click();
    await expect(page.getByText(/Long-term debt for the period ended/)).toBeVisible();

    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow).toBeLessThanOrEqual(1);

    await page.screenshot({ path: `test-results/assistant-${width}.png`, fullPage: false });
  });
}
