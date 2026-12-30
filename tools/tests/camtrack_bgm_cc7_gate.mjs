#!/usr/bin/env node
/* camtrack_bgm_cc7_gate.mjs — W202: THE W137 STREAM-CC7 CARRY GATE.
 *
 * THE LAW (the C twin's own W137 record, src/sh1_bgm.c — all cites read
 * live from this checkout):
 *   - the tracker: g_bgmCc7[16] seeded 127 (sh1_bgm.c:1633-1636, the
 *     engine's mvol_3 boot seed smf_io.c:700), written by the stream's
 *     own control_change case 0x7 events (the parse sh1_bgm.c:1788-1792:
 *     cc7 = (ctrl == 0x07) ? value & 0x7F : -1; the walk :764-769);
 *   - the bake: v->gain = evv->gain * bgm_stream_cc7_factor(ev->channel)
 *     at key-on (sh1_bgm.c:741-747; the engine bakes volume_calc's
 *     mvol_3 term at key-on, smf_io.c:1148);
 *   - the factor (sh1_bgm.c:493-504): no layerChannels row -> 1.0
 *     (the legacy all-audible form); a MANAGED slot (1..7) -> 1.0 (the
 *     per-frame layer write owns the channel); an UNMANAGED slot
 *     (0/>7) -> cc7[ch]/127;
 *   - the row gate: g_bgmHaveLayerCh arms on the layerChannels ROW
 *     alone (sh1_bgm.c:1674-1681) — the fresh-boot flags gate only the
 *     LAYER law (the W109-A null-rows keep the legacy layer form while
 *     the stream's own CC7 still applies);
 *   - the census (sh1_bgm.c:443-457): 13 songs (C, D2, E, E2, H, H2,
 *     K, L, P, R, T, T2, X — all-zero rows) send CC7=0x6E=110 at t=0
 *     on every note-carrying channel: the old player was 127/110 =
 *     15.45% loud on them.
 *
 * THIS GATE (no corpus GLBs, no rip): extracts the SHIPPED parse +
 * factor from the real page text and evals them (the w130_texwin /
 * bedgain pattern), plus the structural leg asserting the tracker
 * state, the dispatch branch, the fire bake, and the ledger/re-apply
 * sites.
 *
 * usage: node camtrack_bgm_cc7_gate.mjs [camtrack.html]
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

/* extract a top-level `function name(...)` verbatim (the bedgain form) */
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
console.log('W202 CAMTRACK STREAM-CC7 GATE (the W137 carry)');
console.log('='.repeat(72));

/* ---- 1. the structural leg ------------------------------------------- */
check(/cc7: \(sh1xJi\(e, 'ctrl', -1\) === 0x07\) \? \(sh1xJi\(e, 'value', 0\) & 0x7F\) : -1/
  .test(html),
  'the parse captures ev.cc7 ((ctrl==0x07) ? value&0x7F : -1 — sh1_bgm.c:1788-1792)');
check(/hasLayerCh = true;/.test(html) &&
  /if \(hasLayerCh && lf\)/.test(html),
  'the row gate: hasLayerCh arms on the layerChannels row ALONE (sh1_bgm.c:1674-1681)');
check(/} else if \(ev\.cc7 >= 0\) \{/.test(html) &&
  /sh1xBgm\.cc7\[ev\.channel & 15\] = ev\.cc7;/.test(html),
  'the dispatch: the BGMEV_OTHER CC7 tracker update (sh1_bgm.c:764-769)');
/* W219: the bake line gained the express factor (the CC11 law rides
 * the same gain0) — the pre-W219 single-factor form is superseded */
check(/const gain0 = pv\.gain \* sh1xBgmStreamCc7\(data, ev\.channel\) \*/.test(html) &&
  /sh1xBgmExpressFactor\(ev\.channel\);/.test(html) &&
  /gn\.gain\.value = sh1xBgmMixGain\(data, ev\.channel, gain0\)/.test(html),
  'the fire bake: gain0 = pv.gain * the stream CC7 * express factors, applied at key-on (sh1_bgm.c:741-747 + the W219 express term)');
/* W209 note: the ledger entry now also carries the W111 ADSR state
 * AFTER gain0 (the ledger's pv/adsr fields mirror the C's own
 * BgmLiveVoice, which carries `double gain` AND `Sh1Adsr adsr`
 * together — sh1_bgm.c:233-235). The LAW is that the ledger entry
 * CARRIES gain0 (the C's v->gain persists through release/resume), not
 * that gain0 is the object's last property — accept both forms (the
 * pre-W209 tail form and the gain0, + adsr-fields form).        */
check(/pv, gain0[,\n]/.test(html),
  'the ledger entry carries gain0 (the C\'s v->gain persists through release/resume)');
check(/sh1xBgmMixGain\(b\.data, l\.channel, l\.gain0\)/.test(html) &&
  /sh1xBgmMixGain\(data, l\.channel, l\.gain0\)/.test(html),
  'the per-frame re-apply + resume read l.gain0 (the baked voice gain)');
check(/b\.cc7 = \[127, 127, 127, 127, 127, 127, 127, 127, 127, 127, 127, 127, 127, 127, 127, 127\];/.test(html),
  'the Start re-seed: every channel 127 (sh1_bgm.c:1633-1636 / smf_io.c:700)');
check(/streamCc7: \{/.test(html) && /gain0: l\.gain0/.test(html),
  'bgmState() surfaces the tracker + the per-voice gain0 observables');

/* ---- 2. the parse + factor battery (eval the shipped code) ----------- */
const FN = ['sh1xJn', 'sh1xJi', 'sh1xBgmJd2i', 'sh1xBgmFromExtras',
  'sh1xBgmStreamCc7'];
let src = '';
for (const n of FN) {
  const t = extractFunction(n);
  if (!t) { console.log(`  **FAIL function ${n} not found`); process.exit(1); }
  src += t + '\n';
}
/* the factor reads the sh1xBgm run state — a minimal stand-in */
const stateSrc = 'const sh1xBgm = { cc7: null };\n';
const api = new Function(stateSrc + src +
  '\nreturn { sh1xBgmFromExtras, sh1xBgmStreamCc7, sh1xBgm };')();
ok(`the shipped parse + factor family extracted (${FN.length} functions)`);

/* the C's row law: 16-entry layerChannels, slots per channel.
 * A minimal valid bgm block with ONE note voice (the bed's tinyWav form
 * is not needed — the parse only counts playable voices, and the CC7
 * legs below never fire). */
function bgmBlock(fields, events) {
  return { bgm: Object.assign({
    schema: 'w99-bgm-1',
    events: events || [
      { type: 'controlChange', time: 0, channel: 0, ctrl: 0x07, value: 0x6E },
      { type: 'noteOn', time: 1, channel: 0, note: 60, vel: 127,
        voices: [{ vag: 1, tone: 100, toneVol: 127, pitch: 0x1000,
          vagBytes: 'A'.repeat(32), sampleRate: 44100 }] }
    ]
  }, fields) };
}

/* 2a. the row gate: the row ALONE arms the CC7 law (no flags needed) */
{
  const d = api.sh1xBgmFromExtras(bgmBlock({
    src: { layerChannels: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0] } }));
  check(d && d.hasLayerCh === true && d.hasLayerLaw === false,
    'the ROW alone: hasLayerCh true, hasLayerLaw false (the W109-A null-row form — the flags gate only the layer law)');
  const d2 = api.sh1xBgmFromExtras(bgmBlock({
    src: { layerChannels: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
           layerFlags: [0] } }));
  check(d2 && d2.hasLayerCh === true && d2.hasLayerLaw === true,
    'the row + flags: both gates arm (the full layer law)');
  const d3 = api.sh1xBgmFromExtras(bgmBlock({ src: {} }));
  check(d3 && d3.hasLayerCh === false && d3.hasLayerLaw === false,
    'no row at all: both gates stay off (the legacy all-audible form)');
}

/* 2b. the factor: the census's three classes */
{
  const row = { layerChannels: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0] };
  const d = api.sh1xBgmFromExtras(bgmBlock({ src: row }));
  api.sh1xBgm.cc7 = new Array(16).fill(127);
  api.sh1xBgm.cc7[0] = 0x6E;   /* the 13-song class: CC7 110 on ch 0 */
  const fUnmanaged = api.sh1xBgmStreamCc7(d, 0);
  check(Math.abs(fUnmanaged - 110 / 127) < 1e-15,
    `the unmanaged slot-0 channel: cc7/127 = 110/127 = ${(110 / 127).toFixed(6)} (was 1.0 — the 15.45% loud bug)`);
  check(api.sh1xBgmStreamCc7(d, 1) === 1.0,
    'a channel whose slot is 0 but whose OWN cc7 stays 127: 127/127 = 1.0 (no change without the stream write)');
  const dM = api.sh1xBgmFromExtras(bgmBlock({
    src: { layerChannels: [1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
           layerFlags: [1] } }));
  api.sh1xBgm.cc7[0] = 0x6E;
  check(api.sh1xBgmStreamCc7(dM, 0) === 1.0,
    'a MANAGED slot (1..7): the factor is 1.0 — the per-frame layer write owns the channel');
  api.sh1xBgm.cc7 = null;
  check(api.sh1xBgmStreamCc7(d, 0) === 1.0,
    'the idle run state (no Start yet): 1.0 (the legacy guard)');
  const dNoRow = api.sh1xBgmFromExtras(bgmBlock({ src: {} }));
  api.sh1xBgm.cc7 = new Array(16).fill(127);
  api.sh1xBgm.cc7[0] = 0x6E;
  check(api.sh1xBgmStreamCc7(dNoRow, 0) === 1.0,
    'no row parsed: 1.0 (the legacy all-audible form — never under-volume a row-less block)');
}

/* 2c. the parse capture: the cc7 field's domain and the 0x7F mask */
{
  const d = api.sh1xBgmFromExtras(bgmBlock({}, [
    { type: 'controlChange', time: 0, channel: 2, ctrl: 0x07, value: 0xFF },
    { type: 'controlChange', time: 0.5, channel: 3, ctrl: 0x0B, value: 40 },
    { type: 'other', time: 0.75, channel: 4, ctrl: 0x07, value: '90' }
  ]));
  const cc7s = d.events.map(e => e.cc7);
  check(cc7s[0] === 0x7F,
    'ctrl 0x07 value 0xFF -> cc7 0x7F (the engine\'s 7-bit c2 domain mask, sh1_bgm.c:1792)');
  check(cc7s[1] === -1,
    'a NON-0x07 control row -> cc7 -1 (the tracker ignores it)');
  check(cc7s[2] === 0,
    'a numeric ctrl 0x07 with a JUNK string value reads the jint default 0: cc7 = 0 (the C twin\'s own law, sh1_bgm.c:1791-1792 — jint is JV_NUM-strict)');
}

/* 2d. the tracker + bake projection: the 13-song class end-to-end */
{
  const d = api.sh1xBgmFromExtras(bgmBlock({ src: {
    layerChannels: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0] } }, [
    { type: 'controlChange', time: 0, channel: 0, ctrl: 0x07, value: 0x6E },
    { type: 'controlChange', time: 0, channel: 5, ctrl: 0x07, value: 0x6E },
    { type: 'noteOn', time: 1, channel: 0, note: 60, vel: 127,
      voices: [{ vag: 1, toneVol: 127, pitch: 0x1000, vagBytes: 'A'.repeat(32),
        sampleRate: 44100 }] }
  ]));
  api.sh1xBgm.cc7 = new Array(16).fill(127);
  /* the dispatch's tracker update (the shipped `else if (ev.cc7 >= 0)` law,
   * replayed here — the structural leg asserts the real site) */
  for (const ev of d.events) if (ev.cc7 >= 0) api.sh1xBgm.cc7[ev.channel & 15] = ev.cc7;
  const pvGain = (127 / 127) * (127 / 127) / 32;   /* vel 127, toneVol 127 */
  const gain0 = pvGain * api.sh1xBgmStreamCc7(d, 0);
  const cGain = pvGain * (110 / 127);
  check(Math.abs(gain0 - cGain) < 1e-15 &&
    Math.abs(gain0 / pvGain - 110 / 127) < 1e-12,
    'the bake: gain0 = pv.gain * 110/127 — the 13-song class now plays at the engine\'s mvol_3 level (was pv.gain * 1.0)');
  check(Math.abs(gain0 / (pvGain * 1.0) - 110 / 127) < 1e-12,
    'the loudness delta closed: 127/110 = 1.154545 (the old +15.45%) eliminated');
}

console.log(`== stream-cc7 gate: ${PASS} pass, ${FAIL} fail ==`);
process.exit(FAIL ? 1 : 0);
