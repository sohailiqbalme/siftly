/**
 * No-sample-data build check (Sohail's correction, 2026-12-10): no sample
 * data anywhere in the app. Fails the build when any file under src/
 * contains the word "sample" (any case), a reference to a sample file or
 * flag, or one of the brief's section-5 numbers. Unit-test fixtures use
 * synthetic numbers only and never import app code, so they stay clear of
 * this list; the check covers them too, so a fixture must never reuse a
 * brief number.
 *
 * Run as part of `npm run build`, before `vite build`.
 */
import { readdir, readFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const srcDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "src");

// The word "sample" in any case, the sample file/flag names, and the
// brief's section-5 numbers (prices, market caps, percentages, counts).
// Numbers use lookarounds so "4.14" does not match a version like 4.14.1.
const FORBIDDEN = [
  /\bsample\b/i,
  /sample\.json/,
  /VITE_DEMO_SAMPLE/,
  /(?<![\d.])313\.42(?![\d.])/,
  /(?<![\d.])4574034(?![\d.])/,
  /(?<![\d.])65\.16(?![\d.])/,
  /(?<![\d.])25\.36(?![\d.])/,
  /(?<![\d.])9\.48(?![\d.])/,
  /(?<![\d.])8\.56(?![\d.])/,
  /(?<![\d.])7\.42(?![\d.])/,
  /(?<![\d.])4\.14(?![\d.])/,
];

async function* walk(dir) {
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) yield* walk(full);
    else yield full;
  }
}

let failed = false;
for await (const file of walk(srcDir)) {
  const text = await readFile(file, "utf8");
  for (const pattern of FORBIDDEN) {
    if (pattern.test(text)) {
      console.error(`check-no-sample: FAIL — ${path.relative(srcDir, file)} matches ${pattern}`);
      failed = true;
    }
  }
}

if (failed) {
  console.error("check-no-sample: app source contains sample data. Build failed.");
  process.exit(1);
}
console.log("check-no-sample: OK — no sample data in app source.");
