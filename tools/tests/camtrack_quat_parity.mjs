#!/usr/bin/env node
/* camtrack_quat_parity.mjs — FLEET-6 (W108) the lookAt QUAT parity harness.
 *
 * The engine-law port (Vw_SetLookAtMatrix / vwVectorToAngle -> Math_RotMatrix-
 * ZxyNeg -> the glTF camera quat) exists on BOTH sides:
 *   - the C: clk_engine_lookat_quat (src/sh1_camera.c) — dumped by
 *     `fog_poc --cam-dump` with FOGPOC_QUATDBG=1 (4 extra CSV columns);
 *   - the JS: engineLookAtQuat (tools/camtrack.html) — the authoring ground
 *     truth.
 * Both run the SAME integer law, so the quats must be IDENTICAL up to
 * (a) the float32-vs-float64 eval feeds (the C's TrackEv stores are float32,
 *  the JS eval is float64 — the JS frounds before quantizing) and
 * (b) the libm atan2 last-ulp (glibc vs V8 — can flip a 4096-grid bin only
 * when the angle sits within ~1e-16 of a bin edge).
 * This harness measures the actual divergence over the standard camtest
 * corpus (30 tracks x 401 samples) and reports the worst component
 * difference + the number of discrete grid jumps (a flipped Q8/ratan2 bin —
 * the AUTHENTIC discrete quantization, bounded by one grid step 0.088 deg).
 *
 * usage: node camtrack_quat_parity.mjs [camtrack.html] [tracks.json]
 * (defaults resolve from THIS script's dir)
 */
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';

const HERE = import.meta.dirname;
const HTML = path.resolve(process.argv[2] || path.join(HERE, '..', '..', 'tools', 'camtrack.html'));
const JSON_PATH = path.resolve(process.argv[3] || path.join(HERE, 'camtest_tracks.json'));
const ENGINE = path.resolve(HERE, '..', '..', 'fog_poc');
const OUT = '/tmp/camaudit';

/* ---- the verbatim extractor (camtrack_audit.js's form) ---------------- */
const html = fs.readFileSync(HTML, 'utf8');
const lines = html.split('\n');
function extractFunction(name) {
  const start = lines.findIndex(l =>
    l.startsWith(`function ${name}(`) || l.startsWith(`function ${name} (`));
  if (start < 0) throw new Error(`function ${name} not found`);
  let depth = 0, end = -1;
  for (let i = start; i < lines.length; i++) {
    const l = lines[i];
    for (const ch of l) {
      if (ch === '{') depth++;
      else if (ch === '}') depth--;
    }
    if (depth === 0 && i > start && l.trim().endsWith('}')) { end = i; break; }
    if (depth === 0 && i === start && l.trim().endsWith('}')) { end = i; break; }
  }
  if (end < 0) throw new Error(`function ${name}: no closing brace`);
  return lines.slice(start, end + 1).join('\n');
}
function extractConst(name) {
  const idx = lines.findIndex(l => l.startsWith(`const ${name} =`) || l.startsWith(`const ${name}=`));
  if (idx < 0) throw new Error(`const ${name} not found`);
  const l = lines[idx];
  const m = l.match(/^const\s+\w+\s*=\s*(.*?);/);
  if (m) return l;
  let depth = 0, end = -1;
  for (let i = idx; i < lines.length; i++) {
    const s = lines[i];
    for (const ch of s) {
      if (ch === '{' || ch === '(' || ch === '[') depth++;
      else if (ch === '}' || ch === ')' || ch === ']') depth--;
    }
    if (depth === 0 && s.trim().endsWith(';')) { end = i; break; }
  }
  return lines.slice(idx, end + 1).join('\n');
}

/* the playback math (evalTrack over the same corpus) + the FLEET-6 quat law */
const parts = [];
parts.push(extractConst('DEG'));
parts.push(extractConst('clamp'));
parts.push(extractConst('dist3'));
parts.push(extractConst('lerp3'));
parts.push(extractConst('sub3'));
parts.push(extractConst('add3'));
parts.push(extractConst('cross3'));
parts.push(extractFunction('normSafe'));
parts.push(extractFunction('tri01'));
parts.push(extractFunction('phase01'));
parts.push(extractFunction('angleAt'));
parts.push(extractConst('CURVE_SAMPLES'));
parts.push(extractConst('curveCache'));
parts.push(extractFunction('catmullRom'));
parts.push(extractFunction('catmullRomTangent'));
parts.push(extractFunction('curveLUT'));
parts.push(extractFunction('curveParamAt'));
parts.push(extractFunction('curvePosAt'));
parts.push(extractFunction('curveTangentAt'));
parts.push(extractFunction('pointsLUT'));
parts.push(extractConst('polyCache'));
parts.push(extractFunction('polylineLUT'));
parts.push(extractFunction('polyParamAt'));
parts.push(extractFunction('polyPosAt'));
parts.push(extractFunction('polyTangentAt'));
parts.push(extractFunction('zigzagPoints'));
parts.push(extractConst('zigCache'));
parts.push(extractFunction('zigzagLUT'));
parts.push(extractFunction('normalFromTangent'));
parts.push(extractFunction('evalTrack'));
parts.push(extractFunction('cycleDuration'));
parts.push('function newId() { return "audit"; }');
parts.push(extractFunction('num'));
parts.push(extractFunction('fin'));
parts.push(extractFunction('vec3'));
parts.push(extractFunction('pick'));
parts.push(extractFunction('sanitizeTrack'));
/* the FLEET-6 engine-law quat: the sine LUT (byte-exact) + the helpers */
parts.push(extractConst('SH1X_SINE_B64'));
parts.push('let _sh1xSine = null;');
parts.push(extractFunction('sh1xSineTable'));
parts.push(extractFunction('sh1LookSqrt0'));
parts.push(extractFunction('sh1LookRatan2'));
parts.push(extractFunction('sh1LookQ12'));
parts.push(extractFunction('sh1LookRotZxyNeg'));
parts.push(extractFunction('engineLookAtQuat'));

const libSrc = parts.join('\n');
fs.mkdirSync(OUT, { recursive: true });
fs.writeFileSync(path.join(OUT, 'quat_extracted.js'), libSrc);
const lib = new Function(libSrc + '\nreturn { evalTrack, cycleDuration, sanitizeTrack, engineLookAtQuat };')();
const { evalTrack, cycleDuration, sanitizeTrack, engineLookAtQuat } = lib;

/* the OLD form (three.js Matrix4.lookAt -> quat — the removed-in-V51
 * quat_from_lookat; the surviving Shepperd law is quat_from_basis,
 * sh1_math.c:141-173) in pure JS, for the before/after evidence: the
 * authentic quantization delta old-vs-new on the SAME inputs. */
function oldLookAtQuat(pos, lookAt) {
  const up = [0, 1, 0];
  let z = [pos[0] - lookAt[0], pos[1] - lookAt[1], pos[2] - lookAt[2]];
  let zz = z[0]*z[0] + z[1]*z[1] + z[2]*z[2];
  if (zz === 0) z[2] += 1;
  let n = Math.sqrt(z[0]*z[0] + z[1]*z[1] + z[2]*z[2]);
  z = [z[0]/n, z[1]/n, z[2]/n];
  let x = [up[1]*z[2] - up[2]*z[1], up[2]*z[0] - up[0]*z[2], up[0]*z[1] - up[1]*z[0]];
  if (x[0]*x[0] + x[1]*x[1] + x[2]*x[2] === 0) {
    if (up[2] === 1 || up[2] === -1) z[0] += 0.0001; else z[2] += 0.0001;
    n = Math.sqrt(z[0]*z[0] + z[1]*z[1] + z[2]*z[2]);
    z = [z[0]/n, z[1]/n, z[2]/n];
    x = [up[1]*z[2] - up[2]*z[1], up[2]*z[0] - up[0]*z[2], up[0]*z[1] - up[1]*z[0]];
  }
  n = Math.sqrt(x[0]*x[0] + x[1]*x[1] + x[2]*x[2]);
  x = [x[0]/n, x[1]/n, x[2]/n];
  const y = [z[1]*x[2] - z[2]*x[1], z[2]*x[0] - z[0]*x[2], z[0]*x[1] - z[1]*x[0]];
  const m00 = x[0], m10 = x[1], m20 = x[2];
  const m01 = y[0], m11 = y[1], m21 = y[2];
  const m02 = z[0], m12 = z[1], m22 = z[2];
  const tr = m00 + m11 + m22;
  let q;
  if (tr > 0) {
    const s = Math.sqrt(tr + 1) * 2;
    q = [(m21 - m12) / s, (m02 - m20) / s, (m10 - m01) / s, 0.25 * s];
  } else if (m00 > m11 && m00 > m22) {
    const s = Math.sqrt(1 + m00 - m11 - m22) * 2;
    q = [0.25 * s, (m01 + m10) / s, (m02 + m20) / s, (m21 - m12) / s];
  } else if (m11 > m22) {
    const s = Math.sqrt(1 + m11 - m00 - m22) * 2;
    q = [(m01 + m10) / s, 0.25 * s, (m12 + m21) / s, (m02 - m20) / s];
  } else {
    const s = Math.sqrt(1 + m22 - m00 - m11) * 2;
    q = [(m02 + m20) / s, (m12 + m21) / s, 0.25 * s, (m10 - m01) / s];
  }
  const l = Math.sqrt(q[0]*q[0] + q[1]*q[1] + q[2]*q[2] + q[3]*q[3]);
  if (l > 1e-12) { q[0] /= l; q[1] /= l; q[2] /= l; q[3] /= l; }
  return q;
}

const doc = JSON.parse(fs.readFileSync(JSON_PATH, 'utf8'));
const model = doc.models.find(m => m.file === 'THRF9FD.glb') || doc.models[0];
const tracks = model.tracks.map(raw => sanitizeTrack(raw));
if (tracks.some(t => !t)) throw new Error('a test track failed sanitizeTrack (JS side)');

const STEPS = 400;

/* ---- the C dumps (the SAME engine runs the SAME tracks) ---------------- */
/* count = the tracks in the parse; the camtest corpus is clean (sanitize
 * keeps every row) — assert it against the C's own --cam-dump run below */
const NT = tracks.length;

let worstComp = 0, worstAngDeg = 0, jumps = 0, rows = 0, lookRows = 0, worstAt = '';
let lawWorst = 0, lawWorstAt = '';      /* the law-only parity: the SAME inputs */
let oldWorstDeg = 0;                    /* old float form vs the engine law    */
let oldWorstExtremeDeg = 0, extremeN = 0;   /* the hostile-bounds corner        */
const oldAngs = [];                     /* the sane-domain old-vs-new distribution */
for (let i = 0; i < NT; i++) {
  const csv = path.join(OUT, `q_${i}.csv`);
  const r = spawnSync(ENGINE, ['--glb', 'glbs/THRF9FD.glb', '--camdat', JSON_PATH,
                                '--track', String(i), '--cam-dump', csv + ',400'],
                      { cwd: path.join(HERE, '..', '..'), env: { ...process.env, FOGPOC_QUATDBG: '1' } });
  if (r.status !== 0) { console.error(`track ${i} dump failed`); process.exit(1); }
  const cRows = fs.readFileSync(csv, 'utf8').split('\n').filter(x => x).slice(1);

  let T = cycleDuration(tracks[i]);
  if (!isFinite(T) || T <= 0) T = 8;
  for (let k = 0; k <= STEPS; k++) {
    const t = k / STEPS * T;
    const ev = evalTrack(tracks[i], t);
    const la = ev.lookAt == null ? [0, 0, 0] : ev.lookAt;
    const jq = engineLookAtQuat(ev.pos, la);
    const cr = cRows[k].split(',');
    const cq = [parseFloat(cr[12]), parseFloat(cr[13]), parseFloat(cr[14]), parseFloat(cr[15])];
    rows++;
    if (cr[5] === '0') continue;                       /* euler branch: both sides float twins */
    lookRows++;
    let dmax = 0;
    for (let c = 0; c < 4; c++)
      dmax = Math.max(dmax, Math.abs(jq[c] - cq[c]));
    const dot = jq[0]*cq[0] + jq[1]*cq[1] + jq[2]*cq[2] + jq[3]*cq[3];
    const ang = 2 * Math.acos(Math.min(1, Math.abs(dot))) * 180 / Math.PI;
    if (dmax > worstComp) { worstComp = dmax; worstAt = `track ${i} k ${k}`; }
    if (ang > worstAngDeg) worstAngDeg = ang;
    if (dmax > 1e-4) jumps++;                           /* a discrete grid-bin flip */
    /* THE LAW-ONLY PASS: the C CSV's own pos/lookAt columns (the engine's
     * float32 values) fed to the SAME JS law — isolates the law port from
     * the eval feeds: the two implementations must agree to the C's own
     * float32 quat print (1e-7 class).                                   */
    const lq = engineLookAtQuat([+cr[2], +cr[3], +cr[4]], [+cr[6], +cr[7], +cr[8]]);
    for (let c = 0; c < 4; c++) {
      const d = Math.abs(lq[c] - cq[c]);
      if (d > lawWorst) { lawWorst = d; lawWorstAt = `track ${i} k ${k} comp ${c}`; }
    }
    /* THE OLD-vs-NEW EVIDENCE: the three.js float lookAt (quat_from_lookat)
     * vs the engine ratan2/LUT law on the same JS inputs — the AUTHENTIC
     * quantization delta (grid step + the s16 sine-LUT noise). The
     * hostile-bounds corner (|pos| or |lookAt| > 1e6 m — track 28's
     * +-1e9 spiral, the W63/W87 corpus) is counted separately: there the
     * Q12 conversion saturates and the engine law lawfully diverges
     * from the unbounded float form.                                  */
    const extreme = ev.pos.some(v => Math.abs(v) > 1e6) ||
                    la.some(v => Math.abs(v) > 1e6);
    const oq = oldLookAtQuat(ev.pos, la);
    const od = Math.abs(jq[0]*oq[0] + jq[1]*oq[1] + jq[2]*oq[2] + jq[3]*oq[3]);
    const oAng = 2 * Math.acos(Math.min(1, od)) * 180 / Math.PI;
    if (extreme) { extremeN++; oldWorstExtremeDeg = Math.max(oldWorstExtremeDeg, oAng); }
    else { oldAngs.push(oAng); oldWorstDeg = Math.max(oldWorstDeg, oAng); }
  }
}
console.log(`quat parity: ${rows} samples over ${NT} tracks (${lookRows} lookAt)`);
console.log(`  LAW-ONLY (the C's own pos/lookAt -> both laws): worst component diff ${lawWorst.toExponential(3)} (${lawWorstAt})`);
const oldSorted = oldAngs.slice().sort((a, b) => a - b);
const oq_ = p => oldSorted.length ? oldSorted[Math.min(oldSorted.length - 1, Math.floor(p * oldSorted.length))].toFixed(4) : 'n/a';
console.log(`  OLD-vs-NEW (the float lookAt vs the engine law, same inputs): median ${oq_(0.5)} / p95 ${oq_(0.95)} / worst ${oldWorstDeg.toFixed(4)} deg (sane domain, ${oldAngs.length} samples; ${extremeN} hostile-bounds samples up to ${oldWorstExtremeDeg.toFixed(1)} deg — the Q12 saturation law)`);
console.log(`  end-to-end (JS double eval vs C float32 eval):  worst component diff ${worstComp.toExponential(3)} (${worstAt})`);
console.log(`  end-to-end worst angle diff: ${worstAngDeg.toFixed(5)} deg (one grid step = 0.0879 deg)`);
console.log(`  end-to-end discrete jumps (>1e-4 component): ${jumps} of ${lookRows}`);
console.log(`  (the end-to-end deltas are the camera audit's own documented class —`);
console.log(`   "float32 storage vs float64 ground truth", camera_audit_run.sh:23-28 —`);
console.log(`   discretely amplified at Q8/ratan2 truncation-boundary samples)`);
process.exit(0);
