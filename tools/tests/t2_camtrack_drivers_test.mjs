#!/usr/bin/env node
/* T2-camtrack-drivers — the Node tick-match harness.
 *
 * W87-j REFRESH (2026-12-03, vs PoC v33.133): the original v34-era
 * replication of the engine discipline had gone STALE on three engine
 * changes and reported 954 FALSE FAILS against current main. Updated to
 * the CURRENT --shot contract (all verified against sh1_main.c and
 * re-proven: 3294 checks, 0 FAILS, 0 warns over the 28 room x t combos):
 *   1. v43 (E-19/20-1): the shot path is now M = floor(t*30) REAL
 *      dt=1/30 ticks, POST-advance, + ONE final dt=0 hold call — the old
 *      "dt=0 init + (M-1) real + dt=0" left every accumulator one tick
 *      behind (ferris master engine 60x6189 vs port 59x6189 at t=2).
 *   2. v44 (C-6): sh1x_anims_tick takes the per-tick CAMERA (glTF) for
 *      the driveGate PLAYER_NEAR_POS rects — the harness cam (0,8,40)
 *      sits inside the ferris rect / outside the lissajous rect, so the
 *      port without the cam argument ticked rides the engine freezes
 *      (APUFFFE diverged by up to 7.9 m).
 *   3. v39: sh1x_waterfall_tick runs next to every FIRED tick
 *      (sh1_preview.c:326 window path / sh1_main.c:6029 shot path) and draws from the SHARED rng seed when the cam
 *      is in the stream's chunk — skipping it desynced every other RNG
 *      consumer in waterfall rooms (SUFE00 doorRattle, SU0203 spinRng).
 * Runs from anywhere; defaults resolve inside THIS repo checkout.
 *
 * Verifies the SH1X driver port embedded in tools/camtrack.html against the
 * PoC v34 ENGINE (fog_poc) on the sh1_anim_rooms_v33 corpus:
 *   1. extracts the SH1X-DRIVERS block from camtrack.html (the tested code IS
 *      the shipped code — no copy),
 *   2. reads each GLB with a minimal reader that mirrors the engine's
 *      glb_walk_node item build (per-primitive items, node names, node
 *      extras animInst, composed world matrices, vertex centroids),
 *   3. replicates the ENGINE'S deterministic-shot tick discipline exactly
 *      (src/sh1_main.c:5984-6032): M = floor(t*30) real dt=1/30 ticks,
 *      post-advance, + ONE final dt=0 hold call,
 *   4. compares, per room: [animstate] cur/fanAng/master/pend/vel/rawVy,
 *      [animbind] (item->anim assignment), APPLY rotQ12/t per item, the
 *      rngWalk RWDBG trace per tick call, and the tvNoise TVDBG trace.
 *
 * Usage: node t2_camtrack_drivers_test.mjs [camtrack.html] [roomsRoot]
 * (defaults resolve from THIS script's dir: <root>/../repos/PoC/tools/
 * camtrack.html and <root>/../download/sh1_anim_rooms_v33 — the script
 * lives at my-project/scripts). SELF-CONTAINED: if a reference log is
 * missing, the ENGINE itself is run (fog_poc, SH1X_ANIM_DEBUG=1 +
 * FOGPOC_RWDBG=1 + FOGPOC_TVDBG=1, the fixed dummy camdat, one --shot per
 * room/t) to regenerate it — the tick-match always compares against REAL
 * engine output, never stale hand-written numbers.
 */
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';

const HERE = import.meta.dirname;
const args = process.argv.slice(2);
const HTML = path.resolve(args[0] || path.join(HERE, '..', 'camtrack.html'));
const ROOMS = path.resolve(args[1] || path.join(HERE, '..', '..', 'glbs_v33'));
const REF = path.join(HERE, 't2_ref');   /* generated; self-regenerates */
fs.mkdirSync(REF, { recursive: true }); /* W93: fresh-checkout bootstrap — the regen dir is gitignored (ENOENT at the writeFileSync below otherwise) */
const ENGINE = path.join(HERE, '..', '..', 'fog_poc');
const CAMDAT = path.join(REF, 'dummy.camdat.json');

/* the fixed camdat the engine runs with (a single fixed track, once) */
function ensureCamdat() {
  if (fs.existsSync(CAMDAT)) return;
  fs.mkdirSync(path.dirname(CAMDAT), { recursive: true });
  fs.writeFileSync(CAMDAT, JSON.stringify({
    format: 'camtrack.camdat/1',
    models: [{
      file: 'PLACEHOLDER.glb',
      tracks: [{ id: 't0', type: 'fixed', name: 'fixed0', enabled: true,
        position: [0, 3, 0], yawDeg: 0, pitchDeg: 0, loopMode: 'once' }]
    }]
  }, null, 2));
}

/* regenerate a missing reference log by RUNNING THE ENGINE (the shot path,
 * src/sh1_main.c:5929-6079: whole 1/30 ticks from t=0 + the final render that
 * prints [animstate]/[animbind]/APPLY/RWDBG/TVDBG to stderr)
 *
 * W93-primary: the STALE-REF GUARD. The logs used to be reused whenever
 * present — but a GLB corpus refresh (extras/propAnims re-emission) changes
 * the engine output while the cached log keeps the OLD output, so the
 * harness fails with engine-vs-port count/bind/order mismatches that look
 * like real regressions (bit W92-c on 2026-12-11 with a stale t2_ref from
 * a pre-regen run; bit the W93 primary the same day after the W93-G2
 * corpus propAnims merge: 3267/0/14 -> clean-tree re-run 3294/0/0). The
 * guard: a manifest of (engine binary size+mtime, camtrack.html size+mtime,
 * every room GLB size+mtime) — ANY drift wipes the .log files and
 * regenerates. The engine + the page are part of the same contract: an
 * engine change can alter [animstate] exactly like a GLB change can. */
const T2_ROOMS2 = ['APU00FF', 'APUFFFE', 'APU0002'];
const T2_ROOMS5 = ['SPU0401', 'APU00FF', 'APUFFFE', 'APU0002', 'SU00FF', 'SPU0100', 'DRU0100',
  'ER02FC', 'ER01FC', 'SUFE00', 'THRF9FD', 'THRF906', 'ER01FE', 'ER0201',
  'ERFDFE', 'SPU03FD', 'ER03FD', 'SU0203', 'SCFE00', 'DRFD00', 'SUFFFE'];
const T2_ROOMS12 = ['SCFE00', 'SUFE00', 'DRU0100', 'APU00FF'];   /* RNG-branch depth */
function refManifest() {
  const parts = [];
  const st = fs.statSync(ENGINE);
  parts.push('engine=' + st.size + ':' + Math.floor(st.mtimeMs));
  const h = fs.statSync(HTML);
  parts.push('html=' + h.size + ':' + Math.floor(h.mtimeMs));
  for (const room of [...new Set([...T2_ROOMS2, ...T2_ROOMS5, ...T2_ROOMS12])]) {
    const s = fs.statSync(path.join(ROOMS, room + '.glb'));
    parts.push(room + '=' + s.size + ':' + Math.floor(s.mtimeMs));
  }
  return parts.join('\n');
}
function ensureRef(room, t) {
  const man = path.join(REF, 'manifest.txt');
  let manOk = false;
  try { manOk = fs.readFileSync(man, 'utf8') === refManifest(); } catch {}
  if (!manOk) {
    fs.mkdirSync(REF, { recursive: true });
    for (const f of fs.readdirSync(REF))
      if (f.endsWith('.log')) fs.rmSync(path.join(REF, f));
    fs.writeFileSync(man, refManifest());
  }
  const log = path.join(REF, room + '_t' + t + '.log');
  if (fs.existsSync(log)) return;
  if (!fs.existsSync(ENGINE)) throw new Error('engine not found: ' + ENGINE);
  ensureCamdat();
  fs.mkdirSync(REF, { recursive: true });
  const out = '/tmp/t2_shots';
  fs.mkdirSync(out, { recursive: true });
  const res = spawnSync(ENGINE, [
    '--glb', path.join(ROOMS, room + '.glb'),
    '--camdat', CAMDAT, '--maplink', '0',
    '--cam', '0', '8', '40', '0', '0', '0', '60',
    '--out', out,
    '--shot', 't=' + t + ',file=' + room + '_' + t + '.png'
  ], { env: { ...process.env, SH1X_ANIM_DEBUG: '1', FOGPOC_RWDBG: '1', FOGPOC_TVDBG: '1' },
       encoding: 'utf8' });
  if (res.status !== 0)
    throw new Error('engine failed for ' + room + ' t=' + t + ': ' + (res.stderr || '').slice(-500));
  fs.writeFileSync(log, res.stderr);
}

/* ---- 1. extract + evaluate the driver block from the page ------------- */
const html = fs.readFileSync(HTML, 'utf8');
const m = html.match(/\/\* ==== SH1X-DRIVERS-BEGIN ==== \*\/([\s\S]*?)\/\* ==== SH1X-DRIVERS-END ==== \*\//);
if (!m) { console.error('SH1X-DRIVERS block not found in ' + HTML); process.exit(1); }
const block = '/* ==== SH1X-DRIVERS-BEGIN ==== */' + m[1] + '/* ==== SH1X-DRIVERS-END ==== */';
const factory = new Function(block + '\n;return {sh1xDriverInit, sh1xDriverTick, sh1xWaterfallTick, sh1xDriverPose, sh1xDriverApplyNum, sh1xDriverBind, sh1xDriverDebugState, sh1xSinQ12, sh1xCosQ12};');
const D = factory();
fs.writeFileSync(path.join(REF, 't2_extracted_block.js'), block);

/* ---- 2. the mini GLB reader (mirrors fog_poc.c glb_walk_node) --------- */
function mat4Mul(a, b) {  /* column-major a*b (src/sh1_math.c:30 mat4_mul) */
  const r = new Float64Array(16);
  for (let c = 0; c < 4; c++) for (let rr = 0; rr < 4; rr++) {
    let s = 0;
    for (let k = 0; k < 4; k++) s += a[k * 4 + rr] * b[c * 4 + k];
    r[c * 4 + rr] = s;
  }
  return r;
}
function nodeMatrix(node) {  /* src/sh1_sh1x_ot.c:53 glb_walk_node */
  if (Array.isArray(node.matrix) && node.matrix.length >= 16)
    return Float64Array.from(node.matrix);
  const t = Array.isArray(node.translation) ? node.translation : [0, 0, 0];
  const s = Array.isArray(node.scale) ? node.scale : [1, 1, 1];
  const q = Array.isArray(node.rotation) && node.rotation.length >= 4
    ? node.rotation : [0, 0, 0, 1];
  const [x, y, z, w] = q;
  const r = new Float64Array(16);
  r[0] = (1 - 2 * (y * y + z * z)) * s[0];
  r[1] = 2 * (x * y + w * z) * s[0];
  r[2] = 2 * (x * z - w * y) * s[0];
  r[4] = 2 * (x * y - w * z) * s[1];
  r[5] = (1 - 2 * (x * x + z * z)) * s[1];
  r[6] = 2 * (y * z + w * x) * s[1];
  r[8] = 2 * (x * z + w * y) * s[2];
  r[9] = 2 * (y * z - w * x) * s[2];
  r[10] = (1 - 2 * (x * x + y * y)) * s[2];
  r[12] = t[0]; r[13] = t[1]; r[14] = t[2]; r[15] = 1;
  return r;
}
function readGlb(file) {
  const buf = fs.readFileSync(file);
  if (buf.readUInt32LE(0) !== 0x46546C67) throw new Error('not a GLB');
  const jlen = buf.readUInt32LE(12);
  const json = JSON.parse(buf.slice(20, 20 + jlen).toString('utf8'));
  let off = 20 + jlen, bin = null;
  while (off + 8 <= buf.length) {
    const clen = buf.readUInt32LE(off), ctype = buf.readUInt32LE(off + 4);
    if (ctype === 0x4E49424A) off += 8 + clen;       /* BIN_CHUNK_HEADER */
    else if (ctype === 0x004E4942 || ctype === 0x4E494242) { bin = buf.slice(off + 8, off + 8 + clen); off += 8 + clen; }
    else off += 8 + clen;
  }
  /* accessor reader (float32 POSITION) */
  function accView(accIdx) {
    const acc = json.accessors[accIdx];
    const bv = json.bufferViews[acc.bufferView];
    const compSize = acc.componentType === 5126 ? 4 : acc.componentType === 5123 ? 2 : 4;
    const comps = acc.type === 'VEC3' ? 3 : acc.type === 'VEC2' ? 2 : 1;
    const stride = bv.byteStride || comps * compSize;
    const base = (bv.byteOffset || 0) + (acc.byteOffset || 0) + (bin.byteOffset || 0);
    return { acc, base, stride, comps, compSize, bin: bin.buffer };
  }
  function accGet(v, i, comp) {
    const o = v.base + i * v.stride + comp * v.compSize;
    if (v.compSize === 4) return v.bin.readFloatLE ? v.bin.readFloatLE(o) : new Float32Array(v.bin, o, 1)[0];
    return new Uint16Array(v.bin, o, 1)[0];
  }
  /* walk the node graph exactly like glb_walk_node (DFS, scene root order);
   * one item per primitive that has POSITION + TEXCOORD_0 with equal counts */
  const items = [];
  const meshes = json.meshes;
  function walk(nodeIdx, parent) {
    const node = json.nodes[nodeIdx];
    if (!node) return;
    const world = mat4Mul(parent, nodeMatrix(node));
    const ex = node.extras || {};
    const posedInst = typeof ex.animInst === 'number' ? ex.animInst : -1;
    if (typeof node.mesh === 'number' && meshes[node.mesh]) {
      const prims = meshes[node.mesh].primitives || [];
      for (const prim of prims) {
        const attrs = prim.attributes || {};
        if (attrs.POSITION === undefined || attrs.TEXCOORD_0 === undefined) continue;
        const pv = accView(attrs.POSITION);
        const uv = accView(attrs.TEXCOORD_0);
        if (pv.acc.componentType !== 5126) continue;
        if (pv.acc.count !== uv.acc.count) continue;
        /* vertex centroid (src/sh1_render.c:2048-2053) */
        let cx = 0, cy = 0, cz = 0;
        const n = pv.acc.count;
        for (let i = 0; i < n; i++) {
          cx += accGet(pv, i, 0); cy += accGet(pv, i, 1); cz += accGet(pv, i, 2);
        }
        cx /= n; cy /= n; cz /= n;
        /* M * c (src/sh1_render.c:2054-2063) */
        const wx = world[0] * cx + world[4] * cy + world[8] * cz + world[12];
        const wy = world[1] * cx + world[5] * cy + world[9] * cz + world[13];
        const wz = world[2] * cx + world[6] * cy + world[10] * cz + world[14];
        items.push({
          name: node.name || '', posedInst,
          tx: world[12], ty: world[13], tz: world[14],
          cx: wx, cy: wy, cz: wz,
          animIdx: -1, animInst: 0
        });
      }
    }
    for (const c of (node.children || [])) walk(c, world);
  }
  for (const r of json.scenes[0].nodes) walk(r, new Float64Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]));
  const sh1x = json.scenes[0].extras && json.scenes[0].extras.SH1X;
  return { json, items, propAnims: sh1x ? sh1x.propAnims : [], header: sh1x ? sh1x.header : {} };
}

/* ---- 3. the engine reference log parser ------------------------------- */
function parseRef(text) {
  const ref = { state: [], bind: [], apply: [], rw: [], tv: [] };
  for (const line of text.split('\n')) {
    let mm;
    if ((mm = line.match(/^\[animstate\] t\? cur=\((-?[\d.]+),(-?[\d.]+),(-?[\d.]+)\) (\S+)(.*)$/))) {
      const st = { cur: [+mm[1], +mm[2], +mm[3]], object: mm[4], extra: mm[5] };
      let e;
      if ((e = st.extra.match(/fanAng\[0\]=(-?\d+) fanAng\[6\]=(-?\d+) fanAng\[7\]=(-?\d+) fanAng\[15\]=(-?\d+)/)))
        st.fanAng = [+e[1], +e[2], +e[3], +e[4]];
      if ((e = st.extra.match(/master=(-?\d+) pend=\((-?\d+),(-?\d+),(-?\d+),(-?\d+)\) vel=\((-?\d+),(-?\d+),(-?\d+),(-?\d+)\)/)))
        st.ferris = { master: +e[1], pend: [+e[2], +e[3], +e[4], +e[5]], vel: [+e[6], +e[7], +e[8], +e[9]] };
      if ((e = st.extra.match(/rawVy=(-?\d+) rawVel=(-?\d+)/)))
        st.raw = { vy: +e[1], vel: +e[2] };
      ref.state.push(st);
    } else if ((mm = line.match(/^\[animbind\] item (\d+) '(.*?)' -> anim (\d+) \((.*?)\)$/))) {
      ref.bind.push({ item: +mm[1], name: mm[2], anim: +mm[3], object: mm[4] });
    } else if ((mm = line.match(/^APPLY '(.*?)' rotQ12=\((-?\d+),(-?\d+),(-?\d+)\) t=\((-?[\d.]+),(-?[\d.]+),(-?[\d.]+)\)$/))) {
      ref.apply.push({ name: mm[1], rotQ12: [+mm[2], +mm[3], +mm[4]], t: [+mm[5], +mm[6], +mm[7]] });
    } else if ((mm = line.match(/^RWDBG vy=(-?\d+) velVy=(-?\d+) vz=(-?\d+) velVz=(-?\d+) rot=(-?\d+) posZ=(-?[\d.]+)$/))) {
      ref.rw.push({ vy: +mm[1], velVy: +mm[2], vz: +mm[3], velVz: +mm[4], rot: +mm[5], posZ: +mm[6] });
    } else if ((mm = line.match(/^TVDBG ch=(-?\d+) sub=(-?\d+) t=(-?\d+) dur=(-?\d+) slot=(-?\d+) u=(-?\d+) v=(-?\d+) pat=(-?\d+) patT=(-?\d+) done=(-?\d+) lcg=([0-9a-f]{8})\/([0-9a-f]{8})$/))) {
      ref.tv.push({ ch: +mm[1], sub: +mm[2], t: +mm[3], dur: +mm[4], slot: +mm[5], u: +mm[6], v: +mm[7], pat: +mm[8], patT: +mm[9], done: +mm[10], lcg: [mm[11], mm[12]] });
    }
  }
  return ref;
}

/* ---- 4. the tick discipline — W87-j UPDATE for the v43+ engine ----
 * The old v34 replication (1x dt=0 init + (M-1)x dt=1/30 + 1x dt=0) is
 * STALE: v43 (E-19/20-1) moved the shot-path anim sync to POST-advance
 * (sh1_main.c: tSim += tickDt; sh1x_anims_sync(tSim, &cp.pos)) and v44
 * (C-6) added the per-tick camera. The CURRENT --shot path is:
 *   M = floor(t*30) real dt=1/30 ticks (no dt=0 init), then ONE final
 *   dt=0 hold call at tSim=t — every call carries the camera (glTF). */
function engineTickSequence(t) {
  const M = Math.floor(t * 30 + 1e-9);   /* whole 1/30 ticks that fit in t */
  return M;                              /* calls: Mx dt=1/30 + 1x dt=0 hold */
}
const HARNESS_CAM = { x: 0, y: 8, z: 40 };  /* the --cam 0 8 40 passed to the engine */

/* ---- comparison helpers ----------------------------------------------- */
let fails = 0, warns = 0, pass = 0;
function fail(room, msg) { fails++; console.error('  FAIL [' + room + '] ' + msg); }
function warn(room, msg) { warns++; console.error('  warn [' + room + '] ' + msg); }
function ok() { pass++; }

function testRoom(room, t) {
  ensureRef(room, t);
  const ref = parseRef(fs.readFileSync(path.join(REF, room + '_t' + t + '.log'), 'utf8'));
  const glb = readGlb(path.join(ROOMS, room + '.glb'));
  /* the engine's DETERMINISTIC-SHOT order (src/sh1_main.c:5984-6032): the tick
   * sequence runs FIRST; sh1x_anims_bind fires inside the first
   * render_frame's sh1x_anims_draw_apply — i.e. AFTER all the ticks (the
   * gravityScatter seeding therefore happens post-ticks in this path; the
   * editor's realtime semantics bind at load instead — both are engine
   * behaviors, documented in the glue). */
  const S = D.sh1xDriverInit(glb.propAnims, glb.header, { animsDemo: true });

  /* the RWDBG/TVDBG per-tick traces (captured after every tick() call) */
  const hasRw = S.anims.some(a => a.driver === 17);
  const hasTv = S.anims.some(a => a.driver === 2);
  const rwTrace = [], tvTrace = [];
  /* afterCall(dt): the engine's per-tick debug prints — RWDBG prints after
   * EVERY tick() call (incl. the dt=0 ones, src/sh1_tvnoise.c:965-967 sits
   * inside the case body which runs unconditionally); TVDBG prints only when
   * dtRaw != 0 (the dt==0 break at the top of case 2 precedes it). */
  const afterCall = (dt) => {
    if (hasRw) {
      const a = S.anims.find(x => x.driver === 17);
      rwTrace.push({ vy: a.rwVy, velVy: a.rwVelVy, vz: a.rwVz, velVz: a.rwVelVz, rot: a.rwVy + a.rwRotBase, posZ: (a.rwVz + a.rwVzBaseQ12) / 4096 });
    }
    if (hasTv && dt !== 0) {
      const a = S.anims.find(x => x.driver === 2);
      /* v36: the tracked near screen (index 9) — the engine's TVDBG trace */
      const si = 9;
      tvTrace.push({ ch: a.tvChannel, sub: a.tvSub[si], t: a.tvTimer[si], dur: a.tvDur[si], slot: a.tvSlot[si], u: a.tvU[si], v: a.tvV[si], pat: a.tvPat[si], patT: a.tvPatT[si], done: a.tvDone[si], lcg: [pad8(a.lcgS1), pad8(a.lcgS2)] });
    }
  };
  /* the CURRENT engine shot sequence (v43 post-advance + v44 C-6 cam):
   * M real dt=1/30 ticks each with the camera, then ONE dt=0 hold call —
   * then the BIND (the first render_frame's draw_apply) */
  const M = engineTickSequence(t);
  for (let i = 0; i < M; i++) {
    D.sh1xDriverTick(S, 1 / 30, HARNESS_CAM); afterCall(1 / 30);
    /* v39: the engine calls sh1x_waterfall_tick next to every FIRED tick
     * (sh1_preview.c:326 window path / sh1_main.c:6029 shot path) — it draws from the
     * SHARED rng seed when the cam is in the stream's chunk (the WFDBG in=1
     * case), so skipping it here desynced every other RNG consumer in
     * waterfall rooms (SUFE00/SU0203). The hold call (dt=0) does NOT run it
     * (sh1_main.c:6032-6046 — the post-loop hold block). */
    D.sh1xWaterfallTick(S, HARNESS_CAM, (i + 1) / 30);
  }
  D.sh1xDriverTick(S, 0.0, HARNESS_CAM); afterCall(0.0);
  D.sh1xDriverBind(S, glb.items);   /* src/sh1_render.c:2621 — bind at the first render */

  /* the bind check: the engine's item->anim assignment (order-sensitive) */
  if (ref.bind.length !== glb.items.filter(i => i.animIdx >= 0).length) {
    warn(room, 'bind count: engine ' + ref.bind.length + ' vs port ' + glb.items.filter(i => i.animIdx >= 0).length);
  }
  for (const b of ref.bind) {
    const it = glb.items[b.item];
    if (!it) { fail(room, 'bind: no port item #' + b.item); continue; }
    if (it.name !== b.name) fail(room, 'bind item order: #' + b.item + " '" + it.name + "' vs engine '" + b.name + "'");
    else if (it.animIdx !== b.anim) fail(room, 'bind: item #' + b.item + " '" + b.name + "' -> port anim " + it.animIdx + ' vs engine ' + b.anim);
    else ok();
  }

  if (ref.rw.length) {
    if (ref.rw.length !== rwTrace.length) fail(room, 'RWDBG trace length: engine ' + ref.rw.length + ' vs port ' + rwTrace.length);
    for (let i = 0; i < Math.min(ref.rw.length, rwTrace.length); i++) {
      const e = ref.rw[i], p = rwTrace[i];
      if (e.vy !== p.vy || e.velVy !== p.velVy || e.vz !== p.vz || e.velVz !== p.velVz || e.rot !== p.rot)
        fail(room, 'RWDBG line ' + (i + 1) + ': engine(' + e.vy + ',' + e.velVy + ',' + e.vz + ',' + e.velVz + ',' + e.rot + ') port(' + p.vy + ',' + p.velVy + ',' + p.vz + ',' + p.velVz + ',' + p.rot + ')');
      else if (Math.abs(e.posZ - p.posZ) > 1e-4)
        warn(room, 'RWDBG posZ line ' + (i + 1) + ': engine ' + e.posZ + ' port ' + p.posZ.toFixed(6));
      else ok();
    }
  }
  if (ref.tv.length) {
    if (ref.tv.length !== tvTrace.length) fail(room, 'TVDBG trace length: engine ' + ref.tv.length + ' vs port ' + tvTrace.length + ' (dt=0 calls do not print)');
    for (let i = 0; i < Math.min(ref.tv.length, tvTrace.length); i++) {
      const e = ref.tv[i], p = tvTrace[i];
      const diff = (e.ch !== p.ch) + 0 + (e.sub !== p.sub) + (e.t !== p.t) + (e.dur !== p.dur) + (e.slot !== p.slot) + (e.u !== p.u) + (e.v !== p.v) + (e.pat !== p.pat) + (e.patT !== p.patT) + (e.done !== p.done) + (e.lcg[0] !== p.lcg[0]) + (e.lcg[1] !== p.lcg[1]);
      if (diff) fail(room, 'TVDBG line ' + (i + 1) + ': engine(ch' + e.ch + ',sub' + e.sub + ',t' + e.t + ',dur' + e.dur + ',slot' + e.slot + ',u' + e.u + ',v' + e.v + ',pat' + e.pat + ',patT' + e.patT + ',done' + e.done + ',lcg' + e.lcg + ') port(ch' + p.ch + ',sub' + p.sub + ',t' + p.t + ',dur' + p.dur + ',slot' + p.slot + ',u' + p.u + ',v' + p.v + ',pat' + p.pat + ',patT' + p.patT + ',done' + p.done + ',lcg' + p.lcg + ')');
      else ok();
    }
  }

  /* the [animstate] comparison (anim order) */
  if (ref.state.length !== S.anims.length)
    fail(room, 'anim count: engine ' + ref.state.length + ' vs port ' + S.anims.length);
  for (let i = 0; i < Math.min(ref.state.length, S.anims.length); i++) {
    const e = ref.state[i], a = S.anims[i];
    if (e.object !== a.object) { fail(room, 'anim order: #' + i + " '" + a.object + "' vs engine '" + e.object + "'"); continue; }
    let bad = false;
    for (let c = 0; c < 3; c++) if (Math.abs(a.cur[c] - e.cur[c]) > 0.01) { bad = true; }
    if (bad) fail(room, 'cur[' + a.object + ']: engine(' + e.cur + ') port(' + a.cur.map(x => x.toFixed(3)).join(',') + ')');
    else ok();
    if (e.fanAng) {
      const f = [a.fanAng[0], a.fanAng[6], a.fanAng[7], a.fanAng[15]];
      if (f.join() !== e.fanAng.join()) fail(room, 'fanAng[' + a.object + ']: engine(' + e.fanAng + ') port(' + f + ')');
      else ok();
    }
    if (e.ferris) {
      const mm = a.mvMaster, pd = a.mvPend.slice(0, 4), vl = a.mvPendVel.slice(0, 4);
      if (mm !== e.ferris.master) fail(room, 'ferris master[' + a.object + ']: engine ' + e.ferris.master + ' port ' + mm);
      else ok();
      if (pd.join() !== e.ferris.pend.join() || vl.join() !== e.ferris.vel.join())
        fail(room, 'ferris pend[' + a.object + ']: engine(' + e.ferris.pend + ' / ' + e.ferris.vel + ') port(' + pd + ' / ' + vl + ')');
      else ok();
    }
    if (e.raw) {
      if (a.rawVy !== e.raw.vy || a.rawVel !== e.raw.vel)
        fail(room, 'raw[' + a.object + ']: engine(' + e.raw.vy + ',' + e.raw.vel + ') port(' + a.rawVy + ',' + a.rawVel + ')');
      else ok();
    }
  }

  /* the APPLY comparison (item order; the engine prints per bound item) */
  const portApply = [];
  for (const it of glb.items) {
    if (it.animIdx < 0) continue;
    const ap = D.sh1xDriverApplyNum(S, it.animIdx, it.animInst, [it.tx, it.ty, it.tz]);
    portApply.push({ name: it.name, rotQ12: ap.rotQ12, t: ap.t });
  }
  if (ref.apply.length !== portApply.length)
    warn(room, 'apply count: engine ' + ref.apply.length + ' vs port ' + portApply.length);
  let maxTd = 0, rotMismatch = 0;
  for (let i = 0; i < Math.min(ref.apply.length, portApply.length); i++) {
    const e = ref.apply[i], p = portApply[i];
    if (e.name !== p.name) { fail(room, 'apply order #' + i + ": '" + p.name + "' vs engine '" + e.name + "'"); continue; }
    const rd = [Math.abs(e.rotQ12[0] - p.rotQ12[0]), Math.abs(e.rotQ12[1] - p.rotQ12[1]), Math.abs(e.rotQ12[2] - p.rotQ12[2])];
    const rmax = Math.max(...rd);
    if (rmax > 0) { rotMismatch++; if (rmax > 2) fail(room, 'apply rotQ12[' + e.name + ']: engine(' + e.rotQ12 + ') port(' + p.rotQ12 + ')'); else warn(room, 'apply rotQ12[' + e.name + '] ±' + rmax + ': engine(' + e.rotQ12 + ') port(' + p.rotQ12 + ')'); }
    const td = Math.max(Math.abs(e.t[0] - p.t[0]), Math.abs(e.t[1] - p.t[1]), Math.abs(e.t[2] - p.t[2]));
    if (td > maxTd) maxTd = td;
    if (td > 0.005) fail(room, 'apply t[' + e.name + ']: engine(' + e.t + ') port(' + p.t.map(x => x.toFixed(4)).join(',') + ')');
    else if (rmax === 0 && td <= 0.005) ok();
  }
  return { maxTd, rotMismatch };
}
function pad8(v) { return (v >>> 0).toString(16).padStart(8, '0'); }

/* ---- run -------------------------------------------------------------- */
const rooms2 = T2_ROOMS2;
/* W89-h: SPU0401 FIRST — the ONLY tvNoise room in glbs_v33; the harness's
 * TVDBG comparison code was dead coverage before (no room in the set
 * carried driver 2, so the whole 10-screen TV state machine + the 3
 * per-screen paint LCG draws were never exercised). Verified green at
 * W89-h (era count: 3450 checks / 0 warns / 0 FAILS with the room added;
 * the W93-G2 corpus refresh later moved the clean-tree tally to 3294 —
 * see the W93 stale-ref note above) — the SPU0401 TVDBG trace —
 * ch/sub/t/dur/slot/u/v/pat/patT/done/lcg per fired tick — matches
 * the engine bit-exactly. */
const rooms5 = T2_ROOMS5;
const rooms12 = T2_ROOMS12;   /* RNG-branch depth */
console.log('T2 tick-match: block extracted from ' + HTML + ' (' + block.length + ' bytes)');
const summary = [];
for (const r of rooms2) { console.log('== ' + r + ' t=2'); summary.push([r, '2', testRoom(r, 2)]); }
for (const r of rooms5) { console.log('== ' + r + ' t=5'); summary.push([r, '5', testRoom(r, 5)]); }
for (const r of rooms12) { console.log('== ' + r + ' t=12'); summary.push([r, '12', testRoom(r, 12)]); }
console.log('\n---- summary ----');
for (const [r, t, s] of summary) console.log(r + ' t=' + t + ': max |dt| ' + s.maxTd.toFixed(4) + ', rotQ12 mismatches ' + s.rotMismatch);
console.log('\npassed checks: ' + pass + ', warns: ' + warns + ', FAILS: ' + fails);
process.exit(fails ? 1 : 0);
