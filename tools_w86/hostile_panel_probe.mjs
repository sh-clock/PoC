#!/usr/bin/env node
/* W86-d: the hostile SH1X.cameras GLBs against the camtrack panel (JS) */
import { chromium } from 'playwright';
import { resolve, dirname, join } from 'path';
import { fileURLToPath } from 'url';

const here = dirname(fileURLToPath(import.meta.url));
const HTML = 'file://' + resolve(here, '../tools/camtrack.html');
const DIR = resolve(here, 'hostile');
const rooms = ['h1_no_block', 'h2_empty_block', 'h3_zone_only', 'h3b_zone_only_nokey',
               'h4_lying_counts', 'h5_mixed_order', 'h6_bad_entries'];

const browser = await chromium.launch();
const page = await browser.newPage();
const errors = [];
page.on('pageerror', e => errors.push(String(e)));
page.on('console', m => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
await page.goto(HTML);
await page.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
for (const r of rooms) {
  const errs0 = errors.length;
  await page.setInputFiles('#file-gltf', join(DIR, r + '.glb'));
  /* the load is async (the GLTFLoader parse) — wait for the ACTIVE file
   * to become the newly loaded room before reading the panel state   */
  await page.waitForFunction(
    `window.__camtrack.activeFile && window.__camtrack.activeFile.endsWith('${r}.glb')`,
    { timeout: 15000 });
  let out;
  try {
    out = await page.evaluate(() => {
      const btn = document.getElementById('btn-gamecam');
      const cams = window.__camtrack.gameCameras();
      return {
        btnDisabled: btn.disabled,
        btnTitle: btn.title,
        hasCams: !!cams,
        faN: cams && cams.fixedAngles ? cams.fixedAngles.length : (cams ? 'NO KEY' : null),
        zcN: cams && cams.zoneCameras ? cams.zoneCameras.length : (cams ? 'NO KEY' : null),
        roomFixAngCount: cams ? cams.roomFixAngCount : null
      };
    });
  } catch (e) { out = { evalError: String(e) }; }
  /* open the panel and inspect the rows (only when enabled) */
  let menu = null;
  if (!out.btnDisabled) {
    await page.click('#btn-gamecam');
    await page.waitForTimeout(200);
    try {
      menu = await page.evaluate(() => {
        const m = document.getElementById('gamecam-menu');
        return {
          nItems: m.querySelectorAll('.ta-item').length,
          nHeads: m.querySelectorAll('.ta-head').length,
          heads: [...m.querySelectorAll('.ta-head')].map(h => h.textContent.replace(/\s+/g, ' ').trim()),
          classes: [...m.querySelectorAll('.ta-item')].map(b => b.className),
          texts: [...m.querySelectorAll('.ta-item')].map(b => b.textContent.replace(/\s+/g, ' ').trim()),
          /* W87-H: each header must carry ITS OWN RUN's count (a hostile
           * interleaved list renders several FIXED/PREVIEW headers; the
           * number in each = the contiguous run's size, never the total).
           * runCounts[i] = the '(N)' parsed out of header i.             */
          runCounts: [...m.querySelectorAll('.ta-head')]
            .map(h => (h.textContent.match(/\((\d+)\)/) || [])[1])
        };
      });
    } catch (e) { menu = { evalError: String(e) }; }
    await page.click('body');
  }
  console.log(JSON.stringify({ room: r, out, menu, newErrors: errors.slice(errs0) }));
}
console.log('TOTAL PAGE ERRORS:', errors.length, errors.join(' | ') || '(none)');
await browser.close();
