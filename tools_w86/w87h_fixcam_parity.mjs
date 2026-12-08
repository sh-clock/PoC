#!/usr/bin/env node
/* W87-H: the fixCam re-resolve PARITY gate — the one class the plain
 * camera_audit_run.sh gate can not see (camtest_tracks.json's fixed
 * tracks carry fixCam: null, so the engine's camdat_resolve_fixcams
 * never fires): a fixed track WITH a fixCam reference.
 *
 * The declared portability semantics (camtrack.html:6359 + the C twin
 * sh1_camdat.c camdat_resolve_fixcams): the editor previews the
 * AUTHORED camera (position + the W72 atan2 yaw/pitch euler + the
 * degenerate-fov-guarded fov); the ENGINE re-resolves position/yaw/
 * pitch/fov from the booted GLB's own SH1X.cameras table at playback.
 * For a HAND-AUTHORED mismatch (tools_w86/valid_camdat.json: fixCam 0
 * with position [10,2,-10]) the two are DELIBERATELY different — the
 * authored fields are the portable fallback only for GLBs without the
 * block. But for a PANEL-AUTHORED track (addGameCamTrack: the same
 * (position-lookAt) atan2 euler, the same degenerate-fov guard, the
 * same skip rules as the C's parse) the two must be IDENTICAL: the
 * editor's preview == the engine's playback. This gate authors one
 * track per room camera through the REAL editor page (the
 * __camtrack.addGameCam automation surface), exports, and numerically
 * compares:
 *   JS = camtrack_audit.js (the editor's own evalTrack, the verbatim
 *        extraction of the exported track's authored fields)
 *   C  = fog_poc --cam-dump on the export (fixCam re-resolved from the
 *        same GLB's table at boot)
 * for every camera of three rooms: ER0201 (1 fixedAngle + 3 zone),
 * THRF9FD (1 + 2), DR0000 (0 + 3 — the zone-only PREVIEW class).
 *
 * usage: node w87h_fixcam_parity.mjs [html] [bin] [glbDir] [auditJs]
 * exit:  0 all rooms/tracks MATCH, 1 any divergence
 */
import { chromium } from 'playwright';
import { spawnSync } from 'child_process';
import { readFileSync, writeFileSync } from 'fs';
import { join, dirname, resolve } from 'path';
import { fileURLToPath } from 'url';

const here = dirname(fileURLToPath(import.meta.url));
const HTML = 'file://' + resolve(process.argv[2] ?? join(here, '../tools/camtrack.html'));
const BIN = resolve(process.argv[3] ?? join(here, '../fog_poc'));
const GLB_DIR = resolve(process.argv[4] ?? join(here, '../glbs_v33'));
const AUDIT = resolve(process.argv[5] ?? join(here, '../tools/tests/camtrack_audit.js'));
const ROOMS = ['ER0201.glb', 'THRF9FD.glb', 'DR0000.glb'];

/* the editor gameCamList() skip rules, mirrored (camtrack.html:14643-14651 —
 * the W86-d index-stability contract: the panel's list == the C's
 * post-skip camFixed array); an independent oracle for the add-index
 * count, so a silent desync shows up as a count mismatch, not a wrong
 * camera being gated. */
const camOk = f => f && typeof f === 'object' && !Array.isArray(f) &&
  Array.isArray(f.eye) && Array.isArray(f.watch) &&
  f.eye.length >= 3 && f.watch.length >= 3 &&
  [0, 1, 2].every(a =>
    typeof f.eye[a] === 'number' && isFinite(f.eye[a]) &&
    typeof f.watch[a] === 'number' && isFinite(f.watch[a]) &&
    Math.abs(f.eye[a]) <= 1e5 && Math.abs(f.watch[a]) <= 1e5);

/* the camera_audit_run.sh numeric rule (C float32 re-resolve vs JS
 * float64 authored, r4-rounded: 4-decimal rounding + float32 storage
 * both well inside the 3e-5 rel / 1e-3 abs tolerance) */
const numClose = (csvA, csvJ) => {
  const la = csvA.split('\n'), lj = csvJ.split('\n');
  if (la.length !== lj.length) return { ok: false, why: 'row count' };
  for (let r = 1; r < la.length; r++) {
    const ca = la[r].split(','), cj = lj[r].split(',');
    for (let c = 1; c < 12; c++) {
      const x = parseFloat(ca[c]), y = parseFloat(cj[c]);
      const d = Math.abs(x - y);
      const tol = Math.max(1e-3, 3e-5 * Math.max(Math.abs(x), Math.abs(y)));
      if (!(d <= tol) && !(Number.isNaN(x) && Number.isNaN(y)))
        return { ok: false, why: `row ${r} col ${c}: C ${ca[c]} vs JS ${cj[c]}` };
    }
    if (ca[5] !== cj[5]) return { ok: false, why: `row ${r} hasLook ${ca[5]} vs ${cj[5]}` };
  }
  return { ok: true };
};

const browser = await chromium.launch();
let fails = 0, checked = 0;
for (const room of ROOMS) {
  const glb = join(GLB_DIR, room);
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(String(e)));
  await page.goto(HTML);
  await page.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
  await page.setInputFiles('#file-gltf', glb);
  await page.waitForFunction(
    `window.__camtrack.activeFile && window.__camtrack.activeFile.endsWith('${room}')`,
    { timeout: 15000 });
  await page.waitForTimeout(300);

  /* the panel's list (the skip-rule oracle) — must equal the C's array */
  const cams = await page.evaluate('window.__camtrack.gameCameras()');
  if (!cams) { console.log(`FAIL ${room}: no SH1X.cameras block`); fails++; await page.close(); continue; }
  const list = (cams.fixedAngles || []).concat(cams.zoneCameras || []).filter(camOk);
  const nFix = list.filter(f => f.camMvType === 'VC_MV_FIX_ANG').length;
  if (!list.length) { console.log(`FAIL ${room}: panel list empty`); fails++; await page.close(); continue; }

  /* author one track per room camera through the real panel add path */
  for (let i = 0; i < list.length; i++) await page.evaluate(i => window.__camtrack.addGameCam(i), i);
  await page.waitForTimeout(200);
  const doc = await page.evaluate('window.__camtrack.doc');
  await page.close();
  const nAdded = doc.models[0].tracks.length;
  if (nAdded !== list.length) {
    console.log(`FAIL ${room}: added ${nAdded} tracks, panel list is ${list.length} (index desync)`);
    fails++; continue;
  }
  const exp = `/tmp/w87h_fixcam_${room.replace('.glb', '')}.json`;
  writeFileSync(exp, JSON.stringify(doc, null, 1));

  /* JS ground truth: the editor's own evalTrack of the export */
  const pfx = `/tmp/w87h_fixcam_js_${room.replace('.glb', '')}`;
  const audit = spawnSync('node', [AUDIT, HTML.slice('file://'.length), exp, pfx], { encoding: 'utf8' });
  if (audit.status !== 0) { console.log(`FAIL ${room}: camtrack_audit.js: ${audit.stderr}`); fails++; continue; }

  /* engine: --cam-dump on the export (fixCam re-resolved from the GLB) */
  for (let i = 0; i < nAdded; i++) {
    const out = `/tmp/w87h_fixcam_c_${room.replace('.glb', '')}_${i}.csv`;
    const r = spawnSync(BIN, ['--glb', glb, '--camdat', exp, '--track', String(i),
      '--cam-dump', out + ',400'], { encoding: 'utf8' });
    if (r.status !== 0) { console.log(`FAIL ${room} track ${i}: dump exit ${r.status}: ${r.stderr.split('\n').slice(-3).join(' | ')}`); fails++; continue; }
    const g = numClose(readFileSync(out, 'utf8'), readFileSync(`${pfx}_${i}.csv`, 'utf8'));
    const tr = doc.models[0].tracks[i];
    checked++;
    if (g.ok) console.log(`MATCH ${room} track ${i} (fixCam ${tr.fixCam}, ${tr.name})`);
    else { console.log(`DIVERGED ${room} track ${i} (fixCam ${tr.fixCam}): ${g.why}`); fails++; }
  }
  if (errors.length) { console.log(`FAIL ${room}: page errors ${errors.join(' | ')}`); fails++; }
  console.log(`  ${room}: ${nFix} fixed angle(s) + ${list.length - nFix} zone preview(s), ${nAdded} tracks authored`);
}
await browser.close();
console.log(`\nfixCam parity: ${checked - fails}/${checked} MATCH (${ROOMS.length} rooms)`);
process.exit(fails === 0 ? 0 : 1);
