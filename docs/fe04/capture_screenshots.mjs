import { chromium } from "@playwright/test";
import fs from "node:fs";

// Reporting utility only: captures what actually rendered and fails
// loudly on navigation errors. A saved screenshot is not a pass.
const base = process.env.PREVIEW_URL ?? "http://127.0.0.1:4173";
const slugs = JSON.parse(fs.readFileSync("docs/fe03/slugs.json", "utf8"));
const checkRoutes = [
  "",
  "about",
  "docs",
  "sources",
  "legal/privacy",
  "legal/terms",
  "login",
  "register",
  "verify-email",
  "forgot-password",
  "onboarding",
  "learn",
  "market",
  "search",
  "companies",
  "peers",
  "assistant",
  "account",
  "settings",
  "admin",
  "workspace",
];
const browser = await chromium.launch();
let n = 0;
const failures = [];
for (const [name, width, height] of [
  ["desktop", 1440, 900],
  ["phone", 400, 844],
]) {
  const page = await browser.newPage({ viewport: { width, height } });
  page.on("pageerror", (e) => failures.push(`${name}: pageerror ${e.message}`));
  const targets = [
    ...slugs.map((slug) => [`#/workspace/${slug}`, `${name}-ws-${slug}`]),
    ...checkRoutes.map((r) => [`#/${r}`, `${name}-check-${r.replaceAll("/", "-") || "landing"}`]),
  ];
  for (const [hash, label] of targets) {
    try {
      await page.goto(`${base}/${hash}`, { waitUntil: "domcontentloaded" });
      // Wait for the app shell, not a fixed sleep.
      await page.waitForSelector("main, [role='main']", { timeout: 15000 });
      const actual = await page.evaluate(() => window.location.hash);
      if (actual !== hash && !(hash === "#/" && (actual === "" || actual === "#/"))) {
        failures.push(`${label}: expected ${hash}, landed on ${actual || "(empty)"}`);
        continue;
      }
      await page.screenshot({ path: `docs/fe04/screenshots/${label}.png` });
      n++;
    } catch (error) {
      failures.push(`${label}: ${error.message}`);
    }
  }
  await page.close();
}
await browser.close();
console.log("captured", n, "failures", failures.length, failures.slice(0, 10));
if (failures.length > 0) process.exit(1);
