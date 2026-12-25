import { chromium } from '@playwright/test';
import fs from 'node:fs';
const slugs = JSON.parse(fs.readFileSync('docs/fe03/slugs.json','utf8'));
const checkRoutes = ['','about','docs','sources','legal/privacy','legal/terms','login','register','verify-email','forgot-password','onboarding','learn','market','search','companies','peers','assistant','account','settings','admin','workspace'];
const browser = await chromium.launch();
let n=0; const errors=[];
for (const [name,width,height] of [['desktop',1440,900],['phone',400,844]]) {
  const page = await browser.newPage({ viewport:{width,height} });
  page.on('pageerror', e=>errors.push(name+': '+e.message));
  for (const slug of slugs) {
    await page.goto(`http://127.0.0.1:4173/#/workspace/${slug}`, {waitUntil:'domcontentloaded'}).catch(()=>{});
    await page.waitForTimeout(700);
    await page.screenshot({path:`docs/fe04/screenshots/${name}-ws-${slug}.png`}); n++;
  }
  for (const r of checkRoutes) {
    await page.goto(`http://127.0.0.1:4173/#/${r}`, {waitUntil:'domcontentloaded'}).catch(()=>{});
    await page.waitForTimeout(900);
    await page.screenshot({path:`docs/fe04/screenshots/${name}-check-${r.replaceAll('/','-')||'landing'}.png`}); n++;
  }
  await page.close();
}
await browser.close();
console.log('captured',n,'pageerrors',errors.length, errors.slice(0,5));
