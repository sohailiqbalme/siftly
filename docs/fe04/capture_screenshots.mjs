// Screenshot capture utility (reporting only, F33).
//
// Captures what actually rendered for the requested scope and records
// per-target metadata (task, role, expected vs actual route, engine,
// viewport, context locale/colour scheme, artifact digest). A saved
// screenshot is NOT a scenario pass and confers no acceptance verdict;
// the distinct verdict here is SCREENSHOT only.
//
// Usage:
//   node docs/fe04/capture_screenshots.mjs [--id 37] [--browser chromium|firefox|webkit]
//     [--locale en|ur] [--theme light|dark] [--viewport 1440x900|400x844]
//     [--shard N/D] [--resume] [--out-dir DIR] [--preview-url URL]
//
// Preview URL: --preview-url or $PREVIEW_URL (default http://127.0.0.1:4173).
// Locale/theme are applied as browser-context locale / colour scheme;
// that is what the metadata claims, not an app-language guarantee.
// Targets whose inventory route is prose or a placeholder (e.g.
// #/company/<TICKER>) are reported unsupported, never given an invented
// route. Exit codes: 0 all captured, 1 capture failures, 2 invalid
// request, 3 unsupported/incomplete (unsupported targets or engine
// binary unavailable).
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..", "..");
const BROWSERS = ["chromium", "firefox", "webkit"];
const LOCALES = { en: "en-US", ur: "ur-PK" };
const THEMES = ["light", "dark"];
const VIEWPORTS = ["1440x900", "400x844"];

function invalid(message) {
  console.error(`INVALID: ${message}`);
  process.exit(2);
}

const args = { browser: "chromium", locale: "en", theme: "light", viewport: "1440x900" };
const argv = process.argv.slice(2);
for (let i = 0; i < argv.length; i++) {
  const flag = argv[i];
  const valueFlags = {
    "--id": "id", "--browser": "browser", "--locale": "locale", "--theme": "theme",
    "--viewport": "viewport", "--shard": "shard", "--out-dir": "outDir",
    "--preview-url": "previewUrl", "--inventory": "inventory",
  };
  if (flag === "--resume") args.resume = true;
  else if (flag in valueFlags) {
    if (i + 1 >= argv.length) invalid(`${flag} requires a value`);
    args[valueFlags[flag]] = argv[++i];
  } else invalid(`unsupported flag ${flag}`);
}
if (!BROWSERS.includes(args.browser)) invalid(`unknown browser ${args.browser}`);
if (!(args.locale in LOCALES)) invalid(`unknown locale ${args.locale}`);
if (!THEMES.includes(args.theme)) invalid(`unknown theme ${args.theme}`);
if (!VIEWPORTS.includes(args.viewport)) invalid(`unknown viewport ${args.viewport} (required: ${VIEWPORTS.join(", ")})`);
let shard = null;
if (args.shard !== undefined) {
  const m = /^(\d+)\/(\d+)$/.exec(args.shard);
  if (!m || Number(m[2]) < 1 || Number(m[1]) < 1 || Number(m[1]) > Number(m[2]))
    invalid(`invalid shard ${args.shard}, expected N/D with 1<=N<=D`);
  shard = [Number(m[1]), Number(m[2])];
}
const base = (args.previewUrl ?? process.env.PREVIEW_URL ?? "http://127.0.0.1:4173").replace(/\/$/, "");
if (!/^https?:\/\//.test(base)) invalid(`preview URL must be http(s): ${base}`);
const outDir = args.outDir ?? "/tmp/siftly-screenshots";
const inventoryPath = args.inventory ?? path.join(HERE, "inventory.json");

let inventory;
try {
  inventory = JSON.parse(fs.readFileSync(inventoryPath, "utf8"));
} catch (error) {
  invalid(`cannot read inventory ${inventoryPath}: ${error.message}`);
}
let items = inventory.items;
if (args.id !== undefined) {
  items = items.filter((item) => item.id === args.id);
  if (items.length === 0) invalid(`unknown id ${args.id}`);
}
if (shard) items = items.filter((_, i) => i % shard[1] === shard[0] - 1);
if (items.length === 0) invalid("empty selection");

function concreteRoute(item) {
  if (item.workspace_slug) return `#/workspace/${item.workspace_slug}`;
  const token = (item.current_route.match(/#[^\s,]+/g) ?? []).find(
    (t) => !t.includes("<") && !t.includes(">"),
  );
  return token ?? null;
}

const [width, height] = args.viewport.split("x").map(Number);
const records = [];
const targets = [];
for (const item of items) {
  const route = concreteRoute(item);
  const record = {
    schema_version: 2, mode: "screenshot", id: item.id, task: item.task,
    role: item.access ?? "public", browser: args.browser, locale: args.locale,
    theme: args.theme, viewport: args.viewport, expected_route: route,
    actual_route: null, result: null, artifact: null, sha256: null, error: null,
  };
  records.push(record);
  if (route === null) {
    record.result = "unsupported";
    record.error = `no concrete route in inventory (${item.current_route}); route not invented`;
  } else {
    targets.push({ item, route, record });
  }
}

fs.mkdirSync(outDir, { recursive: true });
const artifactName = (id) =>
  `${id}-${args.browser}-${args.locale}-${args.theme}-${args.viewport}.png`;

let browser = null;
let engineUnavailable = null;
const pending = [];
for (const target of targets) {
  const file = path.join(outDir, artifactName(target.item.id));
  if (args.resume && fs.existsSync(file) && fs.statSync(file).size > 0) {
    target.record.result = "skipped_existing";
    target.record.artifact = file;
    target.record.sha256 = crypto.createHash("sha256").update(fs.readFileSync(file)).digest("hex");
    target.record.error = "resume: existing artifact kept, not re-captured or re-validated";
  } else {
    pending.push(target);
  }
}

if (pending.length > 0) {
  let playwright;
  try {
    // Resolve the repo-pinned Playwright from frontend/, wherever we run.
    playwright = createRequire(path.join(ROOT, "frontend", "package.json"))("@playwright/test");
  } catch (error) {
    engineUnavailable = `Playwright not resolvable from frontend/: ${error.message}`;
  }
  if (playwright) {
    try {
      browser = await playwright[args.browser].launch();
    } catch (error) {
      engineUnavailable = `${args.browser} engine unavailable: ${error.message.split("\n")[0]}`;
    }
  }
}

if (engineUnavailable) {
  for (const target of pending) {
    target.record.result = "unsupported";
    target.record.error = engineUnavailable;
  }
} else if (browser) {
  const context = await browser.newContext({
    viewport: { width, height },
    locale: LOCALES[args.locale],
    colorScheme: args.theme,
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  let pageErrors = [];
  page.on("pageerror", (e) => pageErrors.push(e.message));
  for (const { item, route, record } of pending) {
    pageErrors = [];
    try {
      await page.goto(`${base}/${route}`, { waitUntil: "domcontentloaded", timeout: 30000 });
      // Wait for the app shell to render, never a fixed sleep.
      await page.waitForSelector("main, [role='main']", { timeout: 15000 });
      const actual = await page.evaluate(() => window.location.hash);
      record.actual_route = actual || "#/";
      const landed = actual === route || (route === "#/" && (actual === "" || actual === "#/"));
      if (!landed) throw new Error(`expected ${route}, landed on ${actual || "(empty)"}`);
      if (pageErrors.length > 0) throw new Error(`pageerror: ${pageErrors.join("; ")}`);
      const file = path.join(outDir, artifactName(item.id));
      await page.screenshot({ path: file });
      record.result = "captured";
      record.artifact = file;
      record.sha256 = crypto.createHash("sha256").update(fs.readFileSync(file)).digest("hex");
    } catch (error) {
      record.result = "failed";
      record.error = error.message.split("\n")[0];
      if (record.actual_route === null) {
        record.actual_route = await page.evaluate(() => window.location.hash).catch(() => null);
      }
    }
  }
  await browser.close();
}

records.sort((a, b) => a.id.localeCompare(b.id, "en", { numeric: true }));
const metadataPath = path.join(outDir, "screenshots-metadata.jsonl");
fs.writeFileSync(metadataPath, records.map((r) => JSON.stringify(r)).join("\n") + "\n");
const counts = {};
for (const r of records) counts[r.result] = (counts[r.result] ?? 0) + 1;
console.log(
  `SCREENSHOT verdict: ${JSON.stringify(counts)} browser=${args.browser} locale=${args.locale} ` +
  `theme=${args.theme} viewport=${args.viewport} shard=${args.shard ?? "-"} id=${args.id ?? "all"}`,
);
console.log(`metadata: ${metadataPath} (screenshots are evidence of rendering only, not a scenario pass)`);
for (const r of records.filter((r) => r.result === "failed" || r.result === "unsupported").slice(0, 10)) {
  console.log(`  ${r.result} ${r.id} (${r.task}): ${r.error}`);
}
if (counts.failed) process.exit(1);
if (counts.unsupported) process.exit(3);
process.exit(0);
