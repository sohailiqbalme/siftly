import { chromium } from '@playwright/test';
import fs from 'node:fs';
const surfaces = JSON.parse(fs.readFileSync('docs/fe03/slugs.json','utf8'));
const browser = await chromium.launch();
for (const [name,width,height] of [['desktop',1440,900],['phone',400,844]]) {
  const page = await browser.newPage({ viewport:{width,height} });
  for (const slug of surfaces) {
    await page.goto(`http://127.0.0.1:4173/#/workspace/${slug}`, {waitUntil:'networkidle'}).catch(()=>{});
    await page.waitForTimeout(120);
    await page.screenshot({path:`docs/fe03/screenshots/${name}-${slug}.png`});
  }
  await page.close();
}
await browser.close();
console.log('done', surfaces.length*2);
