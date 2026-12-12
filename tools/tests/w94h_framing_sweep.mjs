#!/usr/bin/env node
/* W94-H sweep: the staged-propAnims AABB pollution class vs the shRoomBox
 * fix (tools/camtrack.html registerModel). The ripper stages OVERLAY-level
 * propAnims rows at their WORLD positions in EVERY room of the overlay
 * (the verbatim decomp data — e.g. APU00FF/APUFFFE both carry the whole
 * MAP6_S04 amusement-park carousel/ferris cluster, map6_s04_2.c:3420-3423
 * D_800ED740 = Q12(20.0f,0,100.0f), the 10 WorldObjects_Add ring
 * :3615-3643), so Box3.setFromObject ballooned the room AABB — and the
 * v41 dark-room framing parked the orbit eye outside the room in the
 * 14-15 m night fog (the owner's "APU00FF/APUFFFE do not work on
 * camtrack"). The fix (shRoomBox) skips the staged subtrees
 * (userData.animInst — the same field applySh1xPropAnims reads,
 * camtrack.html:12459). This sweep proves, per polluted room:
 *   1. the GLB's ALL-mesh box IS polluted (balloon > 5 m vs the static box
 *      computed independently here from the GLB JSON, skipping every node
 *      that carries extras.animInst or descends from one);
 *   2. the page's RECORDED box (rawDoc.models[].bounds — what the
 *      dark-room framing consumes) equals that static box (< 5 m/axis);
 *   3. for a DARK boot preset (envPairIsDark — the page's own
 *      SH_MAP_EFFECTS_INFOS table read back through window.SHCore), the
 *      fixed-frame eye derived from the recorded box
 *      (camtrack.html:8819-8823: min+sz*0.12 / min+min(sz.y*0.25,1.8))
 *      sits INSIDE the static-geometry box.
 * The room set = the census of glbs_v33 (60 served rooms): every room
 * whose all-mesh box balloons > 5 m over the static box (11 rooms; the
 * two APU rooms + 9 more). exit 0 = all PASS. */
import { chromium } from 'playwright';
import { readFileSync } from 'fs';
import { join, resolve, dirname } from 'path';
import { fileURLToPath } from 'url';

const here = dirname(fileURLToPath(import.meta.url));
const HTML = 'file://' + resolve(join(here, '..', '..', 'tools', 'camtrack.html'));
const V33 = join(here, '..', '..', 'glbs_v33');
const ROOMS = ['APU00FF', 'APUFFFE', 'ER01FE', 'ER02FC', 'ERFCFC', 'ERFCFF',
               'HP0003', 'HP0201', 'HU01FF', 'THR05FE', 'THRFE08'];

function glbJson(path) {
  const data = readFileSync(path);
  const jlen = data.readUInt32LE(12);
  return JSON.parse(data.slice(20, 20 + jlen).toString('utf-8'));
}

/* The static / all-mesh boxes from the GLB JSON (POSITION accessor
 * min/max + the node translation chain — the same arithmetic as
 * shRoomBox's geometry.boundingBox + matrixWorld union). */
function glbBoxes(j) {
  const parent = {};
  for (let i = 0; i < j.nodes.length; i++)
    for (const c of (j.nodes[i].children || [])) parent[c] = i;
  const staged = i => {
    for (let k = i; k !== undefined && k !== -1; k = parent[k]) {
      const e = j.nodes[k].extras;
      if (e && e.animInst != null) return true;
    }
    return false;
  };
  const box = onlyStatic => {
    const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
    for (let i = 0; i < j.nodes.length; i++) {
      const n = j.nodes[i];
      if (!('mesh' in n)) continue;
      if (onlyStatic && staged(i)) continue;
      let t = [0, 0, 0];
      for (let k = i; k !== undefined && k !== -1; k = parent[k]) {
        const tr = j.nodes[k].translation;
        if (tr) t = [t[0] + tr[0], t[1] + tr[1], t[2] + tr[2]];
      }
      for (const p of j.meshes[n.mesh].primitives) {
        const a = j.accessors[p.attributes.POSITION];
        for (let c = 0; c < 3; c++) {
          lo[c] = Math.min(lo[c], a.min[c] + t[c]);
          hi[c] = Math.max(hi[c], a.max[c] + t[c]);
        }
      }
    }
    return { lo, hi };
  };
  return { staticBox: box(true), allBox: box(false) };
}

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
const errors = [];
page.on('pageerror', e => errors.push(String(e)));
await page.goto(HTML);
await page.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
let fails = 0;
for (const room of ROOMS) {
  await page.setInputFiles('#file-gltf', join(V33, room + '.glb'));
  await page.waitForFunction(`window.__camtrack.loadedFiles.some(f => f.endsWith("${room}.glb"))`,
    null, { timeout: 30000 });
  await page.waitForTimeout(250);
  /* the page's OWN state: the recorded bounds (what the framing consumes)
   * + the boot env pair + the page's dark-preset table */
  const info = await page.evaluate(`(() => {
    const m = window.__camtrack.rawDoc.models.find(x => x.file.endsWith('${room}.glb'));
    const SC = window.SHCore;
    let isDark = false, pair = null;
    try {
      pair = m && m.env && m.env.pair ? m.env.pair : null;
      if (pair && SC && SC.SH_MAP_EFFECTS_INFOS) {
        const p = SC.SH_MAP_EFFECTS_INFOS[Math.max(0, Math.min(20, pair[0] | 0))];
        isDark = !!(p && Array.isArray(p.flags) && (p.flags[0] & SC.SHENV_FLAG_DARKENV));
      }
    } catch (e) {}
    return { bounds: m ? m.bounds : null, pair, isDark };
  })()`);
  const gb = glbBoxes(glbJson(join(V33, room + '.glb')));
  const b = info.bounds;
  if (!b) { console.log(`FAIL  ${room}: no recorded bounds`); fails++; }
  else {
    /* 1. the GLB all-mesh box IS polluted (the class membership) */
    const balloon = Math.max(...[0, 1, 2].map(i =>
      Math.max(Math.abs(gb.allBox.lo[i] - gb.staticBox.lo[i]), Math.abs(gb.allBox.hi[i] - gb.staticBox.hi[i]))));
    /* 2. the recorded box == the static box (the fix) */
    const boxMatches = [0, 1, 2].every(i =>
      Math.abs(b.min[i] - gb.staticBox.lo[i]) < 5 && Math.abs(b.max[i] - gb.staticBox.hi[i]) < 5);
    /* 3. dark boot rooms: the fixed-frame eye inside the static box */
    const sz = [0, 1, 2].map(i => Math.max(b.max[i] - b.min[i], 0.1));
    const eye = [b.min[0] + sz[0] * 0.12, b.min[1] + Math.min(sz[1] * 0.25, 1.8), b.min[2] + sz[2] * 0.12];
    const inside = eye.every((v, i) => v >= gb.staticBox.lo[i] - 2 && v <= gb.staticBox.hi[i] + 2);
    const ok = balloon > 5 && boxMatches && (!info.isDark || inside);
    if (!ok) fails++;
    console.log(`${ok ? 'PASS' : 'FAIL'}  ${room}: balloon ${balloon.toFixed(1)} m; recorded z [${b.min[2].toFixed(1)},${b.max[2].toFixed(1)}] == static z [${gb.staticBox.lo[2].toFixed(1)},${gb.staticBox.hi[2].toFixed(1)}]` +
      (boxMatches ? '' : ' MISMATCH') + `; pair {${info.pair}}${info.isDark ? ` dark — frame eye ${eye.map(v => v.toFixed(1)).join(',')} ${inside ? 'INSIDE' : 'OUTSIDE'} static` : ' (classic framing)'}`);
  }
  await page.reload();
  await page.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
}
console.log(errors.length ? 'page errors: ' + errors.join(' | ') : 'no page errors');
console.log(`W94-H framing sweep: ${ROOMS.length - fails}/${ROOMS.length} PASS`);
await browser.close();
process.exit(fails ? 1 : 0);
