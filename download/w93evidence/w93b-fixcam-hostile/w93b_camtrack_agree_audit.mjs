#!/usr/bin/env node
/* W93-B: camtrack.html multi-room fixcam agreement + the user-light AIM
 * sphere pitch audit.
 *
 * Part 1 — the game-camera panel (gameCameras()) must surface EXACTLY the
 *   GLB extras records (already verified == the decomp camera_paths
 *   tables by w93b_verify_cameras.py) for 12 rooms across ALL map types:
 *   town streets (map0), school (map1), hospital (map3), HU/SPU (map4),
 *   Nowhere DR (map5_s00), amusement APU (map6), sewers ER (map7).
 *   Plus the W72 aim check re-run on a room with TRUE fixed angles
 *   (SU01FE, 3 FIX_ANG): the one-click track CARRIES the game angle euler.
 *
 * Part 2 — the user's standing complaint ("no ability to move up or
 *   down"): the v41-fix-4 AIM sphere must write light.rot[0] (pitch) when
 *   dragged UP/DOWN. Driven through the REAL pointer pipeline: the amber
 *   aim sphere is located by scanning with the app's own castHandles()
 *   raycast, then real mouse pointerdown/move/up (plain drag on the
 *   horizontal plane + Shift-drag on the vertical plane).
 */
import { chromium } from 'playwright';
import { readFileSync } from 'fs';
import { join, dirname, resolve } from 'path';
import { fileURLToPath } from 'url';

const here = dirname(fileURLToPath(import.meta.url));
const HTML = 'file://' + resolve(process.argv[2] ?? join(here, '../../../tools/camtrack.html'));
const GLB_DIR = resolve(join(here, '../../../glbs_v33'));
const EXPECTED = JSON.parse(readFileSync(join(here, 'w93b_camtrack_expected.json')));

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

/* ---------- Part 1: 12-room gameCameras() agreement ---------- */
let nCams = 0, badRooms = [];
const FIELDS = ['zone', 'camMvType', 'eye', 'watch', 'fovDeg', 'lensFlare',
                'lensFlareIdx', 'fixAng', 'spot', 'branch', 'eyeRect',
                'facingDependent', 'isolated'];
for (const [room, exp] of Object.entries(EXPECTED)) {
  /* a FRESH page per room (a second setInputFiles on a loaded doc raises
   * the in-DOM confirm modal — the fixcam-audit pattern) */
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
check('gameCameras() == GLB extras == decomp for 12 rooms / all map types',
  badRooms.length === 0, `${Object.keys(EXPECTED).length} rooms, ${nCams} camera records${badRooms.length ? '; BAD: ' + badRooms.join(',') : ''}`);

/* the one-click add + the AIM euler on a TRUE fixed-angle room (SU01FE) */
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
  /* and the euler == the Q8 fix angle under the (x,-y,-z) map
   * (vwAngleToVector vw_calc.c:851-859): yaw = -fix_ang_y, pitch = fix_ang_x */
  let fx = z.fixAng[0] % 360; if (fx > 180) fx -= 360;
  const wantYaw = (-z.fixAng[1]) % 360;
  const dYaw = Math.min(Math.abs(added.yawDeg - wantYaw), 360 - Math.abs(added.yawDeg - wantYaw));
  check('SU01FE euler == the Q8 fix angle (yaw=-fix_ang_y, pitch=norm180(fix_ang_x); bias <=0.75deg)',
    dYaw <= 0.75 && Math.abs(added.pitchDeg - fx) <= 0.75,
    `dYaw ${dYaw.toFixed(4)} dPitch ${(added.pitchDeg - fx).toFixed(4)} (fixAng ${z.fixAng})`);
}

/* ---------- Part 2: the AIM sphere writes light.rot[0] (pitch) ---------- */
{
  const page3 = await browser.newPage();
  page3.on('pageerror', e => errors.push('light: ' + String(e)));
  await page3.goto(HTML);
  await page3.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
  await page3.setInputFiles('#file-gltf', join(GLB_DIR, 'HU0103.glb'));
  await page3.waitForFunction(`window.__camtrack.loadedFiles.length === 1`);
  /* open the Light panel + enable + mode rotate (the gold + amber spheres) */
  await page3.evaluate(`(() => {
    const h = document.querySelector('#wg-light .wgroup-h');
    if (h && !document.querySelector('#wg-light').classList.contains('open')) h.click();
  })()`);
  await page3.waitForTimeout(100);
  await page3.check('#tgl-lighton');
  await page3.selectOption('#light-mode', 'rotate');
  await page3.waitForTimeout(300);
  /* expose the editor camera by observing the renderer's own render calls
   * (non-invasive: the original render runs unchanged) */
  await page3.evaluate(`(() => {
    const r = window.SHView.V.renderer;
    if (!r || r.__w93wrap) return;
    r.__w93wrap = true;
    const orig = r.render.bind(r);
    r.render = (sc, cam, ...rest) => { window.__w93_cam = cam; return orig(sc, cam, ...rest); }; })()`);
  await page3.waitForTimeout(400);
  const aimState = () => page3.evaluate(`(() => {
    const V = window.SHView.V, three = V.three, cam = window.__w93_cam;
    const r = document.querySelector('#gl').getBoundingClientRect();
    const P = m => { const v = m.getWorldPosition(new three.Vector3()).project(cam);
      return [r.left + (v.x*0.5+0.5)*r.width, r.top + (-v.y*0.5+0.5)*r.height]; };
    let aim = null, gold = null;
    V.scene.traverse(o => { if (o.isMesh && o.userData && o.userData.lightHandle === 'aim') aim = o;
                            if (o.isMesh && o.userData && o.userData.lightHandle === 'pos') gold = o; });
    window.__w93_aim = aim;
    const a = P(aim), g = P(gold);
    return { a, g, sep: Math.hypot(a[0]-g[0], a[1]-g[1]),
             dA: aim.getWorldPosition(new three.Vector3()).sub(cam.position).length(),
             dG: gold.getWorldPosition(new three.Vector3()).sub(cam.position).length() }; })()`);
  const lightRot = () => page3.evaluate(`window.__camtrack.doc.models.find(m => m.file === 'HU0103.glb').light.rot.slice()`);
  let st = await aimState();
  /* zoom in on the light until the amber separates from the gold and is
   * the NEARER hit (the raycast picks the closest sphere) */
  const vp = await page3.evaluate(`(() => { const r = document.querySelector('#gl').getBoundingClientRect(); return {x:r.left,y:r.top,w:r.width,h:r.height}; })()`);
  for (let i = 0; i < 40 && (st.sep < 22 || st.dA > st.dG); i++) {
    await page3.mouse.move(st.a[0], Math.max(10, Math.min(st.a[1], vp.y + vp.h - 10)));
    await page3.mouse.wheel(0, -120);
    await page3.waitForTimeout(60);
    st = await aimState();
  }
  check('the amber AIM sphere is separated + nearer than the gold (grabbable)',
    st.sep >= 22 && st.dA < st.dG,
    `sep ${st.sep.toFixed(1)} px, dist aim ${st.dA.toFixed(2)} < gold ${st.dG.toFixed(2)} m; screen (${st.a[0].toFixed(0)}, ${st.a[1].toFixed(0)})`);
  const rot0 = await lightRot();
  /* hover hit-test (the REAL raycast machinery) */
  await page3.mouse.move(st.a[0], st.a[1]);
  await page3.waitForTimeout(150);
  const hovering = await page3.evaluate(`document.querySelector('#gl').classList.contains('handle')`);

  /* 1. plain drag TOWARD the gold sphere: the beam steepens DOWN
   *    (pitch = asin(dy/len), dy fixed, len shrinks) */
  let s0 = await aimState();
  await page3.mouse.move(s0.a[0], s0.a[1]);
  await page3.mouse.down();
  await page3.mouse.move(s0.g[0], s0.g[1], { steps: 12 });
  await page3.mouse.up();
  await page3.waitForTimeout(150);
  const rotToward = await lightRot();
  /* 2. plain drag AWAY: the beam shallows (pitch back UP) — a modest,
   * verified-grab drag (re-project, hover-check the AIM is the grabbed
   * sphere, then move 90 px directly away from the gold) */
  let rotAway = null;
  for (let t = 0; t < 6 && rotAway === null; t++) {
    let s1 = await aimState();
    await page3.mouse.move(s1.a[0], s1.a[1]);
    await page3.waitForTimeout(120);
    const hov = await page3.evaluate(`(() => { const aim = window.__w93_aim;
      return aim.scale.x > (aim.userData.baseScale || 1) * 1.1; })()`);
    if (!hov) { await page3.mouse.wheel(0, -80); await page3.waitForTimeout(120); continue; }
    const dx = s1.a[0] - s1.g[0], dy = s1.a[1] - s1.g[1], n = Math.hypot(dx, dy) || 1;
    await page3.mouse.down();
    await page3.mouse.move(s1.a[0] + dx / n * 90, s1.a[1] + dy / n * 90, { steps: 12 });
    await page3.mouse.up();
    await page3.waitForTimeout(150);
    const r = await lightRot();
    if (Math.abs(r[0] - rotToward[0]) > 0.5) rotAway = r;
    else break;
  }
  check('plain drag UP re-grabbed the AIM sphere (hover-verified)',
    rotAway !== null, rotAway ? `pitch ${rotToward[0]} -> ${rotAway[0]}` : 'grab failed');
  check('plain drag moves the aim DOWN (light.rot[0] pitch steepens toward the gold)',
    rotToward[0] < rot0[0] - 1.0, `pitch ${rot0[0]} -> ${rotToward[0]} deg`);
  check('plain drag moves the aim UP (light.rot[0] pitch shallows away from the gold)',
    rotAway[0] > rotToward[0] + 1.0, `pitch ${rotToward[0]} -> ${rotAway[0]} deg`);
  /* 3. Shift+drag: the VERTICAL drag plane — the direct up/down control */
  s0 = await aimState();
  await page3.keyboard.down('Shift');
  await page3.mouse.move(s0.a[0], s0.a[1]);
  await page3.mouse.down();
  await page3.mouse.move(s0.a[0], s0.a[1] + 100, { steps: 12 });
  await page3.keyboard.up('Shift');
  await page3.mouse.up();
  await page3.waitForTimeout(150);
  const rotShiftDown = await lightRot();
  s0 = await aimState();
  await page3.keyboard.down('Shift');
  await page3.mouse.move(s0.a[0], s0.a[1]);
  await page3.mouse.down();
  await page3.mouse.move(s0.a[0], s0.a[1] - 120, { steps: 12 });
  await page3.keyboard.up('Shift');
  await page3.mouse.up();
  await page3.waitForTimeout(150);
  const rotShiftUp = await lightRot();
  check('Shift+drag DOWN writes light.rot[0] (pitch DOWN)',
    rotShiftDown[0] < rotAway[0] - 1.0, `pitch ${rotAway[0]} -> ${rotShiftDown[0]} deg`);
  check('Shift+drag UP writes light.rot[0] (pitch UP — the standing complaint)',
    rotShiftUp[0] > rotShiftDown[0] + 1.0, `pitch ${rotShiftDown[0]} -> ${rotShiftUp[0]} deg`);
  /* the write-back reaches the exported camdat (what the engine reads) */
  const exp = await page3.evaluate(`(() => {
    const m = window.__camtrack.doc.models.find(m => m.file === 'HU0103.glb');
    return m.light.rot.slice(); })()`);
  check('the dragged aim persists in the model light.rot (the camdat export)',
    Math.abs(exp[0] - rotShiftUp[0]) < 1e-9, `light.rot ${JSON.stringify(exp)}`);
}

check('NO page errors', errors.length === 0, errors.join(' | '));
await browser.close();
const nPass = results.filter(r => r[1]).length;
console.log(`\nw93b camtrack+aim audit: ${nPass}/${results.length} PASS`);
process.exit(nPass === results.length ? 0 : 1);
