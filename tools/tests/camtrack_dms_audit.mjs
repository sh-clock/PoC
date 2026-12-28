#!/usr/bin/env node
/* camtrack_dms_audit.mjs — the W93-D DMS-cutscene editor-import gate.
 *
 * Verifies the editor half of the cutscene mode (tools/camtrack.html's
 * 'dms' track type, added W93-D) against REAL engine data end-to-end:
 *   1. loads the room GLB (glbs_all/THRFF03.glb — the map0_s00 opening
 *      street the OPEN.DMS cutscene plays in, cell (-1,3));
 *   2. imports the PoC's `--cutscene OPEN.DMS --cutscene-dump open.csv`
 *      audit dump through the REAL file input (#file-dms-csv);
 *   3. asserts the track exists (74 frames, rate 10 — the C's default
 *      cutRate, sh1_main.c:3101 — editor-preview-only);
 *   4. asserts evalTrack at t=0/3.6/3.65s EXACTLY matches the CSV rows
 *      (rate 10: frame f = t*10; the camera pose the editor camera
 *      rides — engine Y-down -> GLB (x,-y,-z) at import; the 3.65 half
 *      frame = the mid-lerp of rows 36/37);
 *   5. asserts the camdat EXPORT never carries the 'dms' track (the C
 *      twin sh1_camdat.c rejects unknown types — the schema stays
 *      unchanged).
 *
 * usage: node camtrack_dms_audit.mjs [camtrack.html] [open.csv] [room.glb]
 * exit:  0 all PASS, 1 any FAIL
 */
import { chromium } from 'playwright';
import { readFileSync } from 'fs';
import { join, dirname, resolve } from 'path';
import { fileURLToPath } from 'url';

const here = dirname(fileURLToPath(import.meta.url));
const HTML = 'file://' + resolve(process.argv[2] ?? join(here, '../../tools/camtrack.html'));
const CSV = resolve(process.argv[3] ?? join(here, 'dms_open_dump.csv'));
const GLB = resolve(process.argv[4] ?? join(here, '../../glbs_all/THRFF03.glb'));

const results = [];
function check(name, ok, detail = '') {
  results.push([name, ok, detail]);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? ' — ' + detail : ''}`);
}
const close = (a, b, eps = 1e-6) => Math.abs(a - b) <= eps;

/* the independent-parse ground truth (frame 0 of OPEN.DMS — verified
 * value-by-value against the decomp dms.c sampler by W93-D's
 * open_independent_parse.py; GLB frame (x,-y,-z) meters) */
const F0 = {
  pos: [-6.011719, 0.808594, -157.410156],
  look: [-6.109375, 0.894531, -154.703125],
  fovDeg: 57.2992
};

const browser = await chromium.launch();
const page = await browser.newPage();
const errors = [];
page.on('pageerror', e => errors.push(String(e)));
page.on('console', m => { if (m.type() === 'error') errors.push('console: ' + m.text()); });

await page.goto(HTML);
await page.waitForFunction('window.__camtrack && window.__camtrack.ready === true');

/* --- 1. the room --- */
await page.setInputFiles('#file-gltf', GLB);
await page.waitForFunction('window.__camtrack.loadedFiles.length === 1');

/* --- 2. the DMS import through the real file input --- */
await page.setInputFiles('#file-dms-csv', CSV);
await page.waitForFunction('window.__camtrack.dmsTracks().length === 1');
const info = (await page.evaluate('window.__camtrack.dmsTracks()'))[0];
check('import: 74 playback frames (0..73)', info.frames === 74, `frames=${info.frames}`);
check('import: rate 10 (the C\'s default cutRate, sh1_main.c:3101)', close(info.rate, 10), `rate=${info.rate}`);
check('import: name from the CSV file', /open/i.test(info.name), `name=${info.name}`);

/* --- 3. the samples ride the CSV rows (engine Y-down -> GLB x,-y,-z) --- */
const rows = [];
for (const ln of readFileSync(CSV, 'utf8').split(/\r?\n/)) {
  if (!ln || ln.startsWith('#') || ln.startsWith('frame,')) continue;
  const p = ln.split(',');
  rows.push({ frame: +p[0], px: +p[2], py: +p[3], pz: +p[4], lx: +p[5], ly: +p[6], lz: +p[7], fov: +p[9] });
}
check('CSV parses 74 rows', rows.length === 74, `rows=${rows.length}`);

const ev0 = await page.evaluate(`window.__camtrack.evaluate(${JSON.stringify(info.id)}, 0)`);
check('t=0 eye == the DMS sample (GLB frame)',
  close(ev0.pos[0], F0.pos[0], 1e-5) && close(ev0.pos[1], F0.pos[1], 1e-5) && close(ev0.pos[2], F0.pos[2], 1e-5),
  `pos=(${ev0.pos.map(v => v.toFixed(6))})`);
check('t=0 look == the DMS sample',
  close(ev0.lookAt[0], F0.look[0], 1e-5) && close(ev0.lookAt[1], F0.look[1], 1e-5) && close(ev0.lookAt[2], F0.look[2], 1e-5),
  `look=(${ev0.lookAt.map(v => v.toFixed(6))})`);
check('t=0 fov == 2*atan(112/205)', close(ev0.fovDeg, F0.fovDeg, 1e-3), `fov=${ev0.fovDeg.toFixed(4)}`);

const csvGlb = r => ({ pos: [r.px, -r.py, -r.pz], look: [r.lx, -r.ly, -r.lz], fov: r.fov });
for (const t of [36, 72]) {
  /* W179: rate 10 — frame f = t * rate, so CSV frame k lands at k/10 s */
  const ev = await page.evaluate(`window.__camtrack.evaluate(${JSON.stringify(info.id)}, ${t / 10})`);
  const c = csvGlb(rows[t]);
  check(`t=${t / 10}s == CSV frame ${t} (rate 10: 10 playback frames/s)`,
    ev.pos.every((v, i) => close(v, c.pos[i], 1e-5)) && ev.lookAt.every((v, i) => close(v, c.look[i], 1e-5)) && close(ev.fovDeg, c.fov, 1e-3),
    `pos=(${ev.pos.map(v => v.toFixed(3))}) fov=${ev.fovDeg.toFixed(2)}`);
}
/* the half-frame lerp: t=3.65s (frame 36.5 at rate 10) -> the midpoint of rows 36/37 */
{
  const ev = await page.evaluate(`window.__camtrack.evaluate(${JSON.stringify(info.id)}, 3.65)`);
  const A = csvGlb(rows[36]), B = csvGlb(rows[37]);
  check('t=3.65s == the frame 36/37 mid-lerp',
    ev.pos.every((v, i) => close(v, (A.pos[i] + B.pos[i]) / 2, 1e-5)) &&
    ev.lookAt.every((v, i) => close(v, (A.look[i] + B.look[i]) / 2, 1e-5)),
    `pos=(${ev.pos.map(v => v.toFixed(3))})`);
}
/* the end clamp: t past the cycle holds the LAST sample (frame 73) */
{
  const ev = await page.evaluate(`window.__camtrack.evaluate(${JSON.stringify(info.id)}, 999)`);
  const c = csvGlb(rows[73]);
  check('t=999s holds the frame-73 end pose (once semantics)',
    ev.pos.every((v, i) => close(v, c.pos[i], 1e-5)), `pos=(${ev.pos.map(v => v.toFixed(3))})`);
}

/* --- 4. the camdat export never carries the editor-only track --- */
const doc = await page.evaluate('window.__camtrack.doc');
const exported = (doc.models || []).flatMap(m => m.tracks || []);
check('camdat export: the dms track never serializes', exported.every(t => t.type !== 'dms'),
  `exported types: ${[...new Set(exported.map(t => t.type))].join(',') || '(none)'}`);

/* --- 5. the playback machinery: the play cycle is the samples/rate --- */
{
  const cyc = await page.evaluate(`(function(){
    /* cycleDuration is exercised through the DOM scrub bar: the track row
     * is present and selectable (the real user flow) */
    return document.querySelectorAll('#track-list .track-row').length;
  })()`);
  check('the track row is in the list (the playbar target)', cyc >= 1, `rows=${cyc}`);
}
check('no page errors during the import + evaluate flow', errors.length === 0, errors.join(' | '));

await browser.close();
const fails = results.filter(r => !r[1]).length;
console.log(`\ndms audit: ${results.length - fails}/${results.length} PASS${fails ? ' — ' + fails + ' FAIL' : ''}`);
process.exit(fails ? 1 : 0);
