#!/usr/bin/env node
/* camtrack_drwater_floor_audit.mjs — W92-c: the V45 G7-F1 (#343) gate.
 *
 * Provenance: the DR water floor (the WATERLIVE floor material swap,
 * sh1xDrWaterFloorSwap) never rendered — sh1xDrWaterFxUpdate read shMats
 * off the three.loaded LOADER record (which never carries shMats; it
 * lives only on the SHView V.models record), so the floor liveMat's
 * uRoomDepth stayed null -> WATERLIVE_FRAG roomD=0 < 20.03125 discarded
 * EVERY fragment. #343 re-targets the read at SV.V.models (the same
 * record the floor swap itself uses).
 *
 * Room: DR01FE.glb (envEffects.effectTexFlag === 'WaterRefract' +
 * waterRefract payload + waterZones + the DWAVE_pal0 floor material).
 *
 * usage: node camtrack_drwater_floor_audit.mjs [camtrack.html] [glbsRoot] [outDir]
 *   defaults: ../../tools/camtrack.html, ../../glbs_anim, ../../../../
 * exit:  0 all PASS, 1 any FAIL
 */
import { chromium } from 'playwright';
import { resolve, dirname, join } from 'path';
import { existsSync, mkdirSync } from 'fs';
import { fileURLToPath } from 'url';

const here = dirname(fileURLToPath(import.meta.url));
const HTML = 'file://' + resolve(process.argv[2] ?? join(here, '../../tools/camtrack.html'));
const ROOT = resolve(process.argv[3] ?? join(here, '../../glbs_anim'));
const OUT = resolve(process.argv[4] ?? join(here, '../../..'));
const GLB = ROOT + '/DR01FE.glb';

const results = [];
function check(name, ok, detail = '') {
  results.push([name, ok, detail]);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? ' — ' + detail : ''}`);
}

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
const errors = [];
page.on('pageerror', e => errors.push(String(e)));
page.on('console', m => { if (m.type() === 'error') errors.push('console: ' + m.text()); });

await page.goto(HTML);
await page.waitForFunction('window.__camtrack && window.__camtrack.ready === true');

/* --- load DR01FE (the WaterRefract room) --- */
await page.setInputFiles('#file-gltf', GLB);
await page.waitForFunction('window.__camtrack.loadedFiles.length === 1');
/* the floor swap + several fx frames (the depth pass RT needs a couple of
 * frames; the predecessor's live probe sampled ~7 s — 3 s is plenty) */
await page.waitForTimeout(3000);

const st = await page.evaluate(() => {
  const SV = window.SHView;
  const srec = SV.V.models.get('DR01FE.glb');
  const mats = (srec && srec.shMats) || [];
  const live = mats.filter(m => m && m.uniforms && m.uniforms.uRoomDepth);
  const wired = live.filter(m => m.uniforms.uRoomDepth.value !== null);
  return {
    active: window.__camtrack.activeFile,
    nShMats: mats.length,
    nLiveSlots: live.length,
    nWired: wired.length,
    wiredValues: wired.slice(0, 3).map(m => m.uniforms.uRoomDepth.value && m.uniforms.uRoomDepth.value.constructor
      ? (m.uniforms.uRoomDepth.value.isTexture ? 'texture' : typeof m.uniforms.uRoomDepth.value)
      : String(m.uniforms.uRoomDepth.value)),
    waterOn: window.__camtrack.waterOn,
    waterPlaneY: SV.V.env.waterPlaneY
  };
});
console.log('DR01FE floor state:', JSON.stringify(st));
check('DR01FE loaded + active', st.active === 'DR01FE.glb', st.active);
check('the waterLive floor slots EXIST (sh1xDrWaterFloorSwap ran — DWAVE_pal0)',
  st.nLiveSlots > 0, `${st.nLiveSlots} live slots of ${st.nShMats} shMats`);
check('#343 FIX: the floor liveMat uRoomDepth is WIRED (non-null after frames; pre-fix: null forever -> WATERLIVE discard)',
  st.nWired === st.nLiveSlots && st.nWired > 0,
  `${st.nWired}/${st.nLiveSlots} wired, values ${st.wiredValues.join(',')} (pre-fix: 0/${st.nLiveSlots})`);
check('the DR water plane is armed (waterPlaneY finite)', isFinite(st.waterPlaneY) && st.waterPlaneY > -1e8,
  `waterPlaneY ${st.waterPlaneY}`);

/* --- the screenshot evidence (the main WebGL view shows the floor) --- */
if (existsSync(OUT) || mkdirSync(OUT, { recursive: true })) {
  await page.screenshot({ path: join(OUT, 'dr01fe_floor_camtrack.png') });
  console.log('screenshot: ' + join(OUT, 'dr01fe_floor_camtrack.png'));
}

check('NO page errors', errors.length === 0, errors.join(' | '));
await browser.close();

const nPass = results.filter(r => r[1]).length;
console.log(`\ndrwater floor audit: ${nPass}/${results.length} PASS`);
process.exit(nPass === results.length ? 0 : 1);
