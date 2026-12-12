#!/usr/bin/env node
/* W93-B2: the EXTENDED camtrack agreement + the user-light AIM sphere audit.
 *
 * Extends the inherited w93b_camtrack_agree_audit.mjs (12 rooms) to ALL 60
 * glbs_v33 rooms (248 camera records — the full shipped fixed-camera set)
 * and FIXES Part 2, which crashed on the predecessor's run: activeModel()/
 * handleMeshes()/castHandles() live in the MODULE scope of camtrack.html
 * (invisible to page.evaluate). This version drives everything through
 * the PUBLIC window.__camtrack surface only:
 *   - lightGizmoInfo()  — the light-handle spheres + the active model light
 *   - worldToScreen(p)  — the orbit camera's own projection (gizmoRoot is
 *     at the scene origin with no transform, so a sphere's WORLD position
 *     == its group-local position exposed by lightGizmoInfo)
 * and then REAL Playwright mouse pointerdown/move/up through the app's own
 * canvas drag pipeline (startDrag/onPointerMove/applyLightHandleDrag).
 *
 * Checks:
 *   1. gameCameras() == the GLB extras for ALL 60 rooms / all map types
 *      (the extras == the decomp camera_paths tables is stage 1 B).
 *   2. SU01FE one-click add: position/lookAt/fov + the euler (atan2 form)
 *      == the game angle; the euler == the Q8 fix angle (yaw=-fix_ang_y,
 *      pitch=norm180(fix_ang_x)) — the vwAngleToVector (x,-y,-z) map.
 *   3. THE AIM SPHERE (the owner's standing complaint "no ability to move
 *      up or down"):
 *      a. rotate mode shows the gold pos + amber aim spheres;
 *      b. the gizmo aim direction == sh_light_dir_from_rot's form
 *         d=(cos(p)sin(y), sin(p), -cos(p)cos(y))  (camtrack.html
 *         updateLightHandles / the C sh1_env.c:926 twin);
 *      c. plain drag rides the horizontal plane (yaw writes; the pitch
 *         class preserved);
 *      d. Shift+drag DOWN decreases light.rot[0] (aims DOWN);
 *      e. Shift+drag UP increases light.rot[0] (aims UP);
 *      f. the dragged rot persists into the exported doc (__camtrack.doc).
 *   4. ENGINE TWIN: two camdats exported from the browser after an up-drag
 *      and a down-drag, rendered by fog_poc — the pixels must differ (the
 *      pitch reaches the engine: g_userLightRot, sh1_main.c:4024-4029 ->
 *      sh_light_dir_from_rot sh1_env.c:926).
 *
 * usage: node w93b2_camtrack_agree_audit.mjs [camtrack.html] [glbsRoot] [fog_poc]
 * exit:  0 all PASS, 1 any FAIL
 */
import { chromium } from 'playwright';
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync, mkdtempSync } from 'fs';
import { join, dirname, resolve } from 'path';
import { execFileSync } from 'child_process';
import { fileURLToPath } from 'url';

const here = dirname(fileURLToPath(import.meta.url));
const HTML = 'file://' + resolve(process.argv[2] ?? join(here, '../../../tools/camtrack.html'));
const GLB_DIR = resolve(process.argv[3] ?? join(here, '../../../glbs_v33'));
const POC = resolve(process.argv[4] ?? join(here, '../../../fog_poc'));
const EXPECTED = JSON.parse(readFileSync(join(here, 'w93b2_expected60.json')));

const results = [];
function check(name, ok, detail = '') {
  results.push([name, ok, detail]);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? ' — ' + detail : ''}`);
}
const deepEq = (a, b) => JSON.stringify(a) === JSON.stringify(b);

const browser = await chromium.launch();
const page = await browser.newPage();
const errors = [];
page.on('pageerror', e => errors.push(String(e)));
page.on('console', m => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
await page.goto(HTML);
await page.waitForFunction('window.__camtrack && window.__camtrack.ready === true');

/* ---------- Part 1: ALL 60 rooms gameCameras() agreement ---------- */
let nCams = 0, badRooms = [];
const FIELDS = ['zone', 'camMvType', 'eye', 'watch', 'fovDeg', 'lensFlare',
                'lensFlareIdx', 'fixAng', 'spot', 'branch', 'eyeRect',
                'facingDependent', 'isolated'];
for (const [room, exp] of Object.entries(EXPECTED)) {
  const rp = await browser.newPage();
  rp.on('pageerror', e => errors.push(room + ': ' + String(e)));
  await rp.goto(HTML);
  await rp.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
  await rp.setInputFiles('#file-gltf', join(GLB_DIR, room + '.glb'));
  await rp.waitForFunction('window.__camtrack.loadedFiles.length === 1');
  const got = await rp.evaluate('window.__camtrack.gameCameras()');
  const diffs = [];
  for (const key of ['fixedAngles', 'zoneCameras']) {
    const g = got ? (got[key] || []) : [], e = exp[key] || [];
    if (g.length !== e.length)
      diffs.push(`${key}: page ${g.length} vs extras ${e.length}`);
    for (let i = 0; i < Math.min(g.length, e.length); i++)
      for (const f of FIELDS)
        if (JSON.stringify(g[i][f]) !== JSON.stringify(e[i][f]))
          diffs.push(`${key}[${i}].${f}: ${JSON.stringify(g[i][f])} vs ${JSON.stringify(e[i][f])}`);
  }
  if (got && got.zoneCount !== exp.zoneCount) diffs.push('zoneCount');
  if (got && got.roomZoneCount !== undefined && got.roomZoneCount !== exp.roomZoneCount) diffs.push('roomZoneCount');
  if (diffs.length) { badRooms.push(room); console.log('   mismatch in', room, diffs.slice(0, 4).join('; ')); }
  else nCams += exp.fixedAngles.length + exp.zoneCameras.length;
  await rp.close();
}
check('gameCameras() == GLB extras for ALL 60 glbs_v33 rooms (all map types)',
  badRooms.length === 0, `${Object.keys(EXPECTED).length} rooms, ${nCams} camera records${badRooms.length ? '; BAD: ' + badRooms.join(',') : ''}`);

/* ---------- Part 2: SU01FE one-click euler (the true FIX_ANG room) ---------- */
{
  const page2 = await browser.newPage();
  page2.on('pageerror', e => errors.push('SU01FE: ' + String(e)));
  await page2.goto(HTML);
  await page2.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
  await page2.setInputFiles('#file-gltf', join(GLB_DIR, 'SU01FE.glb'));
  await page2.waitForFunction(`window.__camtrack.loadedFiles.length === 1`);
  const list = await page2.evaluate(`[].concat(window.__camtrack.gameCameras().fixedAngles || [],
      window.__camtrack.gameCameras().zoneCameras || [])
      .map(f => ({zone: f.zone, eye: f.eye, watch: f.watch, fovDeg: f.fovDeg, fixAng: f.fixAng, camMvType: f.camMvType}))`);
  const zFix = list.findIndex(f => f.camMvType === 'VC_MV_FIX_ANG');
  check('SU01FE has a true FIX_ANG camera', zFix >= 0, `index ${zFix} of ${list.length}`);
  await page2.evaluate(`window.__camtrack.addGameCam(${zFix})`);
  const added = await page2.evaluate(`(() => {
    const m = window.__camtrack.rawDoc.models.find(m => m.file === 'SU01FE.glb');
    const tr = m.tracks[m.tracks.length - 1];
    return { position: tr.position, lookAt: tr.lookAt, fovDeg: tr.fovDeg,
             fixCam: tr.fixCam, yawDeg: tr.yawDeg, pitchDeg: tr.pitchDeg };
  })()`);
  const z = list[zFix];
  const [px, py, pz] = added.position, [tx, ty, tz] = added.lookAt;
  const yaw = Math.atan2(px - tx, pz - tz) * 180 / Math.PI;
  const pitch = Math.atan2(ty - py, Math.hypot(tx - px, tz - pz)) * 180 / Math.PI;
  const r4 = v => Math.round(v * 10000) / 10000;
  check('SU01FE one-click: position/lookAt/fov from the game record',
    deepEq(added.position, z.eye) && deepEq(added.lookAt, z.watch) &&
      Math.abs(added.fovDeg - z.fovDeg) < 1e-9,
    `fixCam ${added.fixCam} fov ${added.fovDeg}`);
  check('SU01FE one-click CARRIES the game angle euler (atan2 form)',
    Math.abs(added.yawDeg - r4(yaw)) < 1e-9 && Math.abs(added.pitchDeg - r4(pitch)) < 1e-9,
    `yawDeg ${added.yawDeg} pitchDeg ${added.pitchDeg} vs ${r4(yaw)} / ${r4(pitch)}`);
  let fx = z.fixAng[0] % 360; if (fx > 180) fx -= 360;
  const wantYaw = (-z.fixAng[1]) % 360;
  const dYaw = Math.min(Math.abs(added.yawDeg - wantYaw), 360 - Math.abs(added.yawDeg - wantYaw));
  check('SU01FE euler == the Q8 fix angle (yaw=-fix_ang_y, pitch=norm180(fix_ang_x); bias <=0.75deg)',
    dYaw <= 0.75 && Math.abs(added.pitchDeg - fx) <= 0.75,
    `dYaw ${dYaw.toFixed(4)} dPitch ${(added.pitchDeg - fx).toFixed(4)} (fixAng ${z.fixAng})`);
  await page2.close();
}

/* ---------- Part 3: the AIM sphere writes light.rot[0] (pitch) ---------- */
const tmp = mkdtempSync('/tmp/w93b2-aim-');
async function aimSession(drag, file) {
  /* drag: {dy, dx=0, shift} — returns {rot, pos, docRot} after the drag */
  const p3 = await browser.newPage();
  p3.on('pageerror', e => errors.push('light: ' + String(e)));
  await p3.goto(HTML);
  await p3.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
  await p3.setInputFiles('#file-gltf', join(GLB_DIR, 'THRF9FD.glb'));
  await p3.waitForFunction('window.__camtrack.loadedFiles.length === 1');
  await p3.evaluate(`(() => {
    const h = document.querySelector('#wg-light .wgroup-h');
    if (h && !document.querySelector('#wg-light').classList.contains('open')) h.click();
  })()`);
  await p3.waitForTimeout(100);
  await p3.check('#tgl-lighton');
  await p3.selectOption('#light-mode', 'rotate');
  await p3.waitForTimeout(300);
  const before = await p3.evaluate(`window.__camtrack.lightGizmoInfo()`);
  /* the amber AIM sphere's world position (gizmoRoot is identity at the
   * scene origin — world == the exposed group-local position) */
  const aim = before.spheres.aim, pos = before.spheres.pos;
  check('light ON + rotate mode: the gold + AMBER aim spheres are live',
    before.userLight !== null && before.spheres.aim && before.spheres.pos,
    `mode ${before.mode} aim ${JSON.stringify(aim)}`);
  /* the gizmo aim direction == sh_light_dir_from_rot's glTF form */
  {
    const D2R = Math.PI / 180;
    const l = before.modelLight, pitch = +l.rot[0], yaw = +l.rot[1];
    const t = Math.cos(pitch * D2R);
    const d = [t * Math.sin(yaw * D2R), Math.sin(pitch * D2R), -t * Math.cos(yaw * D2R)];
    const got = [aim[0] - pos[0], aim[1] - pos[1], aim[2] - pos[2]];
    const len = Math.hypot(...got);
    const dot = got.reduce((s, v, i) => s + v * d[i], 0) / len;
    check('the gizmo aim == sh_light_dir_from_rot form (t.sin(y), sin(p), -t.cos(y))',
      dot > 1 - 1e-9, `1-dot ${(1 - dot).toExponential(2)} (rot ${JSON.stringify(l.rot)})`);
  }
  const scr = await p3.evaluate(`window.__camtrack.worldToScreen(${JSON.stringify(aim)})`);
  check('the amber AIM sphere projects on screen (worldToScreen)', !!scr,
    scr ? `(${scr[0].toFixed(0)}, ${scr[1].toFixed(0)})` : 'null');
  /* The gold pos sphere sits only LIGHT_AIM_LEN=0.9 m behind the amber
   * aim sphere — at the boot zoom their screen projections nearly
   * overlap and the ray through the AIM's center hits the POS sphere
   * first (castHandles takes the nearest). The predecessor's _probe3
   * maneuver: orbit once toward the light, then wheel-zoom until the
   * two spheres separate on screen — then the aim's own ray is clean. */
  const vp = await p3.evaluate(`(() => { const r = document.querySelector('#gl').getBoundingClientRect();
    return {x:r.left,y:r.top,w:r.width,h:r.height}; })()`);
  await p3.mouse.move(vp.x + vp.w * 0.75, vp.y + vp.h * 0.5);
  await p3.mouse.down();
  await p3.mouse.move(vp.x + vp.w * 0.45, vp.y + vp.h * 0.35, { steps: 8 });
  await p3.mouse.up();
  await p3.waitForTimeout(250);
  const sepRead = () => p3.evaluate(`(() => { const gi = window.__camtrack.lightGizmoInfo();
    const a = window.__camtrack.worldToScreen(gi.spheres.aim);
    const p = window.__camtrack.worldToScreen(gi.spheres.pos);
    return a && p ? { sep: Math.hypot(a[0]-p[0], a[1]-p[1]), a } : null; })()`);
  let st = await sepRead();
  for (let i = 0; i < 40 && st && st.sep < 80; i++) {
    await p3.mouse.move(st.a[0], Math.max(10, Math.min(st.a[1], vp.y + vp.h - 10)));
    await p3.mouse.wheel(0, -120);
    await p3.waitForTimeout(60);
    st = await sepRead();
  }
  check('orbit+zoom separates the gold pos and amber aim spheres on screen',
    st && st.sep >= 40, `separation ${st ? st.sep.toFixed(1) : '?'} px (aim at ${st ? st.a.map(v=>v.toFixed(0)).join(',') : '?'})`);
  const A = st.a;   /* the AIM sphere's own screen position after the maneuver */
  await p3.mouse.move(A[0], A[1]);
  if (drag.shift) await p3.keyboard.down('Shift');
  await p3.mouse.down();
  await p3.mouse.move(A[0] + (drag.dx || 0), A[1] + drag.dy, { steps: 12 });
  await p3.mouse.up();
  if (drag.shift) await p3.keyboard.up('Shift');
  await p3.waitForTimeout(200);
  /* add a camera track (the one-click game cam) so the exported doc has
   * a playable track for the engine twin render */
  await p3.evaluate('window.__camtrack.addGameCam(0)');
  await p3.waitForTimeout(150);
  const after = await p3.evaluate(`window.__camtrack.lightGizmoInfo()`);
  const doc = await p3.evaluate(`window.__camtrack.doc`);
  const m = doc.models.find(m => m.file === 'THRF9FD.glb');
  if (file) {
    writeFileSync(file, JSON.stringify(doc));
    await p3.evaluate(`window.__camtrack.setPointerMode(false)`); /* noop safety */
  }
  await p3.close();
  return { before: before.modelLight, after: after.modelLight,
           docRot: m && m.light && m.light.rot };
}

/* 3a: the cyan Y-rail (v43) — the light's own HEIGHT affordance */
{
  const p4 = await browser.newPage();
  p4.on('pageerror', e => errors.push('ypos: ' + String(e)));
  await p4.goto(HTML);
  await p4.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
  await p4.setInputFiles('#file-gltf', join(GLB_DIR, 'THRF9FD.glb'));
  await p4.waitForFunction('window.__camtrack.loadedFiles.length === 1');
  await p4.evaluate(`(() => {
    const h = document.querySelector('#wg-light .wgroup-h');
    if (h && !document.querySelector('#wg-light').classList.contains('open')) h.click();
  })()`);
  await p4.waitForTimeout(100);
  await p4.check('#tgl-lighton');
  await p4.selectOption('#light-mode', 'rotate');
  await p4.waitForTimeout(300);
  const gi = await p4.evaluate(`window.__camtrack.lightGizmoInfo()`);
  check('the v43 cyan Y-rail marker (posY) is live above the gold sphere',
    !!gi.spheres.ypos, `ypos ${JSON.stringify(gi.spheres.ypos)}`);
  const scr = await p4.evaluate(`window.__camtrack.worldToScreen(${JSON.stringify(gi.spheres.ypos)})`);
  const pos0 = (await p4.evaluate(`window.__camtrack.lightGizmoInfo()`)).modelLight.pos;
  await p4.mouse.move(scr[0], scr[1]);
  await p4.mouse.down();
  await p4.mouse.move(scr[0], scr[1] + 70, { steps: 10 });   /* DOWN the rail */
  await p4.mouse.up();
  await p4.waitForTimeout(200);
  const pos1 = (await p4.evaluate(`window.__camtrack.lightGizmoInfo()`)).modelLight.pos;
  check('the Y-rail drag moves the light HEIGHT (pos[1]) without Shift',
    pos1[1] < pos0[1] - 0.2, `pos ${pos0[1].toFixed(2)} -> ${pos1[1].toFixed(2)}`);
  await p4.close();
}

/* 3b: plain drag — the horizontal plane (yaw term) */
{
  const r = await aimSession({ dy: 50, dx: 50, shift: false }, null);
  const dyaw = Math.abs(r.after.rot[1] - r.before.rot[1]);
  const dpit = r.after.rot[0] - r.before.rot[0];
  check('plain drag: the aim rides the horizontal plane (yaw writes; pitch class kept)',
    dyaw > 5 && Math.abs(dpit) < 30,
    `yaw ${r.before.rot[1].toFixed(2)} -> ${r.after.rot[1].toFixed(2)} (d ${dyaw.toFixed(2)}); pitch ${r.before.rot[0].toFixed(2)} -> ${r.after.rot[0].toFixed(2)}`);
}
/* 3c: Shift+drag DOWN — pitch DOWN (light.rot[0]) */
{
  const r = await aimSession({ dy: 90, shift: true }, join(tmp, 'down.json'));
  check('Shift+drag DOWN writes light.rot[0] (pitch DOWN)',
    r.after.rot[0] < r.before.rot[0] - 1.0,
    `pitch ${r.before.rot[0].toFixed(2)} -> ${r.after.rot[0].toFixed(2)} deg`);
}
/* 3d: Shift+drag UP — pitch UP (THE standing complaint) + doc persistence */
{
  const r = await aimSession({ dy: -110, shift: true }, join(tmp, 'up.json'));
  check('Shift+drag UP writes light.rot[0] (pitch UP)',
    r.after.rot[0] > r.before.rot[0] + 1.0,
    `pitch ${r.before.rot[0].toFixed(2)} -> ${r.after.rot[0].toFixed(2)} deg`);
  check('the dragged aim persists into the exported camdat light.rot',
    !!r.docRot && Math.abs(r.docRot[0] - r.after.rot[0]) < 1e-9,
    `doc light.rot ${JSON.stringify(r.docRot)}`);
}
/* 3e: Shift+drag DOWN for the engine-twin export */
{
  const r = await aimSession({ dy: 110, shift: true }, join(tmp, 'down.json'));
  check('the DOWN-drag export exists', !!r.docRot, `doc light.rot ${JSON.stringify(r.docRot)}`);
}

/* ---------- Part 4: the ENGINE twin (fog_poc renders the dragged aim) ---------- */
{
  let px = null;
  try {
    /* W93-B3 fix: the browser-exported THRF9FD doc carries its own env
     * (pair [1,1] DAY, bootWeather 2, env.flashlightOn false) — the
     * verbatim Spot gates authentically suppress the flashlight beam in
     * that day/weather mode, so up/down/off/base renders were ALL
     * byte-identical (md5 a35c5c94) — the pitch could not show. Force the
     * beam-visible night env via the DOCUMENTED CLI precedence
     * (sh1_main.c:3966: --flashlight > light.on > env flashlightOn;
     * --night > pair) — the doc's light.rot values are untouched.        */
    for (const [tag, f] of [['up', 'up.json'], ['down', 'down.json']]) {
      execFileSync(POC, ['--glb', join(GLB_DIR, 'THRF9FD.glb'),
        '--camdat', join(tmp, f), '--track', '0', '--night', '--flashlight',
        '--shot', 't=1.0,file=' + join(tmp, tag + '.png')],
        { cwd: dirname(POC), stdio: 'ignore' });
    }
    const a = readFileSync(join(tmp, 'up.png'));
    const b = readFileSync(join(tmp, 'down.png'));
    check('engine twin: the browser-dragged aim renders (fog_poc boots both camdats)',
      a.length > 1000 && b.length > 1000, `up.png ${a.length} B, down.png ${b.length} B`);
    const ha = createHash('md5').update(a).digest('hex');
    const hb = createHash('md5').update(b).digest('hex');
    check('engine twin: pitch UP vs pitch DOWN renders DIFFER (the aim reaches the engine)',
      ha !== hb, `md5 ${ha.slice(0,8)} vs ${hb.slice(0,8)}`);
    px = [a.length, b.length];
  } catch (e) {
    check('engine twin render', false, String(e).slice(0, 200));
  }
}

check('NO page errors', errors.length === 0, errors.join(' | '));
await browser.close();
const nPass = results.filter(r => r[1]).length;
console.log(`\nw93b2 camtrack+aim audit: ${nPass}/${results.length} PASS`);
process.exit(nPass === results.length ? 0 : 1);
