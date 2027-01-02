#!/usr/bin/env node
/* camtrack_xa_stopfade_harness.mjs — W153-B: the XA stop-fade law harness
 * (the four-state machine's fade math, sd_call.c:1088-1142).
 *
 * THE LAW (decomp sd_call.c:1088-1142, read live; the C twin src/sh1_audio.c
 * on audit/w153-xa-stop-machine, PR #734 — the walk sh1_audio_dialogue_xa_
 * clock :6422-6589, the arm sh1_audio_dialogue_xa_stop :6326-6375, the
 * Cleanup xa_stop_machine_complete :6035-6054 — the CURRENT anchors; the
 * old :4546/:4497/:4350 cites predate the W207/W222 waves that grew
 * sh1_audio.c ~1900 lines): the engine's SD_Call(19) stop is a PER-TICK
 * FADE, not an immediate cut —
 * Sd_XaAudioStopTaskAdd (:1081-1085) arms pool task 2 and Sd_XaAudioStop
 * walks ONE STATE PER 30 Hz TASK UPDATE (the pool runs one task per
 * MainLoop iteration):
 *   FadeOut  — Sd_XaVolumeSet(volumeXa, volumeXa); volumeXa -= 24;
 *              volumeXaToSet = volumeXa; if (volumeXa < 2) -> Mute
 *              (:1094-1103)
 *   Mute     — volumeXa = volumeXaToSet = Q7(0); Sd_XaVolumeSet(0,0);
 *              SdSetSerialAttr(0,0,0) -> PauseDisc (:1105-1113 — the CD
 *              input's hard silence: the line ENDS)
 *   PauseDisc — the CdlPause attempt (:1115-1123 — the port's documented
 *              synchronous collapse: no CD, the pause succeeds first try)
 *   Cleanup  — isXaStopping = false; xaAudioIdx = 0; xaStopState =
 *              FadeOut; if (bgmFadeSpeed == 0) volumeBgm = 40 (:1125-1137)
 * The fade's serial domain is the fired line's own serial volume (the W117
 * Q7_MULT(volXa, 127) register this file's sh1xXaVolumeGain carries): the
 * default line's chain 83 -> 59 -> 35 -> 11 -> the Mute's 0 (the engine's
 * raw-domain 84 -> 60 -> 36 -> 12 projecting through Q7_MULT(x,127) to
 * the SAME chain within 1 LSB — the W117 equivalence class).
 *
 * This harness extracts the SHIPPED sh1xXaStopLadder (+ sh1xXaVolumeGain,
 * the W145 #683 volserial harness's own pattern) from the real page text
 * and EVALs them (no corpus GLBs, no browser — the camtrack_xa_volserial_
 * harness.mjs extractFunction law), then:
 *   A. the named-value battery (every switch branch's serial chain);
 *   B. the invariants (the first write unconditional, every later write
 *      >= 2, the -24 steps, the Mute's 0);
 *   C. the INDEPENDENT register-walk simulation (the engine's verbatim
 *      stepping) vs the closed form — deep-equal over the whole 0..127
 *      serial domain;
 *   D. the machine's full state walk (the sequencing proof: the per-tick
 *      applied gains, the Mute's end tick, the Cleanup's completion tick
 *      = PauseDisc + Cleanup);
 *   E. the raw-domain projection differential (the engine's raw volumeXa
 *      walk projected through Q7_MULT — the 50-line's ONE documented
 *      sub-2 tail tick);
 *   F. the shipped-form structural probes (the arm, the fire's pre-stop =
 *      the W235 supersede, the Mute's end, the Cleanup's gen-guarded duck
 *      restore, the K_X/room-switch immediate ends kept, the rAF tick,
 *      the stopFade observable).
 *
 * usage: node camtrack_xa_stopfade_harness.mjs [camtrack.html]
 *   (default ../../tools/camtrack.html; run it against a pristine-main
 *    checkout to see the CONTROL — the extraction fails: no machine)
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
const eqArr = (a, b) => JSON.stringify(a) === JSON.stringify(b);

/* extract the SHIPPED function (the volserial harness's extractFunction law) */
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

/* ---- A/C/D: the shipped fade math --------------------------------------- */
const ladderText = extractFunction('sh1xXaStopLadder');
check(!!ladderText, 'sh1xXaStopLadder extracted from camtrack.html (the W153-B machine)');
if (!ladderText) { console.log(`== stopfade harness: ${PASS} pass, ${FAIL} fail ==`); process.exit(1); }
/* the machine's own constants must ride the page (sd_call.c:1096/:1099) */
check(/SH1X_XA_STOP_FADE_STEP\s*=\s*24\s*;/.test(html), 'the fade step constant is 24 (volumeXa -= 24, sd_call.c:1096)');
check(/SH1X_XA_STOP_FADE_MIN\s*=\s*2\s*;/.test(html), 'the Mute threshold constant is 2 (if (volumeXa < 2), sd_call.c:1099)');
const LADDER = new Function(
  'const SH1X_XA_STOP_FADE_STEP = 24; const SH1X_XA_STOP_FADE_MIN = 2;\n' +
  ladderText + '\nreturn sh1xXaStopLadder;')();

/* ---- the named battery: every switch branch's serial chain --------------- */
const NAMED = [
  [83, [83, 59, 35, 11, 0], 'the default line (84 -> serial 83)'],
  [82, [82, 58, 34, 10, 0], 'the 53-family line (83 -> serial 82)'],
  [49, [49, 25, 0], 'the 723/725 line (50 -> serial 49)'],
  [39, [39, 15, 0], 'the 724 line (40 -> serial 39)'],
  [50, [50, 26, 2, 0], 'the raw 50 edge (2 >= 2: one more write)'],
  [26, [26, 2, 0], 'the 26 -> 2 -> Mute chain'],
  [2, [2, 0], 'the threshold value itself (2 >= 2: written, then Mute)'],
  [1, [1, 0], 'the sub-2 edge (the FIRST write is unconditional)'],
  [0, [0, 0], 'the degenerate zero volume']
];
for (const [v, want, note] of NAMED) {
  check(eqArr(LADDER(v), want), `ladder(${v}) = [${want.join(', ')}] — ${note}`);
}

/* ---- B: the invariants over the whole 0..127 serial domain -------------- */
let invOK = true;
for (let v = 0; v <= 127; v++) {
  const L = LADDER(v);
  if (L.length < 2 || L[0] !== v || L[L.length - 1] !== 0) { invOK = false; bad(`ladder(${v}) shape`); break; }
  for (let i = 1; i < L.length - 1; i++) {
    if (L[i] < 2 || L[i] !== L[i - 1] - 24) { invOK = false; bad(`ladder(${v}) step/body ${i}`); break; }
  }
  if (!invOK) break;
  const last = L[L.length - 2];   /* the last FadeOut write */
  if (!(last < 2 || last - 24 < 2)) { invOK = false; bad(`ladder(${v}) Mute transition`); }
}
check(invOK, 'the invariants hold over 0..127 (first write unconditional, bodies >= 2 and -24-stepped, the Mute transition, the final 0)');

/* ---- C: the independent register-walk simulation (the engine's verbatim
 * stepping, sd_call.c:1094-1103) vs the shipped closed form ---------------- */
function walkWrites(vol0) {
  const writes = [];
  let vol = Math.round(vol0);
  let mute = false;
  while (!mute) {
    writes.push(vol);        /* Sd_XaVolumeSet(volumeXa, volumeXa) */
    vol -= 24;              /* volumeXa -= 24                      */
    if (vol < 2) mute = true;  /* :1099 -> the Mute                */
  }
  writes.push(0);            /* the Mute's Q7(0) write, :1106-1109  */
  return writes;
}
let walkOK = true;
for (let v = 0; v <= 127; v++) {
  if (!eqArr(walkWrites(v), LADDER(v))) { walkOK = false; bad(`walk vs ladder at ${v}`); break; }
}
check(walkOK, 'the closed form == the register walk over 0..127 (128 volumes, deep-equal)');

/* ---- D: the machine's full state walk (the sequencing proof — the C twin's
 * sh1_audio_dialogue_xa_clock form: one state per 30 Hz tick) -------------- */
function machineWalk(vol0) {
  const gains = [];
  let vol = Math.round(vol0), state = 0;
  let stopsAt = -1, completesAt = -1;
  for (let t = 0; t < 64 && completesAt < 0; t++) {
    if (state === 0) {        /* XaStopState_FadeOut                   */
      gains.push(vol / 128);  /* Sd_XaVolumeSet(volumeXa, volumeXa)    */
      vol -= 24;
      if (vol < 2) state = 1;
    } else if (state === 1) { /* XaStopState_Mute                      */
      vol = 0; gains.push(0);            /* Sd_XaVolumeSet(0,0)        */
      stopsAt = t;                       /* SdSetSerialAttr: the END   */
      state = 2;
    } else if (state === 2) { /* XaStopState_PauseDisc (the collapse)  */
      state = 3;
    } else {                  /* XaStopState_Cleanup                   */
      completesAt = t;
    }
  }
  return { gains, stopsAt, completesAt };
}
let seqOK = true;
for (const [v] of NAMED) {
  const w = machineWalk(v), L = LADDER(v);
  const wantGains = L.map(x => x / 128);
  if (!eqArr(w.gains, wantGains)) { seqOK = false; bad(`machine gains at ${v}`); break; }
  if (w.stopsAt !== L.length - 1 || w.completesAt !== L.length + 1) { seqOK = false; bad(`machine ticks at ${v}`); break; }
}
check(seqOK, 'the 4-state sequencing: the applied gains == the ladder, the line ends at the Mute tick (len-1), the machine completes at len+1 (PauseDisc + Cleanup)');
check(eqArr(machineWalk(83).gains, [83 / 128, 59 / 128, 35 / 128, 11 / 128, 0]),
  'the default line: 0.6484375 -> 0.4609375 -> 0.2734375 -> 0.0859375 -> 0 across 5 ticks (~0.17 s)');
check(machineWalk(83).completesAt === 6, 'the default line: the Cleanup lands at tick 6 (7 ticks = ~0.23 s, the C twin\'s own walk length)');

/* ---- E: the raw-domain projection differential (the W117 equivalence
 * class the C twin documents — the serial ladder vs the engine's raw
 * volumeXa walk projected through Q7_MULT(x,127)) ------------------------- */
function rawWalkSerial(volXa) {
  const writes = [];
  let vol = Math.round(volXa);
  let mute = false;
  while (!mute) {
    writes.push((vol * 127) >> 7);  /* the serial projection of the write */
    vol -= 24;
    if (vol < 2) mute = true;      /* the RAW-domain threshold            */
  }
  writes.push(0);
  return writes;
}
check(eqArr(rawWalkSerial(84), [83, 59, 35, 11, 0]), 'raw 84 -> 60 -> 36 -> 12 projects to the serial 83 -> 59 -> 35 -> 11 chain (the default line, within 1 LSB)');
check(eqArr(rawWalkSerial(83), [82, 58, 34, 10, 0]), 'raw 83 (the 53-family) projects to the serial 82 -> 58 -> 34 -> 10 chain');
check(eqArr(rawWalkSerial(40), [39, 15, 0]), 'raw 40 -> 16 projects to the serial 39 -> 15 chain (the 724 line)');
const RAW50 = rawWalkSerial(50), L49 = LADDER(49);
check(eqArr(RAW50.slice(0, 2), L49.slice(0, 2)) && RAW50[RAW50.length - 1] === 0 &&
  RAW50.length === L49.length + 1 && RAW50[2] === 1,
  'raw 50 -> 26 -> 2 projects to [49, 25, 1, 0]: the raw threshold buys ONE sub-2 serial tail tick (1/128 — inaudible; the C twin gate-C\'s own documented rule)');
check(eqArr(rawWalkSerial(84), LADDER(83)) && eqArr(rawWalkSerial(83), LADDER(82)) && eqArr(rawWalkSerial(40), LADDER(39)),
  'the raw-domain projection IS the serial ladder for the 84/83/40 lines (the W117 equivalence class, byte-for-byte)');

/* ---- the compose: the arm's domain is the W117 register (the fired line's
 * own serial volume) -------------------------------------------------------- */
const gainText = extractFunction('sh1xXaVolumeGain');
check(!!gainText, 'sh1xXaVolumeGain extracted (the W145 #683 volserial law — the arm\'s domain source)');
if (gainText) {
  const GAIN = new Function(gainText + '\nreturn sh1xXaVolumeGain;')();
  check(eqArr(LADDER(Math.round(GAIN(4662) * 128)), [83, 59, 35, 11, 0]),
    'BLISA sfxId 4662 (the default branch, gain 83/128) arms at vol 83 — the machine fades the fired line\'s own register');
  check(eqArr(LADDER(Math.round(GAIN(4149) * 128)), [82, 58, 34, 10, 0]),
    'HERO sfxId 4149 (the 53-family, gain 82/128) arms at vol 82');
  check(eqArr(LADDER(Math.round(GAIN(723) * 128)), [49, 25, 0]),
    'sfxId 723 (gain 49/128) arms at vol 49');
  check(eqArr(LADDER(Math.round(GAIN(724) * 128)), [39, 15, 0]),
    'sfxId 724 (gain 39/128) arms at vol 39');
}

/* ---- F: the shipped-form structural probes (the machine's law in the
 * page — the C twin's gate-B style) ---------------------------------------- */
const fnArm = extractFunction('sh1xVoicesStopArm');
const fnStop = extractFunction('sh1xVoicesStop');
const fnPlayRow = extractFunction('sh1xVoicesPlayRow');
const fnTick = extractFunction('sh1xVoicesTick');
const fnComplete = extractFunction('sh1xXaStopComplete');
const fnFreeze = extractFunction('sh1xVoicesFreeze');
const fnSetRoom = extractFunction('sh1xVoicesSetRoom');
const fnStart = extractFunction('sh1xVoicesStart');
const fnState = extractFunction('sh1xVoicesState');
check(!!fnArm && !!fnStop && !!fnPlayRow && !!fnTick && !!fnComplete && !!fnFreeze && !!fnSetRoom && !!fnStart && !!fnState,
  'the machine\'s nine functions ship (arm/stop/playRow/tick/complete/freeze/setRoom/start/state)');
if (fnStop && fnPlayRow && fnTick && fnComplete) {
  check(fnStop.includes('sh1xVoicesStopArm();') && !fnStop.includes('sh1xVoicesStopLive();'),
    'THE STOP ARMS the machine (sh1xVoicesStop: the arm, NOT the immediate live stop — the W122 immediate form is gone from SD_Call(19))');
  check(fnPlayRow.includes('sh1xVoicesStopSupersede();') && !fnPlayRow.includes('sh1xVoicesStopLive();'),
    'THE FIRE\'s PRE-STOP IS THE W222 SUPERSEDE (sh1xVoicesPlayRow: the in-flight machine completes + a FRESH ladder from the standing register — xa_stop_supersede sh1_audio.c:6097-6130; never the immediate live stop)');
  check(fnTick.includes('m.vol -= SH1X_XA_STOP_FADE_STEP') && fnTick.includes('m.volToSet = m.vol') &&
    fnTick.includes('m.vol < SH1X_XA_STOP_FADE_MIN'),
    'the walk steps the register verbatim (volumeXa -= 24; volumeXaToSet = volumeXa; < 2 -> Mute, sd_call.c:1094-1103)');
  check(fnTick.includes('gain.value = m.vol / 128') && fnTick.includes('gain.value = 0') && fnTick.includes('m.line.src.stop();'),
    'the audible law: the gain writes land on the GainNode and the Mute ENDS the line (SdSetSerialAttr(0,0,0), sd_call.c:1105-1113)');
  check(fnTick.includes('SH1X_XA_STOP_PAUSE_DISC') && fnTick.includes('sh1xXaStopComplete();'),
    'the PauseDisc + Cleanup states walk (the synchronous collapse, sd_call.c:1115-1137)');
  check(fnComplete.includes('sh1xBgmXaDuck(0);') && fnComplete.includes('m.gen === sh1xVoices.gen'),
    'the Cleanup restores the duck under the generation guard (sd_call.c:1130-1133 via the W149 route; a newer fire\'s duck survives)');
  check(fnStart.includes('gn.gain.value = v.gain;') && !fnStart.includes('sh1xVoices.gen++;') &&
    fnPlayRow.includes('sh1xVoices.gen++;'),
    'the Initialize gain write stays at the key-on primitive (sd_call.c:900-901 — a faded gain never bleeds into a re-keyed line) + the generation bump moved to the FIRE (the C\'s g_dlgStreamGen++ at sh1_audio.c:6307 — the machine\'s Cleanup guard keys on it; the K_X resume carries its own pair)');
  const fnFrame = extractFunction('frame');
  check(!!fnFrame && fnFrame.includes('sh1xBgmTick();') && fnFrame.includes('sh1xVoicesTick();') &&
    fnFrame.includes('W153-B'),
    'the rAF frame loop calls the walk beside sh1xBgmTick (the W149 volAccum 30 Hz accumulator form)');
  check(fnFreeze.includes('sh1xVoicesStopLive();') && fnFreeze.includes('sh1xXaStop.line'),
    'the K_X freeze keeps the immediate end + stops the machine\'s line (the output-gate law — the walk continues, inaudible)');
  check(fnSetRoom.includes('sh1xVoicesStopLive();') && fnSetRoom.includes('sh1xXaStopEnd();'),
    'the room switch keeps the immediate end + the pool reset clears the machine (the C twin\'s cs_pool_reset)');
  check(fnState.includes('stopFade:') && fnState.includes('ladder:'),
    'voicesState() carries the stopFade observable (state/vol/ladder — the law-proof surface)');
  check(html.includes('sd_call.c:1088-1142') && html.includes('Sd_XaAudioStopTaskAdd'),
    'the machine\'s block cites the decomp law (sd_call.c:1088-1142 + the task-add)');
}

console.log(`== stopfade harness: ${PASS} pass, ${FAIL} fail ==`);
process.exit(FAIL ? 1 : 0);
