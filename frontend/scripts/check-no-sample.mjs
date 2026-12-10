/**
 * No-sample-data build check (Sohail's correction, 2026-12-10): no sample
 * data anywhere in the app. Fails the build when any file under
 * frontend/src/, packages/i18n/src/ or frontend/e2e/ contains the word
 * "sample" (any case), a reference to a sample file or flag, or one of the
 * brief's section-5 numbers. Unit-test fixtures use synthetic numbers only
 * and never import app code, so they stay clear of this list; the check
 * covers them too, so a fixture must never reuse a brief number.
 *
 * Run as part of `npm run build`, before `vite build`.
 */
import { readdir, readFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const rootDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const scanDirs = [
  path.join(rootDir, "frontend", "src"),
  path.join(rootDir, "packages", "i18n", "src"),
  path.join(rootDir, "frontend", "e2e"),
];

// The word "sample" in any case, the sample file/flag names, and the
// brief's section-5 numbers (prices, market caps, P/E, EPS growth, fair
// values). Numbers use lookarounds so "4.14" does not match a version like
// 4.14.1. Left out on purpose: the analyst counts (21/3/13/2) and the
// scores (68/78/93) — genuinely generic small integers that appear in
// ordinary text, so forbidding them would false-positive on real content.
const FORBIDDEN = [
  /\bsample\b/i,
  /sample\.json/,
  /VITE_DEMO_SAMPLE/,
  /(?<![\d.])313\.42(?![\d.])/,
  /(?<![\d.])428\.15(?![\d.])/,
  /(?<![\d.])152\.30(?![\d.])/,
  /(?<![\d.])248\.90(?![\d.])/,
  /(?<![\d.])204\.41(?![\d.])/,
  /(?<![\d.])356\.70(?![\d.])/,
  /(?<![\d.])36\.0(?![\d.])/,
  /(?<![\d.])35\.2(?![\d.])/,
  /(?<![\d.])24\.8(?![\d.])/,
  /(?<![\d.])14\.6(?![\d.])/,
  /(?<![\d.])38\.5(?![\d.])/,
  /(?<![\d.])19\.3(?![\d.])/,
  /(?<![\d.])32\.3(?![\d.])/,
  /(?<![\d.])18\.9(?![\d.])/,
  /(?<![\d.])6\.1(?![\d.])/,
  /(?<![\d.])12\.4(?![\d.])/,
  /(?<![\d.])41\.2(?![\d.])/,
  /(?<![\d.])9\.8(?![\d.])/,
  /(?<![\d.])268(?![\d.])/,
  /(?<![\d.])304(?![\d.])/,
  /(?<![\d.])341(?![\d.])/,
  /(?<![\d.])4574034(?![\d.])/,
  /(?<![\d.])3180000(?![\d.])/,
  /(?<![\d.])367000(?![\d.])/,
  /(?<![\d.])702000(?![\d.])/,
  /(?<![\d.])2140000(?![\d.])/,
  /(?<![\d.])172000(?![\d.])/,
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
for (const dir of scanDirs) {
  for await (const file of walk(dir)) {
    const text = await readFile(file, "utf8");
    for (const pattern of FORBIDDEN) {
      if (pattern.test(text)) {
        console.error(
          `check-no-sample: FAIL — ${path.relative(rootDir, file)} matches ${pattern}`,
        );
        failed = true;
      }
    }
  }
}

if (failed) {
  console.error("check-no-sample: app source contains sample data. Build failed.");
  process.exit(1);
}
console.log("check-no-sample: OK — no sample data in app source.");
