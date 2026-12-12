#!/usr/bin/env node
/* w94e_zone_flare_audit.mjs — W94-E/W94-E2 the zone-driven lens flare audit.
 *
 * Verifies the camtrack READ-ONLY derived default (zoneFlareAt +
 * ZONE_LENS_FLARE_IDX, extracted VERBATIM from tools/camtrack.html — the
 * tested code IS the shipped code, the camtrack_audit.js extractor) against:
 *
 *  A. THE ENGINE GROUND TRUTH (the authority): the 8 proof cameras —
 *     camera_roads.py ideal cameras (vcMakeIdealCamPos, MAP0_S02 zones
 *     36/24/31/34 + MAP1_S00 zones 0/8/9/12) — each rendered by fog_poc
 *     (both the PRE = the W94-E tier reverted and the POST = armed
 *     binaries) with FOGPOC_ENVRENDERDBG=1; the engine's resolved
 *     Es.lensFlareType at the shot (the per-tick zone read) is in the
 *     EXPECT table below. The camtrack containment read at the same
 *     camera must return a zone whose e_LensFlareType index EQUALS the
 *     engine's value (the display shows the same default the engine
 *     renders).
 *  B. THE CORPUS INVARIANT: for every glbs_all GLB with SH1X.cameras,
 *     the containment read at every zone's OWN CENTER (glb (cx, -cz))
 *     must return a zone (never null) — the center is inside its own
 *     sw box.
 *  C. THE EXTRAS CONSISTENCY: every fixedAngles/zoneCameras record's
 *     lensFlareIdx equals the room's own zones[record.zone] lens_flare
 *     index (the W76/PR#328 boot tier reads the same table).
 *
 * Usage: node w94e_zone_flare_audit.mjs [camtrack.html] [glbsRoot]
 * Defaults resolve from THIS script's dir (../../tools/camtrack.html,
 * ../../glbs_all).
 */
'use strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const HTML = path.resolve(args[0] || path.join(HERE, '..', 'camtrack.html'));
const GLBS = path.resolve(args[1] || path.join(HERE, '..', '..', 'glbs_all'));

/* ---- the verbatim extractor (camtrack_audit.js's form) -------------- */
const html = fs.readFileSync(HTML, 'utf8');
const lines = html.split('\n');
function extractFunction(name) {
  const start = lines.findIndex(l =>
    l.startsWith(`function ${name}(`) || l.startsWith(`function ${name} (`));
  if (start < 0) throw new Error(`function ${name} not found`);
  let depth = 0, end = -1;
  for (let i = start; i < lines.length; i++) {
    for (const ch of lines[i]) { if (ch === '{') depth++; else if (ch === '}') depth--; }
    if (depth === 0 && i > start) { end = i; break; }
  }
  if (end < 0) throw new Error(`function ${name}: no closing brace`);
  return lines.slice(start, end + 1).join('\n');
}
function extractConst(name) {
  const idx = lines.findIndex(l => l.startsWith(`const ${name} =`));
  if (idx < 0) throw new Error(`const ${name} not found`);
  let depth = 0, end = -1;
  for (let i = idx; i < lines.length; i++) {
    const l = lines[i];
    for (const ch of l) { if (ch === '{') depth++; else if (ch === '}') depth--; }
    if (depth === 0 && i > idx) { end = i; break; }
  }
  return lines.slice(idx, end + 1).join('\n');
}
const zoneFlareSrc = extractFunction('zoneFlareAt');
const idxSrc = extractConst('ZONE_LENS_FLARE_IDX');
const ZONE_LENS_FLARE_IDX = new Function(idxSrc + '; return ZONE_LENS_FLARE_IDX;')();
const zoneFlareAt = new Function('cams', 'x', 'z',
  zoneFlareSrc + '; return zoneFlareAt(cams, x, z);');

/* ---- the minimal GLB extras reader ---------------------------------- */
function sh1xCameras(fn) {
  const data = fs.readFileSync(fn);
  const jsonLen = data.readUInt32LE(12);
  const js = JSON.parse(data.toString('utf8', 20, 20 + jsonLen));
  const sh1x = (js.scenes?.[0]?.extras)?.SH1X || {};
  return sh1x.cameras || null;
}

let pass = 0, fail = 0;
const fails = [];
function check(ok, label) {
  if (ok) pass++; else { fail++; fails.push(label); }
}

/* ---- A. the engine ground truth (the 8 proof cameras) ----------------
 * The EXPECT values are fog_poc's own resolved Es.lensFlareType at the
 * --shot t=2 (FOGPOC_ENVRENDERDBG=1, the [envrenderdbg] lensFlare= line),
 * from the W94-E2 A/B run:
 *   ERFD00: --camdat erfd00_zones.camdat.json --track 0..3
 *   SC0200: --camdat sc0200_zones.camdat.json --track 0..3
 * (the camera_roads MAP0_S02/MAP1_S00 ideal cameras; the camdats live in
 * download/w94evidence/w94e/ab/ — the positions are inlined below so the
 * audit self-contains). */
const PROOF = [
  { room: 'ERFD00', glb: [ -99.250, 2.375, -19.451 ], engine: 2 },  // zone 36 Preset1
  { room: 'ERFD00', glb: [ 140.125, 1.950, -21.875 ], engine: 4 },  // zone 24 Preset3
  { room: 'ERFD00', glb: [  57.062, 2.562, -61.688 ], engine: 5 },  // zone 31/32 Preset4
  { room: 'ERFD00', glb: [  60.562, 1.500, -21.562 ], engine: 0 },  // zone 34 Default
  { room: 'SC0200', glb: [ 140.350, 2.350, -59.700 ], engine: 3 },  // zone 0 Preset2
  { room: 'SC0200', glb: [ 108.090, 2.100, -54.220 ], engine: 5 },  // zone 8 Preset4
  { room: 'SC0200', glb: [ 139.340, 1.690, -20.060 ], engine: 2 },  // zone 9 Preset1
  { room: 'SC0200', glb: [ 100.000, 0.560, -21.500 ], engine: 4 },  // zone 12/13 Preset3
];
const roomCache = {};
for (const p of PROOF) {
  if (!roomCache[p.room]) roomCache[p.room] = sh1xCameras(path.join(GLBS, p.room + '.glb'));
  const cams = roomCache[p.room];
  const zn = zoneFlareAt(cams, p.glb[0], p.glb[2]);
  const idx = zn ? (ZONE_LENS_FLARE_IDX[zn.lens_flare] ?? 0) : null;
  check(idx === p.engine,
    `A ${p.room} cam (${p.glb[0]},${p.glb[2]}): camtrack idx=${idx} vs engine ${p.engine}` +
    (zn ? ` (zone ${zn.idx} ${zn.lens_flare})` : ' (NO ZONE)'));
}

/* ---- B + C. the corpus sweep ----------------------------------------- */
const glbs = fs.readdirSync(GLBS).filter(f => f.endsWith('.glb')).sort();
let nZones = 0, nRooms = 0, nCamRecs = 0;
for (const g of glbs) {
  const cams = sh1xCameras(path.join(GLBS, g));
  if (!cams || !Array.isArray(cams.zones)) continue;
  nRooms++;
  const zones = cams.zones.filter(z => !z.end);
  for (let i = 0; i < zones.length; i++) {
    const z = zones[i];
    nZones++;
    const cx = (z.sw[0] + z.sw[1]) / 2, cz = (z.sw[2] + z.sw[3]) / 2;
    const got = zoneFlareAt(cams, cx, -cz);   /* the center in GLB z */
    check(got != null, `B ${g} zone ${i}: center (${cx},${cz}) not contained by any zone`);
  }
  /* C: the fixedAngles/zoneCameras lensFlareIdx == the zone table's own */
  const all = (cams.fixedAngles || []).concat(cams.zoneCameras || []);
  for (let i = 0; i < all.length; i++) {
    const c = all[i];
    nCamRecs++;
    if (typeof c.lensFlareIdx !== 'number') continue;
    const z = zones[c.zone];
    const want = z ? (ZONE_LENS_FLARE_IDX[z.lens_flare] ?? 0) : null;
    check(z != null && want === c.lensFlareIdx,
      `C ${g} cam[${i}] zone ${c.zone}: lensFlareIdx ${c.lensFlareIdx} vs zone ${want}`);
  }
}

console.log(`A engine-vs-camtrack proof cameras: ${PROOF.length}`);
console.log(`B corpus: ${nRooms} camera rooms, ${nZones} zone centers`);
console.log(`C extras: ${nCamRecs} fixedAngles/zoneCameras records`);
console.log(`PASS ${pass} / FAIL ${fail}`);
for (const f of fails.slice(0, 20)) console.log('  FAIL: ' + f);
process.exit(fail ? 1 : 0);
