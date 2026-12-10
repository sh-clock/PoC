#!/usr/bin/env node
/* camtrack_modelenv_rebind_audit.mjs — W92-c: the V45 G4-F1 (#342) gate.
 *
 * Provenance: the camtrack_modelswitch_audit (W89-h) asserts the SHView
 * ACTIVE-MODEL follow + the waterPlaneY reset, but NOT the SHUI env re-bind
 * after a model switch — which is exactly what #342 (audit-v45/
 * camtrack-model-env) fixes: setActiveModel never re-bound the panel's env
 * to the newly active model, so the next panel interaction (syncModel ->
 * writeEnvToModel) wrote the PREVIOUS model's env into the active model's
 * models[].env (camdat corruption, autosaved).
 *
 * Repro room pair (both carry authored env pairs, neither is dark-trackless
 * so the v41 first-impression Effects-Off never engages):
 *   HP0003.glb  authored pair [2,2] (SH1X.env presetIdx0/1)
 *   THR05FE.glb authored pair [1,1]
 *
 * usage: node camtrack_modelenv_rebind_audit.mjs [camtrack.html] [glbsRoot]
 *   defaults: ../../tools/camtrack.html and ../../glbs_v33
 * exit:  0 all PASS, 1 any FAIL
 */
import { chromium } from 'playwright';
import { resolve, dirname, join } from 'path';
import { fileURLToPath } from 'url';

const here = dirname(fileURLToPath(import.meta.url));
const HTML = 'file://' + resolve(process.argv[2] ?? join(here, '../../tools/camtrack.html'));
const ROOT = resolve(process.argv[3] ?? join(here, '../../glbs_v33'));
const GLB_A = ROOT + '/HP0003.glb';    /* authored env pair [2,2] */
const GLB_B = ROOT + '/THR05FE.glb';   /* authored env pair [1,1] */
const PAIR_A = [2, 2], PAIR_B = [1, 1];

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

const docEntry = (file) => window.__camtrack.rawDoc.models.find(m => m.file === file);

/* --- 1. load HP0003 (A) then THR05FE (B): B registers LAST, so the SHUI
 *     panel env binding must reflect B (the registration ladder is the
 *     only pre-#342 binder) --- */
await page.setInputFiles('#file-gltf', GLB_A);
await page.waitForFunction('window.__camtrack.loadedFiles.length === 1');
await page.waitForTimeout(400);
const eA = await page.evaluate(docEntry, 'HP0003.glb');
const pairA0 = await page.evaluate(() => [window.SHView.V.envPair0, window.SHView.V.envPair1]);
console.log('after A=HP0003 load:', JSON.stringify({ envPair: eA.env && eA.env.pair, live: pairA0 }));
check('A registration: HP0003 authored env.pair [2,2] in the doc', JSON.stringify(eA.env.pair) === JSON.stringify(PAIR_A),
  'env.pair ' + JSON.stringify(eA.env.pair));

await page.setInputFiles('#file-gltf', GLB_B);
await page.waitForFunction('window.__camtrack.loadedFiles.length === 2');
await page.waitForTimeout(500);
const eB = await page.evaluate(docEntry, 'THR05FE.glb');
const pairB0 = await page.evaluate(() => [window.SHView.V.envPair0, window.SHView.V.envPair1]);
console.log('after B=THR05FE load:', JSON.stringify({ envPair: eB.env && eB.env.pair, live: pairB0 }));
check('B registration: THR05FE authored env.pair [1,1] in the doc', JSON.stringify(eB.env.pair) === JSON.stringify(PAIR_B),
  'env.pair ' + JSON.stringify(eB.env.pair));
check('B registration (last-loaded binds the panel): live pair == B', JSON.stringify(pairB0) === JSON.stringify(PAIR_B),
  'live ' + JSON.stringify(pairB0));

/* --- 2. switch back to HP0003 via the Models panel row (the #342 path:
 *     setActiveModel) --- */
await page.evaluate(() => {
  const row = [...document.querySelectorAll('#models-list .model-row')]
    .find(r => r.textContent.includes('HP0003'));
  row.click();
});
await page.waitForTimeout(500);
const st2 = await page.evaluate(() => ({
  active: window.__camtrack.activeFile,
  shActive: window.SHView.V.activeModel,
  live: [window.SHView.V.envPair0, window.SHView.V.envPair1]
}));
console.log('after Models-panel switch to HP0003:', JSON.stringify(st2));
check('model switch: state.activeFile == HP0003.glb', st2.active === 'HP0003.glb', st2.active);
check('#342 FIX: the SHUI env RE-BINDS to the active model (live pair [2,2], not the previous model\'s [1,1])',
  JSON.stringify(st2.live) === JSON.stringify(PAIR_A), 'live ' + JSON.stringify(st2.live));

/* --- 3. the corruption probe: a plain World&Weather panel interaction
 *     (the PSX toggle, twice, restoring the state) fires syncModel() ->
 *     writeEnvToModel(active) — pre-#342 this wrote B's stale pair into
 *     HP0003's models[].env --- */
const psx0 = await page.evaluate(() => document.querySelector('#tgl-psx').checked);
for (let i = 0; i < 2; i++) {
  await page.evaluate(() => {
    const t = document.querySelector('#tgl-psx');
    t.checked = !t.checked;
    t.dispatchEvent(new Event('change', { bubbles: true }));
  });
  await page.waitForTimeout(250);
}
const eA2 = await page.evaluate(docEntry, 'HP0003.glb');
const psx1 = await page.evaluate(() => document.querySelector('#tgl-psx').checked);
console.log('after 2x PSX toggle (syncModel fired):', JSON.stringify({ envPair: eA2.env && eA2.env.pair }));
check('#342 FIX: the panel touch does NOT corrupt the active model — HP0003 env.pair stays [2,2]',
  JSON.stringify(eA2.env.pair) === JSON.stringify(PAIR_A),
  'env.pair ' + JSON.stringify(eA2.env.pair) + ' (pre-fix: [1,1] = THR05FE\'s)');
check('PSX toggle restored (probe is side-effect-free)', psx0 === psx1, `psx ${psx0} -> ${psx1}`);

const eB2 = await page.evaluate(docEntry, 'THR05FE.glb');
check('the OTHER model (THR05FE) env untouched [1,1]', JSON.stringify(eB2.env.pair) === JSON.stringify(PAIR_B),
  'env.pair ' + JSON.stringify(eB2.env.pair));

check('NO page errors', errors.length === 0, errors.join(' | '));
await browser.close();

const nPass = results.filter(r => r[1]).length;
console.log(`\nmodelenv rebind audit: ${nPass}/${results.length} PASS`);
process.exit(nPass === results.length ? 0 : 1);
