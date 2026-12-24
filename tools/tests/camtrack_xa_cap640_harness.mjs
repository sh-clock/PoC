#!/usr/bin/env node
/* camtrack_xa_cap640_harness.mjs — W145-4 #2: the XA registry cap harness
 * (the W124-B4 SH1_AUDIO_MAX_XA 640 carry).
 *
 * THE LAW (the merge-reviewed C twin): `#define SH1_AUDIO_MAX_XA 640`
 * (src/sh1_audio.c:2910) with the W124-B4 comment (:2906-2909): "the
 * full-corpus cap — the 595-line demand set + the 9 curated extras
 * register in one session (the W114 cap of 64 predated the dialog
 * corpus; the b4 corpus is the owner's 'most voicelines are missing'
 * closure — every demanded line registered)". The C's register gate is
 * `if (g_xaCount >= SH1_AUDIO_MAX_XA)` (:3172) with the diagnostic
 * "sh1_audio: XA registry full (%d) — line %d dropped" (:3173-3175).
 * The JS twin capped at 64 (the pre-b4 W114 cap) — rows 65+ of the big
 * chara GLBs (SIBYL 203, LISA 136, HERO 132 — tools/chara_voice_table
 * .json's own b4 census) dropped while the engine/C plays them.
 *
 * This harness extracts the SHIPPED sh1xCharaVoicesFromExtras + its
 * helper family from the real page text and EVALs them (not a
 * re-implementation — the w130_texwin gate pattern), then registers
 * synthetic chara.rows (a minimal valid PCM16 WAV payload per row,
 * distinct sfxIds — the per-GLB register has no sfxId dedupe, the C's
 * idempotence is session-scoped) and asserts the cap. It runs with NO
 * corpus GLBs (the chara_voices gate that encodes the row census needs
 * glbs_chara, absent in this sandbox).
 *
 * usage: node camtrack_xa_cap640_harness.mjs [camtrack.html]
 *   (default ../../tools/camtrack.html; run it against a pristine-main
 *    checkout to see the CONTROL — the old 64-cap drops row 65)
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

/* extract a top-level `function name(...)` / `const NAME = [` verbatim */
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
function extractConst(name) {
  const i = html.indexOf('const ' + name + ' =');
  if (i < 0) return null;
  const open = html.indexOf('[', i);
  if (open >= 0 && html.slice(i, open).indexOf('\n') < 0) {
    /* array table: bracket matching */
    let depth = 0, j = open;
    for (; j < html.length; j++) {
      if (html[j] === '[') depth++;
      else if (html[j] === ']') { depth--; if (depth === 0) break; }
    }
    return html.slice(i, j + 1) + ';';
  }
  /* scalar: to the end-of-statement semicolon */
  const semi = html.indexOf(';', i);
  return html.slice(i, semi + 1) + '\n';
}
const FN_NAMES = ['sh1xJn', 'sh1xJi', 'sh1xJs', 'sh1xAudioB64Bytes',
  'sh1xXaWavParse', 'sh1xXaVolumeGain', 'sh1xXaCtruncDiv',
  'sh1xXaClamp16', 'sh1xXaDecodeChunk', 'sh1xXaDecodePayload',
  'sh1xXaZigzag', 'sh1xXaResample44100', 'sh1xCharaVoicesFromExtras'];
const CONST_NAMES = ['SH1X_XA_WORDS_PER_BLOCK', 'SH1X_XA_FILTER_POS',
  'SH1X_XA_FILTER_NEG', 'SH1X_XA_ZIGZAG'];
let src = '';
for (const n of CONST_NAMES) {
  const t = extractConst(n);
  if (!t) { console.log(`  **FAIL const ${n} not found`); process.exit(1); }
  src += t + '\n';
}
for (const n of FN_NAMES) {
  const t = extractFunction(n);
  if (!t) { console.log(`  **FAIL function ${n} not found`); process.exit(1); }
  src += t + '\n';
}
const api = new Function(src + '\nreturn { sh1xCharaVoicesFromExtras };')();
ok(`the shipped register family extracted (${FN_NAMES.length} functions + ${CONST_NAMES.length} tables)`);

/* a minimal valid PCM16 mono WAV (the C's xa_wav_parse RIFF law) */
function tinyWav() {
  const hdr = Buffer.alloc(44);
  hdr.write('RIFF', 0); hdr.write('WAVE', 8);
  hdr.write('fmt ', 12); hdr.writeUInt32LE(16, 16);   /* fmt chunk size  */
  hdr.writeUInt16LE(1, 20);                          /* PCM             */
  hdr.writeUInt16LE(1, 22);                          /* mono            */
  hdr.writeUInt32LE(44100, 24);                      /* rate            */
  hdr.writeUInt32LE(88200, 28);                      /* byte rate       */
  hdr.writeUInt16LE(2, 32); hdr.writeUInt16LE(16, 34);
  hdr.write('data', 36); hdr.writeUInt32LE(32, 40);  /* 16 frames       */
  return Buffer.concat([hdr, Buffer.alloc(32, 0)]).toString('base64');
}
const WAV64 = tinyWav();

/* synthetic chara extras: N distinct-sfxId rows, each a valid payload */
function charaExtras(n) {
  const voices = [];
  for (let i = 0; i < n; i++)
    voices.push({ sfxId: i + 1, speaker: 'T', payload: { wav44: WAV64 } });
  return { name: 'CAPTEST', voices };
}

/* ---- 1. 65 rows: the pre-b4 cap dropped row 65; the b4 law keeps it ---- */
{
  const out = api.sh1xCharaVoicesFromExtras(charaExtras(65));
  const reg = out.rows.filter(r => !r.dataOnly).length;
  const dropped = out.rows.filter(r => /registry full/.test(r.drop));
  check(reg === 65 && dropped.length === 0,
    `65 rows: ALL register under the 640 cap (registered ${reg}, dropped ${dropped.length})`);
  check(out.rows.every(r => r.drop === '' || !/registry full/.test(r.drop)),
    '65 rows: no "XA registry full" drop string');
}

/* ---- 2. 641 rows: the cap itself — 640 register, row 641 drops ------- */
{
  const out = api.sh1xCharaVoicesFromExtras(charaExtras(641));
  const reg = out.rows.filter(r => !r.dataOnly).length;
  const full = out.rows.filter(r => /XA registry full \(640\)/.test(r.drop));
  const oldCap = out.rows.filter(r => /XA registry full \(64\)/.test(r.drop));
  check(reg === 640,
    `641 rows: exactly 640 register (SH1_AUDIO_MAX_XA = 640, sh1_audio.c:2910) — got ${reg}`);
  check(full.length === 1 && oldCap.length === 0,
    `641 rows: row 641 drops with the C's own diagnostic form — "XA registry full (640)" (got ${full.length} x640, ${oldCap.length} x64)`);
  check(out.rows[640].dataOnly === true && out.rows[640].drop.includes('640'),
    'the dropped row stays dataOnly (sh1xVoicesPlay refuses it)');
}

/* ---- 3. the raw-xaBytes branch carries the SAME 640 cap -------------- */
{
  /* a 1-sector zero XA payload: 2304 bytes decodes to silence (the
   * shipped decoder is extracted verbatim; only the cap is asserted)  */
  const xa64 = Buffer.alloc(2304, 0).toString('base64');
  const voices = [];
  for (let i = 0; i < 65; i++)
    voices.push({ sfxId: i + 1, speaker: 'T',
      payload: { xaBytes: xa64, wavRate: 37800, wavChannels: 2 } });
  const out = api.sh1xCharaVoicesFromExtras({ name: 'CAPRAW', voices });
  const reg = out.rows.filter(r => !r.dataOnly).length;
  const dropped = out.rows.filter(r => /registry full/.test(r.drop));
  check(reg === 65 && dropped.length === 0,
    `65 raw-xaBytes rows: ALL register under the 640 cap (registered ${reg})`);
}

console.log(`== cap640 harness: ${PASS} pass, ${FAIL} fail ==`);
process.exit(FAIL ? 1 : 0);
