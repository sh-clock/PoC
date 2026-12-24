#!/usr/bin/env node
/* camtrack_xa_align_harness.mjs — W145-4 #4: the raw-XA sector-alignment
 * register gate harness (the hostile-class latent carry).
 *
 * THE LAW (the merge-reviewed C twin, src/sh1_audio.c:3050/:3151 — read
 * verbatim at the branch's verification): xa_raw_decode rejects
 * non-sector-aligned payloads BEFORE any decode:
 *     if (n == 0 || (n % XA_SECTOR_PAYLOAD) != 0) return NULL;
 * (XA_SECTOR_PAYLOAD = XA_NUM_CHUNKS * XA_CHUNK_BYTES = 2304, :3001) and
 * the register's diagnostic prints "sh1_audio: XA sfxId %d: raw payload
 * undecodable (%s)" with %s = "not sector-aligned" for the misaligned
 * class (:3148-3152). The JS register accepted ANY payload >= 2304 bytes
 * and the decode's Math.floor(u8.length / 2304) silently DROPPED a
 * partial tail sector — a hostile/corrupt payload played a truncated
 * stream instead of being refused. LATENT on the shipped corpus: every
 * staged rip payload is sector-aligned (the C twin's own census — the
 * factory payload gate stages whole-sector XA rips), so no shipped row
 * changes behavior; the gate closes the hostile class.
 *
 * This harness extracts the SHIPPED register family from the real page
 * text and EVALs it (not a re-implementation — the w130_texwin gate
 * pattern), then registers fabricated payloads:
 *   - 2304*2+100 bytes (a 2-sector payload with a 100-byte partial tail)
 *     — must be DROPPED PRE-DECODE (dataOnly stays true, the C's own
 *     diagnostic drop string, no decode metadata on the row);
 *   - 2304*2 and 2304*1 bytes (aligned) — must REGISTER (no regression);
 *   - a <2304 byte payload — dropped with the alignment diagnostic (the
 *     C rejects n % 2304 != 0 for ANY n, incl. the short class).
 *
 * usage: node camtrack_xa_align_harness.mjs [camtrack.html]
 *   (default ../../tools/camtrack.html; run it against a pristine-main
 *    checkout to see the CONTROL — the misaligned payload REGISTERS)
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

/* extract a top-level `function name(...)` / `const NAME =` verbatim */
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
    let depth = 0, j = open;
    for (; j < html.length; j++) {
      if (html[j] === '[') depth++;
      else if (html[j] === ']') { depth--; if (depth === 0) break; }
    }
    return html.slice(i, j + 1) + ';';
  }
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

/* a zero-byte XA payload of n bytes (decodes to silence — only the
 * register gate is asserted, never the decode product)               */
function row(nBytes) {
  return { sfxId: 4664, speaker: 'T',
    payload: { xaBytes: Buffer.alloc(nBytes, 0).toString('base64'),
               wavRate: 37800, wavChannels: 2, sectors: 115 } };
}
function register(nBytes) {
  return api.sh1xCharaVoicesFromExtras({ name: 'ALIGN', voices: [row(nBytes)] }).rows[0];
}

/* ---- 1. THE CONTROL CASE: 2 sectors + a 100-byte partial tail ---------- */
{
  const r = register(2304 * 2 + 100);
  check(r.dataOnly === true && /not sector-aligned/.test(r.drop),
    `a ${2304 * 2 + 100}-byte payload (2 sectors + 100-byte tail) is DROPPED PRE-DECODE`
    + ` — "${r.drop}" (the C's xa_raw_decode n % XA_SECTOR_PAYLOAD gate, sh1_audio.c:3050)`);
  check(r.rate !== 44100 && r.rawDecoded !== true,
    'the misaligned row carries NO decode metadata (never decoded)');
}

/* ---- 2. the aligned forms still REGISTER (no regression) -------------- */
{
  const r2 = register(2304 * 2);
  const r1 = register(2304);
  check(r2.dataOnly === false && r2.rawDecoded === true && r2.rate === 44100,
    'an exactly-2-sector (4608 B) payload still registers');
  check(r1.dataOnly === false && r1.rawDecoded === true && r1.rate === 44100,
    'an exactly-1-sector (2304 B) payload still registers');
}

/* ---- 3. the short class: the C rejects n % 2304 != 0 for ANY n -------- */
{
  const r = register(100);
  check(r.dataOnly === true && /not sector-aligned/.test(r.drop),
    `a 100-byte payload drops with the SAME diagnostic (the C's law is the
 modulus, not a length minimum) — "${r.drop}"`);
}

console.log(`== xa-align harness: ${PASS} pass, ${FAIL} fail ==`);
process.exit(FAIL ? 1 : 0);
