#!/usr/bin/env node
/* camtrack_modelswitch_audit.mjs — W89-h: the model-switch stale-state gate.
 *
 * Provenance: the W89-h logic audit's probe for the model-switch class —
 * the SHView engine view must follow the ACTIVE model (SHView.setActive),
 * the DR water plane must reset with the room, and the automation-surface
 * setWeatherTarget must refuse the out-of-domain values (the C CLI's own
 * domain). Also re-verifies the W88 weather compile gate on a real GLB.
 *
 * usage: node camtrack_modelswitch_audit.mjs [camtrack.html] [glbsRoot]
 *   (defaults resolve like the sibling tests: ../../tools/camtrack.html and
 *    ../../glbs_v33 relative to this file; needs DR0000, SU0203, ERFCFC)
 * exit:  0 all PASS, 1 any FAIL
 */
import { chromium } from 'playwright';
import { resolve, dirname, join } from 'path';
import { fileURLToPath } from 'url';

const here = dirname(fileURLToPath(import.meta.url));
const HTML = 'file://' + resolve(process.argv[2] ?? join(here, '../../tools/camtrack.html'));
const ROOT = resolve(process.argv[3] ?? join(here, '../../glbs_v33'));
const GLB_DR = ROOT + '/DR0000.glb';
const GLB_SU = ROOT + '/SU0203.glb';
const GLB_ER = ROOT + '/ERFCFC.glb';

/* Asserts:
 *   1. SHView.V.activeModel follows the ACTIVE model (registerModel was the
 *      only writer before W89-h — a switch back to an earlier-loaded model
 *      left the faithful RT / per-vertex engine pass on the LAST-LOADED
 *      model);
 *   2. SHView.V.env.waterPlaneY resets on switch away from a water room
 *      (sh1xDrWaterFxUpdate only writes it for waterZones rooms);
 *   3. the W88 weather gate: {f17:6, particleCompile:none} boots 0 particles
 *      (ERFCFC), a rain room boots rain (DR0000 f17=5, compile rain);
 *   4. the automation-surface setWeatherTarget refuses out-of-domain values
 *      (the C CLI's own 0..8 domain — no -1 -> D0B18(0) boot-recipe clobber).
 */

const results = [];
function check(name, ok, detail = '') {
  results.push([name, ok, detail]);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? ' — ' + detail : ''}`);
}

const browser = await chromium.launch();
const page = await browser.newPage();
const errors = [];
page.on('pageerror', e => errors.push(String(e)));
page.on('console', m => { if (m.type() === 'error') errors.push('console: ' + m.text()); });

await page.goto(HTML);
await page.waitForFunction('window.__camtrack && window.__camtrack.ready === true');

/* --- 1. load DR0000 then SU0203 (one GLB per picker action — loadModelFiles
 *     takes ONE .glb per invocation; a multi-select is the .gltf+bin+textures
 *     companion flow) --- */
await page.setInputFiles('#file-gltf', GLB_DR);
await page.waitForFunction('window.__camtrack.loadedFiles.length === 1');
await page.waitForTimeout(300);
await page.setInputFiles('#file-gltf', GLB_SU);
await page.waitForFunction('window.__camtrack.loadedFiles.length === 2');
await page.waitForTimeout(400);

let st = await page.evaluate(() => ({
  active: window.__camtrack.activeFile,
  shActive: window.SHView.V.activeModel,
  waterPlaneY: window.SHView.V.env.waterPlaneY,
  snowOn: window.SHView.V.snow.snowEnable,
  rainOn: window.SHView.V.snow.rainEnable,
  rainInt: window.SHView.V.snow.rainIntensity
}));
console.log('after DR0000+SU0203 load:', JSON.stringify(st));
check('boot: last-loaded == active (registerModel)', st.active === 'SU0203.glb' && st.shActive === 'SU0203.glb',
  `active ${st.active} shActive ${st.shActive}`);
check('boot: the LAST room (SU0203, f17=0 no compile gate) boots weather none',
  st.rainOn === 0 && st.snowOn === 0, `snowOn ${st.snowOn} rainOn ${st.rainOn} rainInt ${st.rainInt}`);
check('waterPlaneY after the loaded room changed DR0000 -> SU0203 (no water) is RESET (-1e9)',
  st.waterPlaneY <= -1e8, `waterPlaneY = ${st.waterPlaneY} (DR0000 zone plane = -0.5)`);

/* --- 2. switch back to DR0000 via the Models panel row --- */
const row = await page.$('#models-list .model-row');   /* first row = DR0000 */
await row.click();
await page.waitForTimeout(400);
let st2 = await page.evaluate(() => ({
  active: window.__camtrack.activeFile,
  shActive: window.SHView.V.activeModel,
  waterPlaneY: window.SHView.V.env.waterPlaneY,
  nModels: window.SHView.V.models.size
}));
console.log('after Models-panel switch to DR0000:', JSON.stringify(st2));
check('model switch: state.activeFile == DR0000', st2.active === 'DR0000.glb', st2.active);
check('model switch: SHView.V.activeModel FOLLOWS the active model',
  st2.shActive === 'DR0000.glb', `shActive ${st2.shActive}`);

/* --- 3. the W88 gate on a {f17:6,none} room (fresh page) --- */
const p2 = await browser.newPage();
p2.on('pageerror', e => errors.push('p2: ' + e));
await p2.goto(HTML);
await p2.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
await p2.setInputFiles('#file-gltf', GLB_ER);
await p2.waitForFunction('window.__camtrack.loadedFiles.length === 1');
await p2.waitForTimeout(300);
const er = await p2.evaluate(() => ({
  gateFn: typeof sh1xBootRecipeGated,
  boot: (() => { const e = window.SHView.V.models.get('ERFCFC.glb').hooks.getRoomEnv();
                 return sh1xBootRecipeGated(e); })(),
  snowOn: window.SHView.V.snow.snowEnable,
  rainOn: window.SHView.V.snow.rainEnable
}));
console.log('ERFCFC {f17:6,none}:', JSON.stringify(er));
check('W88 gate: helper in CLASSIC scope, typeof function', er.gateFn === 'function');
check('W88 gate: {f17:6, particleCompile:none} boots 0 (no rain-in-Nowhere)',
  er.boot && er.boot.boot === 0 && er.rainOn === 0 && er.snowOn === 0,
  `boot ${er.boot && er.boot.boot}/${er.boot && er.boot.raw} rainOn ${er.rainOn}`);
await p2.close();

check('NO page errors', errors.length === 0, errors.join(' | '));
await browser.close();

/* --- 4. the __camtrack.setWeatherTarget(-1) automation twin (fresh page,
 *     DR0000 alone: f17=5 + compile rain -> the gated boot recipe is RAIN) --- */
const browser2 = await chromium.launch();
const p3 = await browser2.newPage();
const errs3 = [];
p3.on('pageerror', e => errs3.push(String(e)));
/* ?envpair makes it a URL-param session — the v41 first-impression rule
 * (the dark-trackless-room Effects-Off auto-engage) steps aside, so the
 * room's OWN gated boot recipe (5 = rain) survives the load */
await p3.goto(HTML + '?envpair=6,3');
await p3.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
await p3.setInputFiles('#file-gltf', GLB_DR);
await p3.waitForFunction('window.__camtrack.loadedFiles.length === 1');
await p3.waitForTimeout(400);
const before = await p3.evaluate(() => ({ rain: window.SHView.V.snow.rainEnable, cur: window.SHView.V.snow.weatherCurrent >>> 0 }));
const r = await p3.evaluate(() => window.__camtrack.setWeatherTarget(-1));
const after = await p3.evaluate(() => ({ rain: window.SHView.V.snow.rainEnable, cur: window.SHView.V.snow.weatherCurrent >>> 0 }));
console.log('DR0000 alone (boot recipe 5 = rain):', JSON.stringify(before),
  '-> setWeatherTarget(-1) =', r, '->', JSON.stringify(after));
check('boot: DR0000 (f17=5, compile rain) boots RAIN (no effects-off override)',
  before.rain === 1 && !(await p3.evaluate('window.SHUI.effectsOff')), `rainEnable ${before.rain}`);
check('setWeatherTarget(-1) REFUSED (no D0B18(0) clobber of the boot recipe)',
  r === 0 && after.rain === 1 && after.cur === before.cur,
  `ret ${r} rain ${after.rain} current ${before.cur}->${after.cur}`);
check('NO page errors (p3)', errs3.length === 0, errs3.join(' | '));
await browser2.close();

const nPass = results.filter(r => r[1]).length;
console.log(`\nmodelswitch audit: ${nPass}/${results.length} PASS`);
process.exit(nPass === results.length ? 0 : 1);
