#!/usr/bin/env node
/* W86-d consumer audit probe: the Game cameras panel as the owner sees it.
 * Loads a room with BOTH classes (ER0201: 1 true FIX_ANG + 3 chase previews),
 * opens the panel, and records the DOM/computed-style evidence + a screenshot. */
import { chromium } from 'playwright';
import { resolve, dirname } from 'path';
import { fileURLToPath } from 'url';

const here = dirname(fileURLToPath(import.meta.url));
const HTML = 'file://' + resolve(here, process.argv[2] ?? '../tools/camtrack.html');
const GLB = resolve(here, process.argv[3] ?? '../glbs_v33/ER0201.glb');

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
await page.goto(HTML);
await page.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
await page.setInputFiles('#file-gltf', GLB);
await page.waitForFunction('window.__camtrack.loadedFiles.length === 1');
await page.click('#btn-gamecam');
await page.waitForTimeout(300);
const info = await page.evaluate(() => {
  const menu = document.getElementById('gamecam-menu');
  const items = [...menu.querySelectorAll('.ta-item')];
  const btn = document.getElementById('btn-gamecam');
  const item = items[0];
  const cs = item ? getComputedStyle(item) : null;
  const mcs = getComputedStyle(menu);
  const rect = menu.getBoundingClientRect();
  const btnRect = btn.getBoundingClientRect();
  return {
    nItems: items.length,
    itemTexts: items.map(b => b.textContent.trim().replace(/\s+/g, ' ')),
    itemClasses: items.map(b => b.className),
    firstItemStyle: cs ? {
      background: cs.background, border: cs.border, padding: cs.padding,
      display: cs.display, width: cs.width, position: cs.position,
      color: cs.color
    } : null,
    menuPosition: mcs.position,
    menuRect: { x: rect.x, y: rect.y, w: rect.width, h: rect.height },
    btnRect: { x: btnRect.x, y: btnRect.y, w: btnRect.width, bottom: btnRect.bottom },
    menuOverlays: mcs.position === 'absolute' || mcs.position === 'fixed',
    panelScrollPushed: rect.y > btnRect.bottom  /* static div pushes content */
  };
});
console.log(JSON.stringify(info, null, 1));
const btn = await page.$('#btn-gamecam');
const menu = await page.$('#gamecam-menu');
const r1 = await btn.boundingBox(), r2 = await menu.boundingBox();
const clip = { x: Math.min(r1.x, r2.x) - 4, y: Math.min(r1.y, r2.y) - 4,
  width: Math.max(r1.x + r1.width, r2.x + r2.width) - Math.min(r1.x, r2.x) + 8,
  height: Math.max(r1.y + r1.height, r2.y + r2.height) - Math.min(r1.y, r2.y) + 8 };
await page.screenshot({ path: resolve(here, process.argv[4] ?? 'panel_probe.png'), clip });
await browser.close();
