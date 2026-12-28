#!/usr/bin/env node
/* camtrack_bedgain_harness.mjs — W145-4 #3: the ambient-bed gain-factor
 * harness (the W122 volumeMin base term + the W106 `volume` fraction
 * carry).
 *
 * THE LAW (the merge-reviewed C twin, src/sh1_audio.c:973/:1012-1029 —
 * read verbatim at the branch's verification): the bed voice keeps the
 * RAW jnum(vj,"gain",1.0) with NO [0,1] clamp (:973, B3-F1's core),
 * THEN — only for a payload that parses — the C multiplies the ROW's
 * own two runtime factors the V46-era JS parse omitted:
 *   (a) W122 volumeMin base term (:1012-1028): vmin = jint(row,
 *       "volumeMin",0) clamped to the q0_7 s8 domain [-128,127];
 *       base = 127+vmin, floored at 0; v->gain *= ((base*127)>>7)/127.0
 *       (an absent/zero volumeMin still trims to 126/127 — the engine's
 *       own voll for a full row is Sd_SeVolumeGet(127) = 126);
 *   (b) W106 row volume (:1029): v->gain *= jnum(row,"volume",1.0) —
 *       the RESOLVED linear fraction (the bed table's descriptive
 *       "Q8(...)" STRINGS take the JV_NUM-only default 1.0).
 * Both fields live on the BED ROW, not the voice. Real beds played
 * >=0.79% hot in the JS (up to ~8x on the W122-recorded rows).
 *
 * The reference numbers this battery reproduces: THRF905's wheelchair
 * creak (tools/audio_bed_table.json THRF905 row 0: volumeMin 0, volume
 * the STRING "Q8(0.25f) falloff Q12(8.0f)" -> default 1.0) — raw emitted
 * gain 0.96142 -> 0.96142 * 126/127 = 0.9538497637795277; the alley
 * drone (volumeMin -20) -> factor 106/127.
 *
 * This harness extracts the SHIPPED sh1xAudioFromExtras + its helper
 * family from the real page text and EVALs them (not a re-implementation
 * — the w130_texwin gate pattern), so the proof holds with NO corpus
 * GLBs and NO game rip (camtrack_w127_roombed_audit.mjs /
 * camtrack_audio_audit.mjs encode the same law but need the rip, absent
 * in this sandbox).
 *
 * W202: the extraction list MUST carry the FULL dependency closure of
 * sh1xAudioFromExtras. W183-AUD2 (6176aa7) added the ambient parse call
 * inside sh1xAudioFromExtras (camtrack.html `ambient: sh1xAmbientFromExtras
 * (aud)` — the C's ambient_embed_parse twin, sh1_audio.c:843-908), and this
 * harness's FN_NAMES went stale: the eval'd sh1xAudioFromExtras threw
 * ReferenceError: sh1xAmbientFromExtras is not defined at the first parse
 * — the gate was RED at HEAD (the 12-23 harness predates the 12-27
 * feature). The fix: sh1xAmbientB64 + sh1xAmbientFromExtras join the list
 * (the ambient twin's own helper — atob is the only outer dependency,
 * a Node global since 16). The gain battery below is UNCHANGED: the
 * test rows carry no audio.ambient block, so the ambient leg returns null
 * (the graceful-no-op law) and the verified law stays the W122/W106
 * factor carry.
 *
 * usage: node camtrack_bedgain_harness.mjs [camtrack.html]
 *   (default ../../tools/camtrack.html; run it against a pristine-main
 *    checkout to see the CONTROL — the raw-gain-only parse)
 * exit:  0 all PASS, 1 any FAIL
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

/* extract a top-level `function name(...)` verbatim */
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
const FN_NAMES = ['sh1xJn', 'sh1xJi', 'sh1xJib', 'sh1xAudioB64Bytes',
  'sh1xWavParse', 'sh1xAmbientB64', 'sh1xAmbientFromExtras',
  'sh1xAudioFromExtras'];
let src = '';
for (const n of FN_NAMES) {
  const t = extractFunction(n);
  if (!t) { console.log(`  **FAIL function ${n} not found`); process.exit(1); }
  src += t + '\n';
}
const api = new Function(src + '\nreturn { sh1xAudioFromExtras };')();
ok(`the shipped bed-parse family extracted (${FN_NAMES.length} functions)`);

/* a minimal valid PCM16 MONO WAV (the C's wav_parse is mono-only) */
function tinyWav() {
  const hdr = Buffer.alloc(44);
  hdr.write('RIFF', 0); hdr.write('WAVE', 8);
  hdr.write('fmt ', 12); hdr.writeUInt32LE(16, 16);
  hdr.writeUInt16LE(1, 20); hdr.writeUInt16LE(1, 22);   /* PCM mono */
  hdr.writeUInt32LE(9819, 24); hdr.writeUInt32LE(19638, 28);
  hdr.writeUInt16LE(2, 32); hdr.writeUInt16LE(16, 34);
  hdr.write('data', 36); hdr.writeUInt32LE(32, 40);    /* 16 frames */
  return Buffer.concat([hdr, Buffer.alloc(32, 0)]).toString('base64');
}
const WAV64 = tinyWav();

/* one bed row with one voice; the row carries the factor fields */
function bedRow(fields, voiceGain) {
  return Object.assign({
    sfx: 'T', sfxId: 1, bootPlay: 1, weatherDependent: 0,
    voices: [{ gain: voiceGain, wav: WAV64 }]
  }, fields);
}
function parseGain(row) {
  const out = api.sh1xAudioFromExtras({ bed: [row] });
  return out.rows[0].voices[0].gain;
}
/* the C's law (sh1_audio.c:973/:1012-1029) as the reference */
function cGain(raw, volumeMin, volume) {
  let vmin = volumeMin;
  if (typeof vmin !== 'number') vmin = 0;      /* jint default 0        */
  if (vmin < -128) vmin = -128;
  if (vmin > 127) vmin = 127;
  let base = 127 + vmin;
  if (base < 0) base = 0;
  let g = raw * (((base * 127) >> 7) / 127);
  if (typeof volume !== 'number') volume = 1;  /* jnum default 1.0      */
  return g * volume;
}

/* ---- 1. the THRF905 reference rows (the gates' own fixtures) ---------- */
check(Math.abs(parseGain(bedRow({ volumeMin: 0, volume: 'Q8(0.25f) falloff Q12(8.0f)' }, 0.96142))
  - 0.96142 * 126 / 127) < 1e-12,
  'the creak row (volumeMin 0, volume the descriptive STRING -> default 1.0): 0.96142 -> '
  + `${(0.96142 * 126 / 127).toPrecision(10)} (the W122 126/127 trim)`);
check(Math.abs(parseGain(bedRow({ volumeMin: -20, volume: 'Q8(9.0f / 16.0f)' }, 0.96142))
  - 0.96142 * 106 / 127) < 1e-12,
  'the drone row (volumeMin -20 -> base 107 -> (107*127)>>7 = 106): 0.96142 -> '
  + `${(0.96142 * 106 / 127).toPrecision(10)}`);

/* ---- 2. the factor laws across the domain --------------------------- */
const cases = [
  [{}, 1.0, cGain(1.0, undefined, undefined)],                    /* absent both -> 126/127 */
  [{ volumeMin: 0 }, 1.0, cGain(1.0, 0, undefined)],
  [{ volumeMin: -128 }, 1.0, cGain(1.0, -128, undefined)],        /* base 0 -> silence */
  [{ volumeMin: -200 }, 1.0, cGain(1.0, -200, undefined)],        /* clamp -128 */
  [{ volumeMin: 200 }, 1.0, cGain(1.0, 200, undefined)],          /* clamp 127 -> 252/127 */
  [{ volume: 0.5 }, 1.0, cGain(1.0, undefined, 0.5)],
  [{ volume: 0 }, 1.0, cGain(1.0, undefined, 0)],
  [{ volumeMin: -20, volume: 0.435294 }, 1.0, cGain(1.0, -20, 0.435294)],
  [{ volumeMin: 0, volume: 1 }, 1.5, cGain(1.5, 0, 1)],          /* B3-F1: raw 1.5 UNCLAMPED */
  [{ volumeMin: 0, volume: 1 }, -0.5, cGain(-0.5, 0, 1)],         /* negative stays negative */
];
let all = true;
for (const [fields, raw, want] of cases) {
  const got = parseGain(bedRow(fields, raw));
  if (Math.abs(got - want) > 1e-12) { all = false; bad(`row ${JSON.stringify(fields)} raw ${raw}: JS ${got} != C ${want}`); }
}
check(all, `the factor law over ${cases.length} rows (clamps, domain edges, the C's exact order)`);

/* ---- 3. B3-F1's core STAYS: no [0,1] clamp on the raw value --------- */
const g15 = parseGain(bedRow({ volumeMin: 0, volume: 1 }, 1.5));
check(g15 > 1.0 && Math.abs(g15 - 1.5 * 126 / 127) < 1e-12,
  `B3-F1 core intact: a hand-edited 1.5 stays ABOVE 1.0 (${g15.toPrecision(8)}) — only the C's own factors apply`);

console.log(`== bedgain harness: ${PASS} pass, ${FAIL} fail ==`);
process.exit(FAIL ? 1 : 0);
