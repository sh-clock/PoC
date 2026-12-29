#!/usr/bin/env node
/* camtrack_mag_exact_gate.mjs — W209: THE LOOKAT MAG INT64-EXACT GATE.
 *
 * THE LAW (the C twin, read live from this checkout):
 *   - the mag feed is EXACT int64 arithmetic: clk_engine_lookat_quat
 *     computes (int64)dQ8[0]*dQ8[0] + (int64)dQ8[2]*dQ8[2]
 *     (src/sh1_camera.c:1160-1163) — dQ8 is the s32 wrap >>4, so entries
 *     reach +-(2^27-1) (the Q12 saturating clamp allows +-524,288 m:
 *     |deltaQ12| <= INT_MAX -> |dQ8| <= 2^27) and the sum reaches
 *     2*((2^27-1)^2) < 2^55 > 2^53 — the old JS form
 *     `dQ8[0]*dQ8[0] + dQ8[2]*dQ8[2]` rounded there (134217727^2 =
 *     18014398241046529 is odd — ulp 2 at 2^54 — the double chain fed
 *     sqrt0 the rounded ...528);
 *   - clk_sqrt0 (sh1_camera.c:1067-1073) takes that exact u64 sum: the
 *     double seed is the C's own `(double)a` cast rounding (fl(S)),
 *     then the u64 correction loops compare EXACTLY — the JS twin
 *     sh1LookMagSqrt0 mirrors them with the 8192-split exact pair
 *     [hi, lo] (sh1LookMagSum) and sign-exact integer gap comparisons.
 *
 * THIS GATE (no corpus GLBs, no rip): extracts the shipped mag chain
 * (sh1LookSqHiLo / sh1LookMagSum / sh1LookMagSqrt0 + sh1LookSqrt0) and
 * engineLookAtQuat from the real page text and evals them (the
 * camtrack_bgm_cc7_gate pattern), then:
 *   1. the worked example — dQ8[0]=134217727 -> mag 134217727, with the
 *      exact sum pair reconstructing to the BigInt truth ...529 (the old
 *      float64 chain fed sqrt0 ...528);
 *   2. a >= 10000-case randomized sweep, a,b in [-(2^27-1), 2^27-1]: the
 *      sum fed to sqrt (the [hi, lo] pair, reconstructed as BigInt)
 *      equals the BigInt ground truth EXACTLY, and the mag equals the
 *      BigInt isqrt — plus the old-form divergence census (the proof the
 *      rounded class was real);
 *   3. the adversarial corners — the +-2^27 wrap extremes, the Pythagorean
 *      perfect-square scales (S = hyp^2 exactly), both-huge legs;
 *   4. engineLookAtQuat END-TO-END at the hostile 524,288 m-class pair
 *      (pos [0,0,0], lookAt x = 524287.99976 m) vs a BigInt-referenced
 *      chain, incl. the mag-sensitive dy pair.
 *
 * usage: node camtrack_mag_exact_gate.mjs [camtrack.html]
 * exit:   0 all PASS, 1 any FAIL
 */
import { readFileSync } from 'fs';
import { dirname, join, resolve } from 'path';
import { fileURLToPath } from 'url';

const here = dirname(fileURLToPath(import.meta.url));
const HTML = resolve(process.argv[2] ?? join(here, '../../tools/camtrack.html'));
const html = readFileSync(HTML, 'utf8');

let PASS = 0, FAIL = 0;
const ok = (m) => { console.log('  PASS  ' + m); PASS++; };
const bad = (m) => { console.log('  **FAIL ' + m); FAIL++; };
const check = (cond, m) => { cond ? ok(m) : bad(m); };

/* extract a top-level `function name(...)` verbatim (the bedgain/cc7 form) */
function extractFunction(name) {
  const i = html.indexOf('function ' + name + '(');
  if (i < 0) return null;
  const open = html.indexOf('{', i);
  let depth = 0, j = open;
  for (; j < html.length; j++) {
    if (html[j] === '{') depth++;
    else if (html[j] === '}') { depth--; if (depth === 0) break; }
  }
  return html.slice(i, j + 1);
}
/* extract the one-line `const NAME = ...;` (the SH1X_SINE_B64 form) */
function extractConst(name) {
  const re = new RegExp('^const ' + name + ' = ', 'm');
  const m = html.match(re);
  if (!m) return null;
  const i = m.index;
  const j = html.indexOf(';\n', i);
  return html.slice(i, j + 1);
}

console.log('='.repeat(72));
console.log('W209 CAMTRACK MAG INT64-EXACT GATE (the lookAt sum beyond 2^53)');
console.log('='.repeat(72));

/* ---- 1. the structural leg ------------------------------------------- */
check(/const mag = sh1LookMagSqrt0\(dQ8\[0\], dQ8\[2\]\);/.test(html),
  'the mag site: engineLookAtQuat feeds sh1LookMagSqrt0(dQ8[0], dQ8[2]) — the exact int64 sum path');
check(!/sh1LookSqrt0\(dQ8\[0\] \* dQ8\[0\] \+ dQ8\[2\] \* dQ8\[2\]\)/.test(html),
  'the rounded float64 product/sum form is GONE from the mag site');
check(/while \(r > 0 && gap\(r\) < 0\) r--;/.test(html) &&
  /while \(gap\(r \+ 1\) >= 0\) r\+\+;/.test(html),
  'the clk_sqrt0 correction loops (sh1_camera.c:1070-1071) run on the SIGN-EXACT integer gap');

/* ---- 2. extract + eval the shipped chain ----------------------------- */
const FN = ['sh1LookSqrt0', 'sh1LookSqHiLo', 'sh1LookMagSum', 'sh1LookMagSqrt0',
  'sh1LookRatan2', 'sh1LookQ12', 'sh1LookRotZxyNeg', 'engineLookAtQuat', 'sh1xSineTable'];
let src = '';
for (const n of FN) {
  const t = extractFunction(n);
  if (!t) { console.log(`  **FAIL function ${n} not found`); process.exit(1); }
  src += t + '\n';
}
const b64 = extractConst('SH1X_SINE_B64');
if (!b64) { console.log('  **FAIL const SH1X_SINE_B64 not found'); process.exit(1); }
src = b64 + '\nlet _sh1xSine = null;\n' + src;
const api = new Function(src + `
  return { sh1LookSqrt0, sh1LookSqHiLo, sh1LookMagSum, sh1LookMagSqrt0,
           sh1LookRatan2, sh1LookQ12, engineLookAtQuat };`)();
ok(`the shipped mag chain extracted (${FN.length} functions + the sine LUT)`);

/* the BigInt ground truth */
const bigSum = (a, c) => BigInt(a) * BigInt(a) + BigInt(c) * BigInt(c);
const bigIsqrt = (n) => {
  let r = BigInt(Math.floor(Math.sqrt(Number(n))));
  while (r * r > n) r--;
  while ((r + 1n) * (r + 1n) <= n) r++;
  return r;
};
/* the sqrt-input sum, reconstructed EXACTLY from the shipped [hi, lo] pair */
const sumBig = (a, c) => { const S = api.sh1LookMagSum(a, c); return BigInt(S[0]) + BigInt(S[1]); };

/* ---- 3. the worked example ------------------------------------------- */
{
  const a = 134217727, c = 0;                 /* dQ8[0] = 2^27-1 (lookAt x = 524287.99976 m) */
  check(bigSum(a, c) === 18014398241046529n,
    'the ground truth: 134217727^2 = 18014398241046529 (odd — beyond 2^53, ulp 2 at 2^54)');
  check(sumBig(a, c) === 18014398241046529n,
    `the sum fed to sqrt is EXACT: the hi+lo pair reconstructs to ${sumBig(a, c)} (the C's int64, sh1_camera.c:1162-1163)`);
  check(a * a + c * c === 18014398241046528,
    'the OLD float64 chain fed sqrt0 the ROUNDED ...528 (the divergence this fix closes)');
  check(api.sh1LookMagSqrt0(a, c) === 134217727 &&
    Number(bigIsqrt(bigSum(a, c))) === 134217727,
    'the worked example: mag(134217727, 0) = 134217727 = the exact isqrt (the C twin)');
}

/* ---- 4. the randomized sweep (>= 10000) + the old-form census --------- */
{
  let rngState = 0x5731029;
  const rnd27 = () => { rngState = (rngState * 1103515245 + 12345) & 0x7fffffff; return rngState % 268435455 /* 2^28-1 */ - 134217727; };
  const N = 12000;
  let sumExact = 0, magExact = 0, oldDiverged = 0;
  const fixed = [0, 1, -1, 8191, -8192, 134217727, -134217727, 134217728,
    94906265, 94906266, -94906266, 23170, 23171];
  for (let i = 0; i < N; i++) {
    const a = i < fixed.length ? fixed[i] : rnd27();
    const c = i < fixed.length ? fixed[(i + 5) % fixed.length] : rnd27();
    if (sumBig(a, c) === bigSum(a, c)) sumExact++;
    if (api.sh1LookMagSqrt0(a, c) === Number(bigIsqrt(bigSum(a, c)))) magExact++;
    if (BigInt(a * a + c * c) !== bigSum(a, c)) oldDiverged++;   /* the old sqrt input */
  }
  check(sumExact === N,
    `the randomized sweep: the sqrt-input sum is EXACT vs BigInt in ${sumExact}/${N} cases (a,b in [-(2^27-1), 2^27-1] + the wrap extremes)`);
  check(magExact === N,
    `the randomized sweep: mag = the BigInt isqrt in ${magExact}/${N} cases (the exact clk_sqrt0 twin, sh1_camera.c:1067-1073)`);
  check(oldDiverged > 0,
    `the old form's rounded-sum census: ${oldDiverged}/${N} inputs diverged from the int64 truth (the bug class was real)`);
}

/* ---- 5. the adversarial corners -------------------------------------- */
{
  /* the wrap extremes: dQ8 = INT32_MIN>>4 = -2^27 (the Q12 clamp's far corner) */
  check(api.sh1LookMagSqrt0(-134217728, -134217728) === Number(bigIsqrt(bigSum(-134217728, -134217728))) &&
    sumBig(-134217728, -134217728) === bigSum(-134217728, -134217728),
    'the -2^27 wrap extreme (S = 2^55): the sum exact + mag = the isqrt');
  /* Pythagorean perfect squares: S = hyp^2 EXACTLY — the floor must be hyp */
  let pyOk = true, pyN = 0;
  for (const [p, q, h] of [[3, 4, 5], [5, 12, 13], [8, 15, 17], [7, 24, 25], [20, 21, 29], [9, 40, 41], [48, 55, 73], [11, 60, 61]]) {
    const t = Math.floor(134217727 / q);      /* the deepest scale in range */
    for (const tt of [t, t - 1, 1, 3, 13421772]) {
      if (p * tt > 134217727 || q * tt > 134217727) continue;
      pyN++;
      if (api.sh1LookMagSqrt0(p * tt, q * tt) !== h * tt) pyOk = false;
      if (sumBig(p * tt, q * tt) !== bigSum(p * tt, q * tt)) pyOk = false;
    }
  }
  check(pyOk && pyN >= 20,
    `the Pythagorean perfect-square scales: mag = hyp*t exactly and the sum exact in all ${pyN} cases`);
  /* both legs at the ceiling */
  check(api.sh1LookMagSqrt0(134217727, 134217727) === Number(bigIsqrt(bigSum(134217727, 134217727))) &&
    api.sh1LookMagSqrt0(134217727, 134217726) === Number(bigIsqrt(bigSum(134217727, 134217726))),
    'both legs at the 2^27-1 ceiling: the isqrt holds');
  /* small in-range values keep the plain GTE law */
  check(api.sh1LookMagSqrt0(3, 4) === 5 && api.sh1LookMagSqrt0(0, 0) === 0 &&
    api.sh1LookMagSqrt0(1, 0) === 1 && api.sh1LookMagSqrt0(-1, -7) === 7,
    'the sane range: (3,4)->5, (0,0)->0, (1,0)->1, (-1,-7)->7 (the GTE floor law unchanged)');
}

/* ---- 6. engineLookAtQuat END-TO-END at the hostile pair -------------- */
{
  const f32 = Math.fround;
  /* the hostile pair: pos [0,0,0], lookAt x = 524287.99976 m — the Q12
   * clamp's own edge (tQ12 = 2147483646, dQ8[0] = 134217727 = 2^27-1) */
  const pos = [0, 0, 0];
  const lookAt = [524287.99976, 0, 0];
  const tQ12 = [api.sh1LookQ12(f32(lookAt[0])), api.sh1LookQ12(f32(-lookAt[1])), api.sh1LookQ12(f32(-lookAt[2]))];
  const pQ12 = [0, 0, 0];
  const dQ8 = [0, 1, 2].map(i => (((tQ12[i] - pQ12[i]) | 0) >> 4));
  check(dQ8[0] === 134217727 && dQ8[1] === 0 && dQ8[2] === 0,
    `the hostile pair derives dQ8 = [${dQ8}] (tQ12 = ${tQ12[0]}, the >>4 wrap)`);
  check(sumBig(dQ8[0], dQ8[2]) === bigSum(dQ8[0], dQ8[2]),
    'the sum fed to sqrt at the hostile pair EQUALS the BigInt truth (the C int64, sh1_camera.c:1162-1163)');
  const magBig = bigIsqrt(bigSum(dQ8[0], dQ8[2]));
  check(api.sh1LookMagSqrt0(dQ8[0], dQ8[2]) === Number(magBig),
    `the hostile mag = the BigInt isqrt ${magBig} (the C's clk_sqrt0 over the exact u64 sum)`);

  /* the BigInt-referenced expected chain: the SAME extracted ratan2/LUT/
   * Shepperd tail, but the mag from the BigInt ground truth */
  const refQuat = (posIn, laIn) => {
    const t = [api.sh1LookQ12(f32(laIn[0])), api.sh1LookQ12(f32(-laIn[1])), api.sh1LookQ12(f32(-laIn[2]))];
    const p = [api.sh1LookQ12(f32(posIn[0])), api.sh1LookQ12(f32(-posIn[1])), api.sh1LookQ12(f32(-posIn[2]))];
    const d = [0, 1, 2].map(i => (((t[i] - p[i]) | 0) >> 4));
    const mag = Number(bigIsqrt(bigSum(d[0], d[2])));   /* the BigInt-referenced mag */
    const rot = [api.sh1LookRatan2(-d[1], mag), api.sh1LookRatan2(d[0], d[2]), 0];
    const m9 = [];
    /* the extracted sh1LookRotZxyNeg is module-scoped to the page text —
     * the harness evals it (same closure as engineLookAtQuat) */
    const rotFn = new Function(src + `
      return (rot, m9) => sh1LookRotZxyNeg(rot, m9);`)();
    rotFn(rot, m9);
    for (let i = 0; i < 9; i++) m9[i] = (m9[i] << 16) >> 16;
    const ax = [m9[0] / 4096, -m9[3] / 4096, -m9[6] / 4096];
    const ay = [-m9[1] / 4096, m9[4] / 4096, m9[7] / 4096];
    const az = [-m9[2] / 4096, m9[5] / 4096, m9[8] / 4096];
    const tr = ax[0] + ay[1] + az[2];
    let q;
    if (tr > 0) {
      const s = Math.sqrt(tr + 1) * 2;
      q = [(ay[2] - az[1]) / s, (az[0] - ax[2]) / s, (ax[1] - ay[0]) / s, 0.25 * s];
    } else if (ax[0] > ay[1] && ax[0] > az[2]) {
      const s = Math.sqrt(1 + ax[0] - ay[1] - az[2]) * 2;
      q = [0.25 * s, (ay[0] + ax[1]) / s, (az[0] + ax[2]) / s, (ay[2] - az[1]) / s];
    } else if (ay[1] > az[2]) {
      const s = Math.sqrt(1 + ay[1] - ax[0] - az[2]) * 2;
      q = [(ay[0] + ax[1]) / s, 0.25 * s, (az[1] + ay[2]) / s, (az[0] - ax[2]) / s];
    } else {
      const s = Math.sqrt(1 + az[2] - ax[0] - ay[1]) * 2;
      q = [(az[0] + ax[2]) / s, (az[1] + ay[2]) / s, 0.25 * s, (ax[1] - ay[0]) / s];
    }
    const l = Math.sqrt(q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3]);
    if (l > 1e-12) { q[0] /= l; q[1] /= l; q[2] /= l; q[3] /= l; }
    return q;
  };
  const jq = api.engineLookAtQuat(pos, lookAt);
  const rq = refQuat(pos, lookAt);
  check(jq[0] === rq[0] && jq[1] === rq[1] && jq[2] === rq[2] && jq[3] === rq[3],
    'engineLookAtQuat END-TO-END at the hostile pair = the BigInt-referenced chain (exact component match)');

  /* the mag-SENSITIVE hostile pair: dy = 2^27-1 too (vx = ratan2(-dy, mag)) */
  const la2 = [524287.99976, -524287.99976, 0];
  const jq2 = api.engineLookAtQuat(pos, la2);
  const rq2 = refQuat(pos, la2);
  check(jq2[0] === rq2[0] && jq2[1] === rq2[1] && jq2[2] === rq2[2] && jq2[3] === rq2[3],
    'the dy-hostile pair (dQ8 = [2^27-1, 2^27-1, 0]): the full chain matches the BigInt-referenced form');
}

console.log(`== mag exact gate: ${PASS} pass, ${FAIL} fail ==`);
process.exit(FAIL ? 1 : 0);
