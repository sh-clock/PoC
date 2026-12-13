#!/usr/bin/env node
/* camtrack_fixcam_audit.mjs — the W70 fixcam end-to-end gate.
 *
 * PROVENANCE (W72-a3r2): the primary's W70 session ran this audit as a
 * session-local "scripts/camtrack_fixcam_audit.mjs" that was never
 * committed (the WORKLOG W70 §4 citation "6/6 PASS" was therefore not
 * reproducible from the repo — found by the W72 secondary audit). This is
 * the verified reconstruction: the same methodology (real file inputs +
 * the real in-DOM import dialogs), re-run green, and extended with the
 * W72 aim check (the one-click game camera must CARRY the game angle in
 * its yaw/pitch euler — the fixed-type evaluator and the export never
 * read lookAt for fixed tracks, so the euler IS the aim; see
 * camdat_resolve_fixcams in src/sh1_camdat.c for the C twin of the same
 * atan2(-dx,-dz) / atan2(dy,hypot(dx,dz)) derivation).
 *
 * usage: node camtrack_fixcam_audit.mjs [camtrack.html] [room.glb]
 *        (defaults: ../../tools/camtrack.html + ../../glbs_v33/DR01FE.glb
 *         relative to this file; the DR01FE zone-13 water camera is the
 *         W69 reference-verified game camera the assertions expect)
 * exit:  0 all PASS, 1 any FAIL
 */
import { chromium } from 'playwright';
import { readFileSync, writeFileSync } from 'fs';
import { tmpdir } from 'os';
import { join, dirname, resolve } from 'path';
import { fileURLToPath } from 'url';

const here = dirname(fileURLToPath(import.meta.url));
const HTML = 'file://' + resolve(process.argv[2] ?? join(here, '../../tools/camtrack.html'));
const GLB = resolve(process.argv[3] ?? join(here, '../../glbs_v33/DR01FE.glb'));
const LEGACY = resolve(join(here, '../../input/camdat_dr0000.json'));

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
console.log('app version:', await page.evaluate('window.__camtrack.version'));

/* --- 1. load the room through the real file input --- */
await page.setInputFiles('#file-gltf', GLB);
await page.waitForFunction(
  'window.__camtrack.loadedFiles.length === 1 && window.__camtrack.loadedFiles[0].endsWith("DR01FE.glb")');
const cams = await page.evaluate('window.__camtrack.gameCameras()');
/* W79 (the schema split): `fixedAngles` = ONLY the game's TRUE fixed
 * angles (VC_MV_FIX_ANG); the chase/road-family PREVIEWS ride
 * `zoneCameras`. DR01FE has 0 true fixed angles — its 4 zone-camera
 * zones (incl. the zone-13 W69 reference-verified water camera) are
 * MOVING-camera previews (the settled camera with Harry walking the
 * road). W89b (audit F-B): each zone now emits its settled BRANCHES
 * (the two road-long-axis facings x the two lock sides, deduped — all
 * four DR01FE zones fold to 2 entries each: the lim_rd rail clamp pins
 * the eye+watch on the other lock side), so zoneCameras carries 8
 * entries; the FIRST entry per zone is the pre-W89b default (the
 * zone-13 water camera is still the first zone-13 entry, so the
 * findIndex below picks the same camera). zoneCount 33 = the DR01FE overlay's VER_USA zone
 * count as emitted by the post-#298 W71 corpus refresh (the fixed census
 * counts ZONES; the pre-fix emission counted records incl. the END
 * sentinel = 34). The combined list [fixedAngles..., zoneCameras...] is
 * the C twin's exact --fixcam index order (sh1_scene.c parses both into
 * ONE camFixed array). */
check('sh1xCameras surfaced', !!cams && cams.zoneCameras.length === 8 && cams.zoneCount === 33,
  cams ? `fixedAngles ${cams.fixedAngles.length} + zoneCameras ${cams.zoneCameras.length} of zoneCount ${cams.zoneCount}` : 'null');
const faList = await page.evaluate('[].concat(window.__camtrack.gameCameras().fixedAngles || [], window.__camtrack.gameCameras().zoneCameras || []).map(f => ({zone: f.zone, camMvType: f.camMvType, eye: f.eye, watch: f.watch, fovDeg: f.fovDeg}))');
console.log('  fixedAngles:', JSON.stringify(faList));
const zi = faList.findIndex(f => f.zone === 13);
check('zone-13 camera present in the combined camera list', zi >= 0, `index ${zi}`);

/* --- 2. the one-click add via the bridge --- */
await page.evaluate(`window.__camtrack.addGameCam(${zi})`);
const added = await page.evaluate(`(() => {
  const m = window.__camtrack.rawDoc.models.find(m => m.file === 'DR01FE.glb');
  const tr = m.tracks[m.tracks.length - 1];
  return { name: tr.name, type: tr.type, position: tr.position, lookMode: tr.lookMode,
           lookAt: tr.lookAt, fovDeg: tr.fovDeg, yawSpeedDegS: tr.yawSpeedDegS,
           pitchSpeedDegS: tr.pitchSpeedDegS, fixCam: tr.fixCam, yawDeg: tr.yawDeg, pitchDeg: tr.pitchDeg };
})()`);
console.log('  added track:', JSON.stringify(added));
const z13 = faList[zi];
check('zone-13 camera added (eye exact)', Array.isArray(added.position) &&
  Math.abs(added.position[0] - 55.5073) < 0.01 && Math.abs(added.position[1] - 4.25) < 1e-6 &&
  Math.abs(added.position[2] - 53.1875) < 0.01, `position ${added.position}`);
check('zone-13 fov 53.1301', Math.abs(added.fovDeg - 53.1301) < 1e-6, `fovDeg ${added.fovDeg}`);
check('fixCam index set', added.fixCam === zi, `fixCam ${added.fixCam}`);
check('lookMode point + lookAt watch', added.lookMode === 'point' &&
  JSON.stringify(added.lookAt) === JSON.stringify(z13.watch),
  `lookMode ${added.lookMode} lookAt ${added.lookAt} vs watch ${z13.watch}`);
check('yawSpeed/pitchSpeed 0', added.yawSpeedDegS === 0 && added.pitchSpeedDegS === 0);

/* --- 2b. THE AIM (W72): the created track carries the game angle euler.
 * The fixed-type evaluator + the export never read lookAt for fixed
 * tracks, so the aim rides yawDeg/pitchDeg: the same YXZ convention as
 * the C twin (camdat_resolve_fixcams) — atan2(-dx,-dz) yaw /
 * atan2(dy,hypot(dx,dz)) pitch reproduces quat_from_lookat exactly. */
{
  const [px, py, pz] = added.position, [tx, ty, tz] = added.lookAt;
  const yaw = Math.atan2(px - tx, pz - tz) * 180 / Math.PI;
  const pitch = Math.atan2(ty - py, Math.hypot(tx - px, tz - pz)) * 180 / Math.PI;
  const r4 = v => Math.round(v * 10000) / 10000;
  check('the created track CARRIES the game angle (yaw/pitch euler)',
    Math.abs(added.yawDeg - r4(yaw)) < 1e-9 && Math.abs(added.pitchDeg - r4(pitch)) < 1e-9,
    `yawDeg ${added.yawDeg} pitchDeg ${added.pitchDeg} vs the game angle ${r4(yaw)} / ${r4(pitch)}`);
  const ev = await page.evaluate(`(() => {
    const m = window.__camtrack.rawDoc.models.find(m => m.file === 'DR01FE.glb');
    const tr = m.tracks[m.tracks.length - 1];
    return window.__camtrack.evaluate(tr.id, 0);
  })()`);
  check('the editor playback AIMS at the game angle (eval yaw/pitch)',
    Math.abs(ev.yaw - added.yawDeg) < 1e-9 && Math.abs(ev.pitch - added.pitchDeg) < 1e-9,
    `eval yaw ${ev.yaw} pitch ${ev.pitch} (lookAt still unread for fixed — by design; the euler is the aim)`);
}

/* --- 3. export round-trip (trackToJSON via __camtrack.doc) --- */
const doc = await page.evaluate('window.__camtrack.doc');
const model = doc.models.find(m => m.file === 'DR01FE.glb');
const exp = model.tracks[model.tracks.length - 1];
console.log('  exported track:', JSON.stringify(exp));
check('export carries fixCam', exp.fixCam === zi, `fixCam ${exp.fixCam}`);
check('export carries position', JSON.stringify(exp.position) === JSON.stringify(z13.eye), `position ${exp.position}`);
check('export carries fov 53.1301', Math.abs(exp.fovDeg - 53.1301) < 1e-6, `fovDeg ${exp.fovDeg}`);
check('export carries lookMode point', exp.lookMode === 'point', `lookMode ${exp.lookMode}`);
check('export carries the game-angle euler (the portable aim)',
  Math.abs(exp.yawDeg - added.yawDeg) < 1e-9 && Math.abs(exp.pitchDeg - added.pitchDeg) < 1e-9,
  `yawDeg ${exp.yawDeg} pitchDeg ${exp.pitchDeg}`);
check('export lookAt field', !('lookAt' in exp), 'lookAt' in exp ? `UNEXPECTED present ${JSON.stringify(exp.lookAt)} — trackToJSON drops lookAt for fixed (the v45 F-1 contract; the aim rides the euler)` : 'ABSENT (dropped by trackToJSON for fixed — the documented v45 F-1 contract; the aim rides the euler)');

/* --- 4. re-import keeps fixCam + the aim (through the REAL import: #file-json) --- */
const exported = JSON.parse(JSON.stringify(doc));
const tmpExport = join(tmpdir(), 'w72_fixcam_export.json');
writeFileSync(tmpExport, JSON.stringify(exported, null, 1));
await page.setInputFiles('#file-json', tmpExport);
/* the import confirm is an in-DOM modal (confirmDialog -> showModal), not a
 * native dialog — click its Continue button when it appears */
await page.waitForSelector('#modal-root.show', { timeout: 10000 }).catch(() => {});
await page.waitForTimeout(200);
const mbtn = await page.$('#modal-foot .btn.primary');
if (mbtn) { await mbtn.click(); }
await page.waitForTimeout(600);
const reimp = await page.evaluate(`(() => {
  const m = window.__camtrack.rawDoc.models.find(m => m.file === 'DR01FE.glb');
  const tr = m && m.tracks[m.tracks.length - 1];
  return tr ? { name: tr.name, type: tr.type, fixCam: tr.fixCam, position: tr.position,
                lookMode: tr.lookMode, fovDeg: tr.fovDeg, yawDeg: tr.yawDeg, pitchDeg: tr.pitchDeg } : null;
})()`);
console.log('  re-imported track (real import path):', JSON.stringify(reimp));
check('re-import keeps fixCam', reimp && reimp.fixCam === zi, `fixCam ${reimp && reimp.fixCam}`);
check('re-import keeps position', reimp && JSON.stringify(reimp.position) === JSON.stringify(z13.eye));
check('re-import keeps fov 53.1301', reimp && Math.abs(reimp.fovDeg - 53.1301) < 1e-6);
check('re-import keeps the game-angle euler', reimp &&
  Math.abs(reimp.yawDeg - added.yawDeg) < 1e-9 && Math.abs(reimp.pitchDeg - added.pitchDeg) < 1e-9,
  `yawDeg ${reimp && reimp.yawDeg} pitchDeg ${reimp && reimp.pitchDeg}`);

/* hostile fixCam values through the REAL import (crafted camdat) */
const hostile = JSON.parse(JSON.stringify(exported));
const hm = hostile.models.find(m => m.file === 'DR01FE.glb');
hm.tracks = [
  { id: 'h1', type: 'fixed', name: 'nullFixCam', position: [1, 1, 0], fixCam: null },
  { id: 'h2', type: 'fixed', name: 'strFixCam', position: [1, 1, 0], fixCam: '5' },
  { id: 'h3', type: 'fixed', name: 'trueFixCam', position: [1, 1, 0], fixCam: true },
  { id: 'h4', type: 'fixed', name: 'negFixCam', position: [1, 1, 0], fixCam: -5 },
  { id: 'h5', type: 'fixed', name: 'bigFixCam', position: [1, 1, 0], fixCam: 1200 },
  { id: 'h6', type: 'fixed', name: 'fracFixCam', position: [1, 1, 0], fixCam: 2.9 },
  { id: 'h7', type: 'fixed', name: 'infFixCam', position: [1, 1, 0], fixCam: 1e999 },
  { id: 'h8', type: 'line', name: 'lineFixCam', start: [0, 1, 0], end: [1, 1, 0], speedMS: 1, fixCam: 2 },
];
const tmpHostile = join(tmpdir(), 'w72_fixcam_hostile.json');
writeFileSync(tmpHostile, JSON.stringify(hostile));
await page.setInputFiles('#file-json', tmpHostile);
await page.waitForSelector('#modal-root.show', { timeout: 10000 }).catch(() => {});
await page.waitForTimeout(200);
const mbtn2 = await page.$('#modal-foot .btn.primary');
if (mbtn2) { await mbtn2.click(); }
await page.waitForTimeout(600);
const probes = await page.evaluate(`(() => {
  const m = window.__camtrack.rawDoc.models.find(m => m.file === 'DR01FE.glb');
  return m.tracks.map(t => ({ name: t.name, fixCam: t.fixCam === undefined ? 'ABSENT' : t.fixCam }));
})()`);
console.log('  hostile sanitize probes:', JSON.stringify(probes));
const p = Object.fromEntries(probes.map(x => [x.name, x.fixCam]));
check('sanitize: JSON null never counts as present', p.nullFixCam === 'ABSENT');
check('sanitize: non-number ("5") dropped', p.strFixCam === 'ABSENT');
check('sanitize: true dropped', p.trueFixCam === 'ABSENT');
check('sanitize: Infinity-class dropped', p.infFixCam === 'ABSENT');
check('sanitize: clamp -1..999 (-5 -> -1, 1200 -> 999, 2.9 -> 2)',
  p.negFixCam === -1 && p.bigFixCam === 999 && p.fracFixCam === 2);
check('sanitize: non-fixed (line) track drops fixCam', p.lineFixCam === 'ABSENT');
/* and export again: fixCam on non-fixed never re-emitted */
const reexpDoc = await page.evaluate('window.__camtrack.doc');
const lineTr = reexpDoc.models.find(m => m.file === 'DR01FE.glb').tracks.find(t => t.type === 'line');
check('export never emits fixCam on the line track', lineTr !== undefined && !('fixCam' in lineTr), lineTr ? 'fixCam absent on the exported line track' : 'line track missing?');
const anyFixed = reexpDoc.models.find(m => m.file === 'DR01FE.glb').tracks.find(t => t.type === 'fixed' && 'fixCam' in t);
check('export keeps fixCam on the valid fixed track(s)', !!anyFixed, anyFixed ? 'fixCam ' + anyFixed.fixCam : 'none');

/* --- 5. the panel lists the room's cameras (fixedAngles + zoneCameras
   combined; W89b: DR01FE now carries 8 — the 4 chase previews + their
   branch alternates interleaved per zone, all labeled) --- */
await page.click('#btn-gamecam');
await page.waitForTimeout(100);
const nItems = await page.evaluate('document.querySelectorAll("#gamecam-menu .ta-item").length');
const btnTitle = await page.evaluate('document.getElementById("btn-gamecam").title');
check('the panel lists 8', nItems === 8, `${nItems} items; title "${btnTitle}"`);
await page.keyboard.press('Escape');
await page.click('body'); // close menu via outside pointerdown

/* --- 6. the legacy camdat stays unchanged (a FRESH page, no game-cam click) --- */
const page2 = await browser.newPage();
page2.on('pageerror', e => errors.push('p2: ' + e));
await page2.goto(HTML);
await page2.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
await page2.setInputFiles('#file-gltf', GLB);
await page2.waitForFunction('window.__camtrack.loadedFiles.length === 1');
await page2.setInputFiles('#file-json', LEGACY);
await page2.waitForSelector('#modal-root.show', { timeout: 10000 }).catch(() => {});
await page2.waitForTimeout(200);
const mbtn3 = await page2.$('#modal-foot .btn.primary');
if (mbtn3) { await mbtn3.click(); }
await page2.waitForTimeout(600);
const legacy = await page2.evaluate(`(() => {
  const raw = window.__camtrack.rawDoc;
  const doc = window.__camtrack.doc;
  const j = JSON.stringify(doc);
  const src = JSON.stringify(raw);
  return { hasFixCam: j.includes('"fixCam"') || src.includes('"fixCam"'),
           nModels: doc.models.length,
           tracks: doc.models.map(m => m.file + ':' + m.tracks.length + ':' + m.tracks.map(t => t.type).join('/')),
           legacyTrack: JSON.stringify(doc.models.find(m => m.file === 'DR0000.glb').tracks[0]) };
})()`);
console.log('  legacy export:', JSON.stringify(legacy));
check('legacy camdat unchanged (no fixCam injected)', !legacy.hasFixCam, `models ${legacy.nModels}: ${legacy.tracks.join(' | ')}`);
await page2.close();

/* page errors */
check('NO page errors', errors.length === 0, errors.join(' | '));

await browser.close();
const nPass = results.filter(r => r[1]).length;
console.log(`\nfixcam audit: ${nPass}/${results.length} PASS`);
process.exit(nPass === results.length ? 0 : 1);
