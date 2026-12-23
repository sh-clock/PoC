#!/usr/bin/env node
/* camtrack_xa_volserial_harness.mjs — W145-4 #1: the XA volume-law
 * volSerial harness (the W117 SECOND Q7 multiplication carry).
 *
 * THE LAW (the merge-reviewed C twin, src/sh1_audio.c:3604-3626 — read
 * verbatim at the branch's verification): Sd_XaAudioPlayTaskAdd's
 * XaLoadState_Initialize switch sets volXa (723/725 -> 50, 724 -> 40,
 * the 53/56/596..606 family -> Sd_SeVolumeGet(84) = (84*127)>>7 = 83,
 * default 84), THEN the W117 SECOND Q7 multiplication runs —
 * Sd_XaVolumeSet(vol,vol) (decomp sd_call.c:901) ->
 * SdSetSerialVol(0, Q7_MULT(vol, globalVolumeXa), ...) (sd_call.c:1170-
 * 1172) with the boot default globalVolumeXa = Q7(1.0f)-1 = 127
 * (sd_call.c:317): int volSerial = (volXa * 127) >> 7; gain = volSerial /
 * 128. The pre-fix JS twin stopped at the FIRST multiplication and
 * returned volXa/128 — every line 1-2 LSB/128 hot:
 *   default 84 -> JS 0.65625 vs C 83/128 = 0.6484375
 *   53-family 83 -> JS 0.6484375 vs C 82/128 = 0.640625
 *   723/725  50 -> JS 0.390625 vs C 49/128 = 0.3828125
 *   724      40 -> JS 0.3125    vs C 39/128 = 0.3046875
 *
 * This harness extracts the SHIPPED sh1xXaVolumeGain from the real page
 * text and EVALs it (not a re-implementation — the w130_texwin gate
 * pattern), so the proof holds with NO corpus GLBs (the chara_voices
 * gate that encodes the same law needs glbs_chara, absent in this
 * sandbox).
 *
 * usage: node camtrack_xa_volserial_harness.mjs [camtrack.html]
 *   (default ../../tools/camtrack.html; run it against a pristine-main
 *    checkout to see the CONTROL — the old first-mult-only outputs)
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

/* extract the SHIPPED function (the w130 gate's extractFunction law) */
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
const fnText = extractFunction('sh1xXaVolumeGain');
check(!!fnText, 'sh1xXaVolumeGain extracted from camtrack.html');
if (!fnText) { console.log(`== volserial harness: ${PASS} pass, ${FAIL} fail ==`); process.exit(1); }
const sh1xXaVolumeGain = new Function(fnText + '\nreturn sh1xXaVolumeGain;')();

/* the C's law, sh1_audio.c:3604-3626: the switch, then the SECOND mult */
function cLaw(sfxId) {
  const xaIdx = sfxId & 0xFFF;
  let volXa = 84;
  switch (xaIdx) {
    case 723: case 725: volXa = 50; break;
    case 724: volXa = 40; break;
    case 53: case 56: case 596: case 597: case 598: case 600:
    case 602: case 612: case 614: case 620: case 657: case 606:
      volXa = (84 * 127) >> 7; break;         /* Sd_SeVolumeGet(84) = 83 */
    default: break;
  }
  const volSerial = (volXa * 127) >> 7;        /* the W117 second mult    */
  return volSerial / 128;
}

/* the battery: every switch branch + the corpus's own sfxIds */
const FAMILY = [53, 56, 596, 597, 598, 600, 602, 612, 614, 620, 657, 606];
const battery = [
  ...[723, 725, 724], ...FAMILY,
  986, 988,               /* BLISA 4662/4664 & 0xFFF — the default branch */
  4149 & 0xFFF,           /* the HERO 53-family row                        */
  0, 1, 999, 4096 + 723  /* default edges + the & 0xFFF table-index fold  */
];
let allMatch = true;
for (const sfx of battery) {
  const js = sh1xXaVolumeGain(sfx), c = cLaw(sfx);
  if (js !== c) { allMatch = false; bad(`sfxId ${sfx}: JS ${js} != C ${c} (sh1_audio.c:3604-3626)`); }
}
check(allMatch, `every branch matches the C's volSerial law (${battery.length} sfxIds)`);

/* the explicit named values (the audit's table — also proves the old
 * first-mult-only outputs are GONE on this branch)                            */
check(sh1xXaVolumeGain(4662) === 83 / 128 && sh1xXaVolumeGain(4662) === 0.6484375,
  'default 84 -> serial 83/128 = 0.6484375 (was the hot 84/128 = 0.65625)');
check(sh1xXaVolumeGain(4662) !== 0.65625, 'the pre-fix default gain 84/128 = 0.65625 is GONE');
let famOK = true;
for (const sfx of FAMILY) {
  if (sh1xXaVolumeGain(sfx) !== 82 / 128) { famOK = false; bad(`sfxId ${sfx}: 53-family not 82/128`); break; }
}
if (famOK) ok(`the 53-family (${FAMILY.length} xaIdxs) -> serial 82/128 = 0.640625 (was 83/128 = 0.6484375)`);
check(sh1xXaVolumeGain(723) === 49 / 128 && sh1xXaVolumeGain(725) === 49 / 128,
  '723/725 50 -> serial 49/128 = 0.3828125 (was 50/128 = 0.390625)');
check(sh1xXaVolumeGain(724) === 39 / 128,
  '724 40 -> serial 39/128 = 0.3046875 (was 40/128 = 0.3125)');

console.log(`== volserial harness: ${PASS} pass, ${FAIL} fail ==`);
process.exit(FAIL ? 1 : 0);
