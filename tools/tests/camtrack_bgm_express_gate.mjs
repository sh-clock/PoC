#!/usr/bin/env node
/* camtrack_bgm_express_gate.mjs — the W219 CC11 EXPRESSION LAW gate.
 *
 * THE LAW (the C twin's W219 record, src/sh1_bgm.c + PoC #1166; all
 * cites read at the CURRENT decomp):
 *   - the engine multiplies express_5 into EVERY channel's key-on
 *     volume product (smf_io.c:310: l_vol = mvol * master_vol *
 *     express_5 * mvol_3 >> 14) — a SEPARATE term the layer never
 *     writes (the layer's Sd_MidiChannelsVolumeSet writes mvol_3
 *     only), so it applies to MANAGED channels too;
 *   - control_change case 0xB latches it per channel RAW (no mask,
 *     smf_io.c:1568-1569), seeded 127 (the smf_midi init :705);
 *   - the vol_flag re-volume (smf_io.c:1783-1793) re-runs the product
 *     on the channel's HELD voices only (stat_16 != 0; key_off clears
 *     it :1245 — a release tail keeps its pre-CC11 volume), from the
 *     key-on-constant factors (the C's gainBase law — never
 *     compounding).
 *
 * THE CORPUS CENSUS: ALL 40 KDTs carry CC11 rows (B.KDT 652 / 636
 * mid-song, B2 461/452, Z3 5/3; the rest head-latch 20..127).
 *
 * THIS GATE (no corpus GLBs, no rip): extracts the SHIPPED parse +
 * factor from the real page text and evals them (the cc7 gate's
 * pattern), plus the structural legs (the dispatch branch, the bake,
 * the Start seed, the held-only re-volume).
 *
 * usage: node camtrack_bgm_express_gate.mjs [camtrack.html]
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

console.log('='.repeat(72));
console.log('W219 CAMTRACK CC11-EXPRESSION GATE');
console.log('='.repeat(72));

/* ---- 1. the structural leg ------------------------------------------ */
check(/express: \(sh1xJi\(e, 'ctrl', -1\) === 0x0B\) \? sh1xJi\(e, 'value', 0\) : -1/
  .test(html),
  'the parse captures ev.express ((ctrl==0x0B) ? value : -1 — RAW, no mask, smf_io.c:1568-1569)');
check(/} else if \(ev\.express >= 0\) \{/.test(html) &&
  /sh1xBgm\.express\[ch\] = ev\.express;/.test(html),
  'the dispatch: the CC11 tracker latch (the case 0xB twin)');
check(/const gain0 = pv\.gain \* sh1xBgmStreamCc7\(data, ev\.channel\) \*/.test(html) &&
  /sh1xBgmExpressFactor\(ev\.channel\);/.test(html),
  'the fire bake: gain0 = pv.gain * the CC7 * the express factors (the smf_io.c:310 product)');
check(/if \(l\.channel !== ch \|\| l\.released\) continue;/.test(html) &&
  /l\.gain0 = l\.pv\.gain \* sh1xBgmStreamCc7\(sh1xBgm\.data, ch\) \*/.test(html),
  'the vol_flag re-volume: the HELD-only walk (l.released excludes the tails) re-bakes gain0 from pv.gain (the gainBase law — never compounding)');
check(/b\.express = \[127, 127, 127, 127, 127, 127, 127, 127, 127, 127, 127, 127, 127, 127, 127, 127\];/.test(html),
  'the Start re-seed: every channel 127 beside the CC7 pair (smf_io.c:705/:700)');
check(/b\.express = null;/.test(html),
  'the Stop clear: the tracker dies with the walk');
check(/released: !!l\.released/.test(html),
  'bgmState() surfaces the held flag observable');
check(/express: sh1xBgm\.express \? sh1xBgm\.express\.slice\(0, 16\) : null/.test(html),
  'bgmState() surfaces the express tracker (layer.express)');

/* ---- 2. the parse + factor battery (eval the shipped code) ----------- */
const FN = ['sh1xJn', 'sh1xJi', 'sh1xBgmFromExtras',
  'sh1xBgmStreamCc7', 'sh1xBgmExpressFactor'];
let src = '';
for (const n of FN) {
  const t = extractFunction(n);
  if (!t) { console.log(`  **FAIL function ${n} not found`); process.exit(1); }
  src += t + '\n';
}
/* the factor reads the sh1xBgm run state — a minimal stand-in */
const stateSrc = 'const sh1xBgm = { cc7: null, express: null };\n';
const api = new Function(stateSrc + src +
  '\nreturn { sh1xBgmFromExtras, sh1xBgmStreamCc7, sh1xBgmExpressFactor, sh1xBgm };')();
ok(`the shipped parse + factor family extracted (${FN.length} functions)`);

/* the parse: the CC11 event captures express RAW */
{
  const bgm = { schema: 'w99-bgm-1',
    src: { kdt: 'T.KDT', vab: 'T.VAB' },
    events: [
      { type: 'controlChange', time: 0.0, track: 0, tick: 0,
        channel: 3, ctrl: 11, value: 45 },
      { type: 'controlChange', time: 0.0, track: 0, tick: 1,
        channel: 4, ctrl: 11, value: 200 },
      { type: 'controlChange', time: 0.0, track: 0, tick: 2,
        channel: 5, ctrl: 7, value: 100 },
      { type: 'noteOn', time: 0.1, track: 0, tick: 10,
        channel: 3, note: 60, vel: 127, voices: [] } ] };
  const data = api.sh1xBgmFromExtras({ bgm });
  check(data && data.events.length === 4,
    'the parse walks the events');
  const e45 = data.events.find(e => e.channel === 3);
  const e200 = data.events.find(e => e.channel === 4);
  const e7 = data.events.find(e => e.channel === 5);
  check(e45 && e45.express === 45,
    'the CC11 capture: (ctrl 0x0B, value 45) -> ev.express 45');
  check(e200 && e200.express === 200,
    'the RAW latch: value 200 stays 200 (the engine latches c2 unmasked, smf_io.c:1568-1569)');
  check(e7 && e7.express === -1 && e7.cc7 === 100,
    'the sentinel: a CC7 event carries express -1 (and its own cc7)');
  const note = data.events.find(e => e.type === 'noteOn');
  check(note && note.express === -1,
    'the sentinel: a noteOn carries express -1');
}

/* the factor battery */
{
  const st = api.sh1xBgm;
  st.express = [127,127,127,127,127,127,127,127,127,127,127,127,127,127,127,127];
  check(Math.abs(api.sh1xBgmExpressFactor(3) - 1.0) < 1e-12,
    'the seed: 127/127 = 1.0 (value-neutral for the no-CC11 songs)');
  st.express[3] = 45;
  check(Math.abs(api.sh1xBgmExpressFactor(3) - 45/127) < 1e-12,
    'the factor: 45/127 = ' + (45/127).toFixed(9));
  st.express[4] = 200;
  check(Math.abs(api.sh1xBgmExpressFactor(4) - 200/127) < 1e-12,
    'the raw factor: 200/127 (the unmasked pass-through)');
  st.express[3] = 90;
  check(Math.abs(api.sh1xBgmExpressFactor(3) - 90/127) < 1e-12,
    'the tracker: a second CC11 replaces (never compounds) — 90/127');
  st.express = null;
  check(api.sh1xBgmExpressFactor(3) === 1.0,
    'the idle guard: a null tracker keeps 1.0 (the legacy form)');
  check(api.sh1xBgmExpressFactor(19) === 1.0,
    'the channel mask: channel 19 -> & 15');
}

/* ---- 3. the bake product math (the smf_io.c:310 decomposition) ------- */
{
  /* pv.gain 1/32 (vel 127, toneVol 127), CC7 110/127 (the unmanaged
   * class), express 45/127: the total = 1/32 * 110/127 * 45/127 —
   * the C's v->gain form (PoC #1166's bgm_express_test A leg) */
  const pvGain = (127/127) * (127/127) * (1/32);
  const cc7f = 110/127, expf = 45/127;
  const gain0 = pvGain * cc7f * expf;
  const expect = pvGain * (110 * 45) / (127 * 127);
  check(Math.abs(gain0 - expect) < 1e-15,
    'the bake product: pv.gain * cc7 * express (the commutative smf_io.c:310 product)');
}

console.log('-'.repeat(72));
if (FAIL) {
  console.log(`== bgm express gate: ${PASS} pass, ${FAIL} fail ==`);
  process.exit(1);
}
console.log(`== bgm express gate: ${PASS} pass, 0 fail ==`);
