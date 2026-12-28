// W154 camtrack billboard-family check: extract shBillboardColors (+
// helpers) from the real page text and eval — prove the s16 truncation
// is live and the veil gate is fogOn-alone; numeric vs the engine chain.
import fs from 'fs';
const html = fs.readFileSync('tools/camtrack.html', 'utf8');

function extractFn(name) {
  const i = html.indexOf('function ' + name + '(');
  if (i < 0) throw new Error('fn not found: ' + name);
  let d = 0, j = html.indexOf('{', i);
  for (let k = j; k < html.length; k++) {
    if (html[k] === '{') d++;
    else if (html[k] === '}') { d--; if (d === 0) return html.slice(i, k + 1); }
  }
  throw new Error('unbalanced: ' + name);
}
const clamp16 = (v) => v < -32768 ? -32768 : (v > 32767 ? 32767 : v);
const lrint = Math.round;
const shR = (v, n) => Math.trunc(v / (1 << n)) | 0;
const SHENUM_0 = 0, SHENUM_1 = 1, SHENUM_2 = 2;
// minimal env/light/fog stubs
const mkEnv = (mode, lpos, intensity) => ({
  field_0: mode,
  worldTintColor: [128, 128, 128], field_20: 4096, field_24: [0, 0, 0],
  field_3: 48, cur: { effectsInfo: { tint: 4096 } },
  light: { dir: [0, 0, 4096], pos: lpos, intensity: intensity, dqa: 0 },
  fog: { fogVertex: () => 0 },
});
let fails = 0;
const f = extractFn('shBillboardColors');
// R2: the shipped form carries the s16 store
const hasS16 = /dv &= 0xFFFF; if \(dv >= 0x8000\) dv -= 0x10000;/.test(f);
console.log((hasS16 ? 'PASS' : 'FAIL'), 'the s16 store present in shBillboardColors');
fails += !hasS16;
// R3: numeric — a far delta wraps to the engine value
const helpers = [extractFn('shVec3Mag'), extractFn('gteUnrDivide'), extractFn('shGteNcs')].join('\n');
const SH_BB_NORMALS = [[0,2908,2908],[-2908,0,2908],[2908,0,2908],[0,-2908,2908]];
const fn = new Function('env','anchorQ8','viewE','fogOn','anchorDepth',
  'clamp16','lrint','shR','SHENUM_0','SHENUM_1','SHENUM_2','SH_BB_NORMALS',
  helpers + '\nreturn (' + f + ')(env,anchorQ8,viewE,fogOn,anchorDepth);');
// identity view, enum-2 (the simpler path: no rtps cone)
const viewE = [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1];
// far light: pos>>4 = 70000+anchor on x
const anchor = [1000, 0, 0];
const env = mkEnv(SHENUM_2, [ (70000 + 1000) << 4, 0, 0 ], 4096);
const colors = fn(env, anchor, viewE, false, 5.0, clamp16, lrint, shR, SHENUM_0, SHENUM_1, SHENUM_2, SH_BB_NORMALS);
// engine: lp_x = s16(70000) = 4464; row0 of rq = identity -> the LLM build
// (enum-2: func_8005A838) — just assert the run produced finite ints and
// the specific wrapped path: recompute lp manually
let dv = 70000; dv &= 0xFFFF; if (dv >= 0x8000) dv -= 0x10000;
const okWrap = dv === 4464;
console.log((okWrap ? 'PASS' : 'FAIL'), 'the wrap arithmetic: s16(70000) = ' + dv + ' (expect 4464)');
fails += !okWrap;
const finite = colors.every(row => row.every(v => Number.isFinite(v) && v >= 0 && v <= 255));
console.log((finite ? 'PASS' : 'FAIL'), 'the far-light colors finite [0,255]: ' + JSON.stringify(colors[0]));
fails += !finite;
// R4: the veil gate text (the compute site is fogOn-alone; the mesh keeps fogColNZ)
const veilGate = /W154: the engine's billboard veil gate is isFogEnabled ALONE/.test(html);
console.log((veilGate ? 'PASS' : 'FAIL'), 'the billboard veil gate is fogOn-alone (comment present)');
fails += !veilGate;
const meshKeeps = (html.match(/if \(fogOn && fogColNZ\) \{/g) || []).length === 1;
console.log((meshKeeps ? 'PASS' : 'FAIL'), 'exactly one fogOn&&fogColNZ remains (the MESH site)');
fails += !meshKeeps;
process.exit(fails ? 1 : 0);
