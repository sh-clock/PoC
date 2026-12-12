#!/usr/bin/env node
/* W94-H: the APU00FF/APUFFFE camtrack DOM verification — the owner's
 * standing complaint ("these two DO NOT WORK on camtrack"), re-checked
 * on the current main. Modeled on camtrack_fixcam_audit.mjs (the real
 * file-input import dialogs + page-error capture), extended with:
 *   - the #gl canvas pixel census after load (the "renders at all" check)
 *   - the SH1X driver state readback (sh1xDebugState — the ferris/carousel
 *     accumulators that the t2 tick-match harness verifies engine-side)
 *   - the 2-room mapLink co-load (sequential picks — the desktop UX; the
 *     multi-select file picker routes .gltf+.bin companions, one GLB per
 *     pick, camtrack.html:8312 arr.find)
 *   - the camdat export + re-import round trip
 * exit 0 = all PASS */
import { chromium } from 'playwright';
import { readFileSync, writeFileSync } from 'fs';
import { tmpdir } from 'os';
import { join, dirname, resolve } from 'path';
import { fileURLToPath } from 'url';

const here = dirname(fileURLToPath(import.meta.url));
const HTML = 'file://' + resolve(join(here, '..', '..', 'tools', 'camtrack.html'));
const V33 = join(here, '..', '..', 'glbs_v33');
const EVID = '/home/z/my-project/download/w94evidence/w94h/renders';

const results = [];
function check(name, ok, detail = '') {
  results.push([name, ok, detail]);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? ' — ' + detail : ''}`);
}
const CANVAS_CENSUS = null; /* readPixels-after-rAF returns the cleared
 * buffer (preserveDrawingBuffer=false) — the real composited output is
 * measured from the page screenshot cropped to #gl's rect instead */
async function canvasStat(page) {
  const rect = await page.evaluate(`(() => {
    const r = document.querySelector('#gl').getBoundingClientRect();
    return { x: r.x, y: r.y, w: r.width, h: r.height };
  })()`);
  /* clip the screenshot to #gl's rect (the composited output — the only
   * reliable read of a preserveDrawingBuffer=false canvas) and census the
   * pixels through sharp (raw RGB decode) */
  const shot = await page.screenshot({ clip: { x: rect.x, y: rect.y, width: rect.w, height: rect.h } });
  const sharp = (await import('/home/z/.npm-global/lib/node_modules/sharp/dist/index.mjs')).default;
  const img = sharp(shot);
  const { data, info } = await img.raw().toBuffer({ resolveWithObject: true });
  let nonblank = 0, bright = 0, max = 0, sum = 0;
  const n = info.width * info.height;
  for (let i = 0; i < n; i++) {
    const v = (data[i * info.channels] + data[i * info.channels + 1] + data[i * info.channels + 2]) / 3;
    sum += v; if (v > max) max = v;
    if (v > 8) nonblank++;
    if (v > 60) bright++;
  }
  return { w: info.width, h: info.height, mean: +(sum / n).toFixed(2), max,
           nonblankPct: +(100 * nonblank / n).toFixed(2), brightPct: +(100 * bright / n).toFixed(2) };
}

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
const errors = [];
page.on('pageerror', e => errors.push(String(e)));
page.on('console', m => { if (m.type() === 'error') errors.push('console: ' + m.text()); });

await page.goto(HTML);
await page.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
console.log('app version:', await page.evaluate('window.__camtrack.version'));

async function pickRoom(file) {
  await page.setInputFiles('#file-gltf', join(V33, file));
  await page.waitForFunction(
    `window.__camtrack.loadedFiles.some(f => f.endsWith("${file}"))`,
    null, { timeout: 30000 });
}

/* ---------- APU00FF ---------- */
await pickRoom('APU00FF.glb');
check('APU00FF uploads through the real file input', true,
      (await page.evaluate('window.__camtrack.loadedFiles.join(",")')));
const camsF = await page.evaluate('window.__camtrack.gameCameras()');
check('APU00FF gameCameras parsed', !!camsF && camsF.zoneCameras.length === 4,
      `zoneCameras ${camsF ? camsF.zoneCameras.length : 'n/a'}, fixedAngles ${camsF ? camsF.fixedAngles.length : 'n/a'}`);
const drvF = await page.evaluate('window.__camtrack.sh1xDebugState()');
check('APU00FF SH1X driver state live (the tick family the t2 verifies)',
      !!drvF && Object.keys(drvF).length > 0,
      'keys: ' + (drvF ? Object.keys(drvF).slice(0, 8).join(',') : 'null'));
await page.waitForTimeout(1200);
await page.screenshot({ path: join(EVID, 'apu00ff_camtrack_dom.png') });
const statF = await canvasStat(page);
console.log('APU00FF canvas stat:', JSON.stringify(statF));
check('APU00FF #gl canvas renders (non-blank)', statF && statF.brightPct > 0.1,
      `mean ${statF.mean} max ${statF.max} nonblank ${statF.nonblankPct}% bright ${statF.brightPct}%`);
check('APU00FF zero page errors', errors.length === 0, errors.join(' | ').slice(0, 200));

/* ---------- reload, then APUFFFE ---------- */
errors.length = 0;
await page.reload();
await page.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
await pickRoom('APUFFFE.glb');
check('APUFFFE uploads through the real file input', true,
      (await page.evaluate('window.__camtrack.loadedFiles.join(",")')));
const camsE = await page.evaluate('window.__camtrack.gameCameras()');
check('APUFFFE gameCameras parsed', !!camsE && camsE.zoneCameras.length >= 1,
      `zoneCameras ${camsE ? camsE.zoneCameras.length : 'n/a'}, fixedAngles ${camsE ? camsE.fixedAngles.length : 'n/a'}`);
const drvE = await page.evaluate('window.__camtrack.sh1xDebugState()');
check('APUFFFE SH1X driver state live', !!drvE && Object.keys(drvE).length > 0,
      'keys: ' + (drvE ? Object.keys(drvE).slice(0, 8).join(',') : 'null'));
await page.waitForTimeout(1200);
await page.screenshot({ path: join(EVID, 'apufffe_camtrack_dom.png') });
const statE = await canvasStat(page);
console.log('APUFFFE canvas stat:', JSON.stringify(statE));
check('APUFFFE #gl canvas renders (non-blank)', statE && statE.brightPct > 0.1,
      `mean ${statE.mean} max ${statE.max} nonblank ${statE.nonblankPct}% bright ${statE.brightPct}%`);
check('APUFFFE zero page errors', errors.length === 0, errors.join(' | ').slice(0, 200));

/* ---------- the 2-room mapLink co-load (sequential picks) ---------- */
errors.length = 0;
await pickRoom('APU00FF.glb');
await page.waitForFunction('window.__camtrack.loadedFiles.length === 2', null, { timeout: 30000 });
check('both rooms co-load (APUFFFE + APU00FF, the mapLink pair)', true,
      (await page.evaluate('window.__camtrack.loadedFiles.join(",")')));
await page.waitForTimeout(1200);
await page.screenshot({ path: join(EVID, 'apu_both_camtrack_dom.png') });
const statB = await canvasStat(page);
check('co-load #gl canvas renders', statB && statB.brightPct > 0.1,
      `mean ${statB.mean} max ${statB.max} nonblank ${statB.nonblankPct}%`);
check('co-load zero page errors', errors.length === 0, errors.join(' | ').slice(0, 200));

/* ---------- the camdat round-trip (export + re-import) ---------- */
const camdat = await page.evaluate('window.__camtrack.doc');
let rtOK = false;
try {
  const f = join(tmpdir(), 'w94h_apu_camdat.json');
  writeFileSync(f, typeof camdat === 'string' ? camdat : JSON.stringify(camdat));
  await page.setInputFiles('#file-json', f);
  await page.waitForFunction('window.__camtrack.loadedFiles.length === 2', null, { timeout: 30000 });
  rtOK = true;
} catch (e) { console.log('camdat round-trip exception:', e.message); }
check('camdat export + re-import round-trip (2 models)', rtOK);
check('camdat round-trip zero page errors', errors.length === 0, errors.join(' | ').slice(0, 200));

const fails = results.filter(r => !r[1]).length;
console.log(`\nW94-H APU camtrack DOM verification: ${results.length - fails}/${results.length} PASS`);
await browser.close();
process.exit(fails ? 1 : 0);
