#!/usr/bin/env node
/* camtrack_bgm_rate_gate.mjs — W209: THE VOICE-PAYLOAD RATE GATE.
 *
 * THE LAW (the C twin, src/sh1_bgm.c — all cites read live from this
 * checkout):
 *   - the PITCH REGISTER is authoritative for playback: bgm_fire copies
 *     evv->pitch into the live voice CAPPED — v->pitch =
 *     (evv->pitch > 0x3FFF) ? 0x3FFFu : (evv->pitch < 0 ? 0u : evv->pitch)
 *     (sh1_bgm.c:739-740, the W110 key-on; the spu.c:672-673 twin), and
 *     sh1_bgm_mix advances the sample counter by that register alone —
 *     `const unsigned pitch = v->pitch;` (:1560) ... `ctr += pitch;`
 *     (:1601) — at the 44100 device rate (g_bgmMixRate, :387-391), with
 *     the position extracted as ctr >> 12 (sh1_audio.c:6635) -> the
 *     effective playback rate is 44100 * min(pitch, 0x3FFF) / 4096;
 *   - the emitted sampleRate NEVER plays: dv->rate = (double)sr
 *     (sh1_bgm.c:1843) is the dump/provenance field — set, never read
 *     for playback (grep: the only other write is the drop's 0.0, :1837).
 *     On pitch-consistent data it carries the ripper's +0x800 rounding
 *     (kdt_bgm.py:1037 `rate = (44100*pitch + 0x800) // 0x1000`) — up to
 *     ~0.5 Hz off the C's exact fractional rate (pitch 0x0E00: the C
 *     38587.5, the emitted 38588);
 *   - the parse chain (:1821-1852): sr = jint(vj,"sampleRate",0)
 *     (JV_NUM-strict, sh1_json.c:390-392 — a numeric STRING takes the
 *     default 0); sr <= 0 -> the pitch-derived fallback
 *     (44100*pitch + 0x800) >> 12 (:1822-1824, the V48 int32-wrap twin);
 *     still <= 0 -> the voice drops payload-less (dv->rate = 0.0,
 *     cacheIdx = -1, :1825-1842 — bgm_fire's cacheIdx < 0 drop, :712);
 *     a block that carries no pitch (<= 0) DERIVES it from the emitted
 *     sampleRate — the rateLaw's own inverse
 *     dv->pitch = (sr*0x1000 + 22050) / 44100, integer division
 *     (:1850-1852) — BEFORE the fire cap; the PCM cache keys the DERIVED
 *     pitch (bgm_pcm_cache(dv->vag, dv->pitch, ...), :1860-1861, the
 *     (vag,pitch) match :599-602), i.e. the UNCAPPED parse-time pitch —
 *     the cap is the FIRE's, after the parse.
 *
 * THIS GATE (no corpus GLBs, no rip): extracts the shipped
 * sh1xBgmVoicePv + sh1xJi from the real page text and evals them (the
 * cc7/bedgain/mag pattern — a small ctx/b64 shim stands in for the
 * WebAudio dependencies the rate law never touches), then asserts the
 * rate law for every input class, the drop classes, and the cache-key
 * law.
 *
 * usage: node camtrack_bgm_rate_gate.mjs [camtrack.html]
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

console.log('='.repeat(72));
console.log('W209 CAMTRACK BGM RATE GATE (the pitch register vs the emitted sampleRate)');
console.log('='.repeat(72));

/* ---- 1. the structural leg ------------------------------------------- */
check(/let pitch = sh1xJi\(v, 'pitch', 0\);/.test(html) &&
  /let sr = sh1xJi\(v, 'sampleRate', 0\);/.test(html),
  'the parse reads dv->pitch (sh1_bgm.c:1805) + sr (sh1_bgm.c:1821) through the jint mirror');
check(/sr = Math\.floor\(\(44100 \* pitch \+ 0x800\) \/ 4096\) \| 0;/.test(html),
  'the sr fallback (44100*pitch+0x800)>>12 (sh1_bgm.c:1822-1824 — Math.floor the shift, |0 the (int) wrap)');
check(/if \(sr <= 0\) return null;/.test(html),
  'the payload-less drop when the fallback still reads <= 0 (sh1_bgm.c:1825-1842, the cacheIdx=-1 class)');
check(/if \(pitch <= 0\)\s*\n\s*pitch = Math\.floor\(\(sr \* 0x1000 \+ 22050\) \/ 44100\);/.test(html),
  'the inverse derivation (sr*0x1000+22050)/44100 applies ONLY when pitch <= 0 (sh1_bgm.c:1850-1852)');
{
  const iKey = html.indexOf("const key = vag + '|' + pitch;");
  const iCap = html.indexOf('if (pitch > 0x3FFF) pitch = 0x3FFF;');
  const iRate = html.indexOf('const rate = 44100 * pitch / 4096;');
  check(iKey >= 0 && iCap > iKey && iRate > iCap,
    'the cache keys the DERIVED pitch BEFORE the fire cap, then the rate law (bgm_pcm_cache :1860-1861 keys the pre-cap dv->pitch; the cap is the FIRE\'s :739-740)');
}
check(/if \(pitch > 0x3FFF\) pitch = 0x3FFF;/.test(html) &&
  /const rate = 44100 \* pitch \/ 4096;/.test(html),
  'the fire cap min(pitch, 0x3FFF) + the counter-walk rate 44100*pitch/4096 (sh1_bgm.c:739-740 + :1560/:1601 at the 44100 device rate :387-391)');
check(!html.includes('SPU_RATE_CAP') &&
  !/rate > SPU_RATE_CAP/.test(html),
  'the OLD law — the emitted sampleRate capped and fed to WebAudio — is GONE (the emitted sampleRate never plays)');
check((html.match(/src\.playbackRate\.value = pv\.rate \/ 44100;/g) || []).length >= 2 &&
  /src\.playbackRate\.value = l\.pv\.rate \/ 44100;/.test(html),
  'the key-on/resume sites feed pv.rate/44100 to WebAudio (the 44100-nominal buffer * the rate law)');

/* ---- 2. extract + eval the shipped voice-payload resolution ---------- */
const FN = ['sh1xBgmVoicePv', 'sh1xJi'];
let src = '';
for (const n of FN) {
  const t = extractFunction(n);
  if (!t) { console.log(`  **FAIL function ${n} not found`); process.exit(1); }
  src += t + '\n';
}
/* the eval shim: sh1xBgmVoicePv's outer dependencies the rate law never
 * touches — the b64/decode pair (skipped: the VAG is pre-decoded in the
 * vagPcm map, mirroring a warmed data.vagPcm) and the WebAudio ctx (a
 * buffer stub; the AudioBuffer CONTENT is pitch-independent — the decode
 * is per-vag, the pitch only sets playbackRate).                        */
const stateSrc = `
const sh1xAudioB64Bytes = () => '';
const sh1xBgmDecodeVag = () => null;
const sh1xAudio = { ctx: { createBuffer: (ch, frames, rate) => ({
  frames, _d: new Float32Array(frames),
  getChannelData() { return this._d; } }) } };
`;
const api = new Function(stateSrc + src +
  '\nreturn { sh1xBgmVoicePv, sh1xJi };')();
ok(`the shipped voice-payload rate law extracted (${FN.length} functions + the ctx shim)`);

/* the fixture: one pre-decoded VAG (the decode path is not under test),
 * a fresh bufCache per call so the cache-key legs see their own keys    */
const VAG = 7;
const dec = { pcm: new Int16Array(56).fill(0x1234), frames: 56,
              loopStart: 0, loopEnd: 56, sustain: false };
const mkData = () => ({ vagPcm: new Map([[VAG, dec]]), bufCache: new Map() });
const voice = (o) => Object.assign({ vag: VAG, toneVol: 127 }, o);
const ev = { vel: 127 };
const rate = (o) => { const pv = api.sh1xBgmVoicePv(mkData(), ev, voice(o)); return pv ? pv.rate : null; };

/* ---- 3. the rate battery --------------------------------------------- */
{
  check(rate({ pitch: 0x1000 }) === 44100,
    'pitch 0x1000 -> rate EXACTLY 44100 (44100*0x1000/4096 — ctr += 4096, one sample frame per output frame)');
  check(rate({ pitch: 0x0E00 }) === 38587.5,
    'pitch 0x0E00, sampleRate ABSENT -> the exact fractional 38587.5 (the fallback sr 38588 is provenance, never played)');
  check(rate({ pitch: 0x0E00, sampleRate: 38588 }) === 38587.5,
    'the real ripper pair (pitch 0x0E00 + the +0x800-rounded emitted 38588, kdt_bgm.py:1037) -> 38587.5 EXACT (the ~0.5 Hz bias never plays)');
  check(rate({ pitch: 0x1000, sampleRate: 44101 }) === 44100,
    'a mid-range INCONSISTENT emitted sampleRate (44101) loses to the pitch register — the C plays v->pitch, dv->rate never reads for playback (:1843)');
  check(rate({ pitch: 0x2000, sampleRate: 200000 }) === 88200,
    'the HOSTILE class: sampleRate 200000 with pitch 0x2000 -> 88200 (44100*0x2000/4096) — NOT the cap (the old law played the 176389.23 cap here)');
  const capExact = 44100 * 0x3FFF / 4096;
  check(rate({ pitch: 0x5000 }) === capExact && capExact === 176389.2333984375,
    'pitch 0x5000 > 0x3FFF -> the EXACT cap 44100*0x3FFF/4096 = 176389.2333984375 (the fire cap, sh1_bgm.c:739-740)');
  check(rate({ pitch: 0x5000, sampleRate: 500000 }) === capExact,
    'the cap applies to the PITCH REGISTER on every path (a hostile 500000 emitted rate changes nothing)');
  check(rate({ sampleRate: 44100 }) === 44100,
    'pitch ABSENT, sampleRate 44100 -> the inverse-derived pitch 4096 (=(44100*0x1000+22050)/44100) -> 44100');
  check(rate({ sampleRate: 38588 }) === 38587.5,
    'pitch ABSENT, the emitted 38588 -> derived 3584 (=(38588*0x1000+22050)/44100) -> 38587.5 (the emission\'s own inverse, sh1_bgm.c:1850-1852)');
  check(rate({ sampleRate: 200000 }) === capExact,
    'pitch ABSENT, sampleRate 200000 -> derived 18576 (> 0x3FFF) -> the cap 176389.2333984375 — the cap applies AFTER the inverse derivation (the C parses :1850-1852, caps at the FIRE :739-740)');
  check(rate({ pitch: 0x0E00, sampleRate: '44100' }) === 38587.5,
    'the numeric-STRING sampleRate \'44100\' takes the jint default 0 (JV_NUM strict, sh1_json.c:390-392) -> the pitch-derived fallback -> 38587.5 (the string NEVER plays)');
  check(rate({ pitch: 2147483647 }) === capExact,
    'the V48 wrap class: pitch 2147483647 -> the fallback wraps POSITIVE in int32 on both twins (no drop) -> the fire cap');
  const pv = api.sh1xBgmVoicePv(mkData(), ev, voice({ pitch: 0x1000 }));
  check(pv && pv.buf && pv.dec === dec && pv.rate === 44100 &&
    Math.abs(pv.gain - (127 / 127) * (127 / 127) / 32) < 1e-15,
    'the pv shape is intact: {buf, dec, rate, gain} — the gain law (vel/127 * toneVol/127 / 32) unchanged');
}

/* ---- 4. the drop battery --------------------------------------------- */
{
  check(rate({}) === null,
    'NEITHER field present -> the defaults 0/0 -> the fallback (0+0x800)>>12 = 0 -> the payload-less DROP (sh1_bgm.c:1825-1842)');
  check(rate({ pitch: -1 }) === null,
    'a NEGATIVE pitch with no sampleRate -> the fallback floors negative -> the drop');
  check(rate({ sampleRate: -5 }) === null,
    'a NEGATIVE sampleRate -> the fallback from pitch 0 = 0 -> the drop (raw negatives never pass)');
  check(rate({ pitch: 200000000 }) === null,
    'the V48 C-F1 int32-wrap class: pitch 200000000 -> (44100*pitch+0x800)>>12 = 2153320313 >= 2^31 wraps NEGATIVE on both twins -> the drop');
  check(rate({ sampleRate: '44100' }) === null,
    'pitch absent + the numeric-STRING sampleRate -> the jint default 0 -> the fallback 0 -> the drop (JV_NUM strictness)');
}

/* ---- 5. the buffer-cache key battery -------------------------------- */
{
  let d = mkData();
  api.sh1xBgmVoicePv(d, ev, voice({ sampleRate: 44100 }));
  check(d.bufCache.size === 1 && d.bufCache.has(VAG + '|4096'),
    'the cache keys the DERIVED pitch: sampleRate 44100 -> key "7|4096" (bgm_pcm_cache keys dv->pitch AFTER the derivation, sh1_bgm.c:1860-1861)');
  d = mkData();
  api.sh1xBgmVoicePv(d, ev, voice({ sampleRate: 200000 }));
  check(d.bufCache.size === 1 && d.bufCache.has(VAG + '|18576'),
    'the derived UNCAPPED pitch keys the cache: sampleRate 200000 -> derived 18576 -> key "7|18576" (the cap is the fire\'s, never the key\'s)');
  d = mkData();
  api.sh1xBgmVoicePv(d, ev, voice({ pitch: 0x5000 }));
  check(d.bufCache.size === 1 && d.bufCache.has(VAG + '|20480'),
    'a pitch above the cap keys its RAW value: 0x5000 -> key "7|20480" (the C\'s bgm_pcm_cache keys the pre-cap dv->pitch, :1860 vs :739-740)');
  d = mkData();
  api.sh1xBgmVoicePv(d, ev, voice({ pitch: 0x2000, sampleRate: 200000 }));
  api.sh1xBgmVoicePv(d, ev, voice({ pitch: 0x2000 }));
  check(d.bufCache.size === 1 && d.bufCache.has(VAG + '|8192'),
    'the pitch-present class keys the raw pitch (0x2000 -> "7|8192") — the hostile sampleRate never splits the entry');
  d = mkData();
  api.sh1xBgmVoicePv(d, ev, voice({ pitch: 0x1000 }));
  api.sh1xBgmVoicePv(d, ev, voice({ sampleRate: 44100 }));
  check(d.bufCache.size === 1,
    'the pitch-present and pitch-derived paths share ONE entry ("7|4096" from both) — the C\'s (vag, pitch) cache dedupe, sh1_bgm.c:599-602');
}

console.log(`== bgm-rate gate: ${PASS} pass, ${FAIL} fail ==`);
process.exit(FAIL ? 1 : 0);
