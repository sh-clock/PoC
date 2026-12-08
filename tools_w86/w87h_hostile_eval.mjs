#!/usr/bin/env node
/* W87-H: HOSTILE-VALUE evalTrack parity — the hostile numeric class through
 * the whole chain: editor import -> export -> fog_poc --cam-dump, plus the
 * camtrack_audit.js JS ground truth (the verbatim extraction, float64).
 *
 * Per track, three views:
 *   JS  = the editor twin's own eval (sanitizeTrack + evalTrack, extracted
 *         verbatim from the HTML) of the ORIGINAL hostile file.
 *   C(A) = the engine's eval of the ORIGINAL hostile file (raw JSON).
 *   C(B) = the engine's eval of the editor's RE-EXPORT.
 *
 * Gates:
 *  G1 (the twin gate, must pass): C(B) == JS (numeric, camera_audit_run.sh
 *      tolerance) — the engine's parse of the editor's EXPORT must equal
 *      the editor's own eval: import -> sanitize -> export -> engine-parse
 *      is one consistent chain.
 *  G2 (the raw gate, must pass for every track whose hostile value the C
 *      parses like the editor): C(A) == C(B) byte-identical.
 *  G3 (the known-engine classes, asserted, not failed): tracks where the
 *      ENGINE's raw parse of the hostile value is the divergence —
 *      (a) the lanes (int)-cast UB class (1e999 / 2.5e9: x86 cvttsd2si ->
 *          INT_MIN -> the C clamps to 2 lanes; the editor twin clamps
 *          Infinity to 64 — engine fix e5fe... on agent E2's branch,
 *          not merged here), and
 *      (b) the inf-measurement class (speedMS/speedDegS/yawSpeedDegS
 *          1e999: the C's JV_NUM gate keeps inf; the editor's fin() rule
 *          counts a non-finite as ABSENT -> the field default — the
 *          W86-d fixCam isFinite rule's measurement twin; engine-side,
 *          reported in the findings).
 *      For these: G1 must still PASS (the editor + its export are the
 *      sane reference) and C(A) must differ from C(B) (the raw divergence
 *      is exactly the engine's parse — anything else is a new bug).    */
import { chromium } from 'playwright';
import { spawnSync } from 'child_process';
import { readFileSync, writeFileSync } from 'fs';
import { tmpdir } from 'os';
import { join, dirname, resolve } from 'path';
import { fileURLToPath } from 'url';

const here = dirname(fileURLToPath(import.meta.url));
const HTML = 'file://' + resolve(process.argv[2] ?? join(here, '../tools/camtrack.html'));
const BIN = resolve(process.argv[3] ?? join(here, '../fog_poc'));
const GLB = resolve(process.argv[4] ?? join(here, '../glbs_v33/THRF9FD.glb'));
const AUDIT = resolve(process.argv[5] ?? join(here, '../tools/tests/camtrack_audit.js'));

/* the corpus — RAW TEXT (JSON.stringify can not emit 1e999; a hostile
 * camdat is hand-written; the browser's JSON.parse and the C's strtod
 * both yield Infinity) */
const CORPUS = `{"format":"camdat","version":1,"generatedBy":"W87-H hostile eval",
 "models":[{"file":"THRF9FD.glb","fogon":false,"nighton":false,"flashlighton":false,
  "tracks":[
   {"id":"h0","type":"line","name":"speed 0","enabled":true,"fovDeg":60,
    "start":[-254.3794,2.6387,117.0947],"end":[-255.6535,2.6387,81.5658],"speedMS":0,"lookMode":"path"},
   {"id":"h1","type":"line","name":"speed -5","enabled":true,"fovDeg":60,
    "start":[-258,3.5,110],"end":[-250,1.2,95],"speedMS":-5,"lookMode":"normal","normalDirection":"backward"},
   {"id":"h2","type":"line","name":"speed 1e999","enabled":true,"fovDeg":60,
    "start":[-252,2,100],"end":[-256,4,90],"speedMS":1e999,"lookMode":"point","lookAt":[-254,1,105]},
   {"id":"h3","type":"circle","name":"radius -5","enabled":true,"fovDeg":60,
    "center":[-254,2.6,100],"radiusX":-5,"radiusZ":-9,"startAngleDeg":25,"direction":"cw","speedDegS":8.5},
   {"id":"h4","type":"circle","name":"speedDegS 1e999","enabled":true,"fovDeg":60,
    "center":[-254,2.6,100],"radiusX":5,"radiusZ":5,"startAngleDeg":0,"direction":"ccw","speedDegS":1e999},
   {"id":"h5","type":"spiral","name":"turns 99 rEnd -5","enabled":true,"fovDeg":60,
    "center":[-254,2.6,104],"radiusStart":8.5,"radiusEnd":-5,"yStart":0.4,"yEnd":2.1,
    "startAngleDeg":35,"direction":"cw","turns":99,"speedDegS":22},
   {"id":"h6","type":"zigzag","name":"lanes 1e999","enabled":true,"fovDeg":60,
    "center":[-254,2.6,100],"sizeX":14,"sizeZ":16,"lanes":1e999,"speedMS":2.4},
   {"id":"h7","type":"zigzag","name":"lanes 2.5e9","enabled":true,"fovDeg":60,
    "center":[-254,2.6,100],"sizeX":12,"sizeZ":10,"lanes":2.5e9,"speedMS":2,"lookMode":"path"},
   {"id":"h8","type":"fixed","name":"yawSpeed 1e999","enabled":true,"fovDeg":60,
    "position":[-247.5,3.4,108],"yawDeg":20,"pitchDeg":5,"yawSpeedDegS":1e999,"pitchSpeedDegS":2.5},
   {"id":"h9","type":"curve","name":"70 anchors","enabled":true,"fovDeg":60,
    "points":[${Array.from({length: 70}, (_, i) =>
      `[${-258 + (i % 11) * 0.8},${2 + (i % 5) * 0.3},${112 - i * 0.4}]`).join(',')}],
    "speedMS":1.35,"lookMode":"path"},
   {"id":"h10","type":"polyline","name":"junk anchors","enabled":true,"fovDeg":60,
    "points":[null,42,[1,2],"abc",[3,4,5,6,7],"x",[-259,2.6,114],[-254,2.6,114]],
    "speedMS":1.7,"lookMode":"path"},
   {"id":"h11","type":"circle","name":"arc 1e308","enabled":true,"fovDeg":60,
    "center":[-254,2.6,100],"radiusX":6,"radiusZ":4,"startAngleDeg":10,"direction":"cw",
    "speedDegS":6,"arcMinDeg":1e308,"arcMaxDeg":-1e308,"lookMode":"normal","normalDirection":"forward"},
   {"id":"h12","type":"line","name":"lookAt junk","enabled":true,"fovDeg":60,
    "start":[-252,2.6,100],"end":[-244,2.6,100],"speedMS":1.2,"lookMode":"point","lookAt":"nope"},
   {"id":"h13","type":"line","name":"end junk","enabled":true,"fovDeg":60,
    "start":[-252,2.6,100],"end":"nope","speedMS":1.2,"lookMode":"path"},
   {"id":"h14","type":"zigzag","name":"lanes 0","enabled":true,"fovDeg":60,
    "center":[-254,2.6,100],"sizeX":8,"sizeZ":9,"lanes":0,"speedMS":1.15},
   {"id":"h15","type":"circle","name":"center 1e308","enabled":true,"fovDeg":60,
    "center":[1e308,2,3],"radiusX":6,"radiusZ":4,"startAngleDeg":10,"direction":"cw","speedDegS":6}
  ]}]}`;

/* the engine-side KNOWN classes on this build (engine fixes live on other
 * agents' branches; the editor twin + its export are the sane reference):
 *   2, 4, 8  — the inf-measurement class (speedMS/speedDegS/yawSpeedDegS
 *              1e999: the C keeps JV_NUM inf; the editor's fin() rule
 *              counts non-finite as absent -> the field default).
 *   6, 7     — the lanes (int)-cast UB class (1e999 / 2.5e9 -> INT_MIN ->
 *              2 lanes on the C; the editor clamps Infinity to 64).
 *   15       — the float32-STORAGE-DOMAIN class (a FINITE 1e308 center:
 *              the C's CamTrack struct stores floats — (float)1e308 =
 *              inf (FLT_MAX 3.4e38 overflow) while the editor's float64
 *              model keeps the finite 1e308. Inherent to the C's float
 *              struct, not a parse gate; well-formed authored camdats
 *              never reach it — QUESTION class, documented).         */
const KNOWN_ENGINE = new Map([[2, 'inf-measurement'], [4, 'inf-measurement'],
  [8, 'inf-measurement'], [6, 'lanes-UB'], [7, 'lanes-UB'],
  [15, 'float32-storage-domain']]);

const src = join(tmpdir(), 'w87h_hostile_eval_tracks.json');
writeFileSync(src, CORPUS);

/* 1. the editor round-trip (the real #file-json path) */
const browser = await chromium.launch();
const page = await browser.newPage();
const errors = [];
page.on('pageerror', e => errors.push(String(e)));
await page.goto(HTML);
await page.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
await page.setInputFiles('#file-json', src);
await page.waitForSelector('#modal-root.show', { timeout: 10000 }).catch(() => {});
await page.waitForTimeout(200);
await page.evaluate(() => {
  const b = document.querySelector('#modal-root.show #modal-foot .btn.primary');
  if (b) b.click();
});
await page.waitForTimeout(500);
const doc = await page.evaluate('window.__camtrack.doc');
const outPath = join(tmpdir(), 'w87h_hostile_eval_reexport.json');
writeFileSync(outPath, JSON.stringify(doc, null, 1));
const nTracks = doc.models[0].tracks.length;
console.log(`imported ${nTracks} tracks (page errors: ${errors.length})`);
await browser.close();

/* 2. the JS ground truth (verbatim extraction) */
const jsPrefix = join(tmpdir(), 'w87h_hv_js');
const audit = spawnSync('node', [AUDIT, HTML.slice('file://'.length), src, jsPrefix],
  { encoding: 'utf8' });
if (audit.status !== 0) { console.error(audit.stderr); process.exit(1); }

/* the camera_audit_run.sh numeric rule (C float32 vs JS float64) */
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

let fails = 0, known = 0, pass = 0;
for (let i = 0; i < nTracks; i++) {
  const dump = (f, tag) => {
    const out = `/tmp/w87h_hv_${tag}${i}.csv`;
    const r = spawnSync(BIN, ['--glb', GLB, '--camdat', f, '--track', String(i),
      '--cam-dump', out + ',400'], { encoding: 'utf8' });
    return { status: r.status, csv: r.status === 0 ? readFileSync(out, 'utf8') : null };
  };
  const a = dump(src, 'a'), b = dump(outPath, 'b');
  const js = readFileSync(`${jsPrefix}_${i}.csv`, 'utf8');
  const name = doc.models[0].tracks[i].name;
  if (a.status !== 0 || b.status !== 0) {
    console.log(`track ${i} (${name}): dump FAIL ${a.status}/${b.status}`); fails++; continue;
  }
  const g1 = numClose(b.csv, js);          /* C(B) == JS: the twin gate  */
  const g2 = a.csv === b.csv;              /* C(A) == C(B): the raw gate */
  const cls = KNOWN_ENGINE.get(i);
  if (!cls) {
    if (g1.ok && g2) { pass++; console.log(`PASS   track ${i} (${name}): twin + raw gates`); }
    else { fails++; console.log(`FAIL   track ${i} (${name}): twin=${g1.ok}${g1.ok ? '' : ' (' + g1.why + ')'} raw=${g2}`); }
  } else if (cls === 'float32-storage-domain') {
    /* the C overflows the value in BOTH files (its float struct): the
     * twin gate fails on both, but the raw gate C(A)==C(B) must HOLD —
     * the editor's I/O chain is self-consistent; only the C's float32
     * domain differs from the editor's float64 model. */
    if (!g1.ok && g2) {
      known++;
      console.log(`KNOWN  track ${i} (${name}): the float32-storage-domain class — the ` +
        `C's (float) cast overflows 1e308 (> FLT_MAX 3.4e38) in BOTH the original ` +
        `and the re-export (C(A)==C(B)); the editor's float64 model keeps the finite ` +
        `value — an inherent domain difference, documented as a QUESTION`);
    } else { fails++; console.log(`FAIL   track ${i} (${name}): float32-domain twin=${g1.ok} raw=${g2} (expected twin FAIL + raw identical)`); }
  } else {
    /* the known engine class: the twin gate MUST pass and the raw MUST
     * diverge (the engine's own parse of the hostile value) */
    if (g1.ok && !g2) {
      known++;
      console.log(`KNOWN  track ${i} (${name}): the ${cls} engine class — the C's raw ` +
        `parse diverges from the editor twin (which + its export agree); ` +
        `engine-side, see the findings`);
    } else { fails++; console.log(`FAIL   track ${i} (${name}): known-class ${cls} twin=${g1.ok}${g1.ok ? '' : ' (' + g1.why + ')'} raw=${g2} (expected twin OK + raw divergence)`); }
  }
}
console.log(errors.length ? `PAGE ERRORS: ${errors.join(' | ')}` : 'no page errors');
console.log(`\nhostile eval parity: ${pass} PASS, ${known} known-engine-class, ${fails} FAIL`);
process.exit(fails === 0 && errors.length === 0 ? 0 : 1);
