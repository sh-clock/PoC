#!/usr/bin/env node
/* camtrack_fire_staging_gate.mjs — W235: the fire-path STAGING law gate
 * (the #1211-named divergence, retired: the C twin's EnableAudio law ported
 * onto the JS player's 30 Hz clock — the audible key-on lands at
 * fire + S + 8 ticks, NEVER at fire+0).
 *
 * THE LAW (the C twin src/sh1_audio.c — the port of record; decomp
 * sd_call.c): the engine's Sd_XaAudioPlayTaskAdd queues the STOP task
 * BEFORE the play task (Sd_TaskPoolAdd(2) then (1), sd_call.c:838-842),
 * so a fire's own timeline is: the stop walk (S ticks — the machine's
 * own four-state walk, one state per 30 Hz tick; S = xa_stop_walk_ticks
 * of the OLD standing serial register, sh1_audio.c:572-576, the arm
 * :6251-6259 reading it BEFORE the Initialize write :6267-6269), THEN
 * the play task's 8-state load walk (:6258), whose LAST state is
 * ENABLEAUDIO — the serial CD-mix opens (SdSetSerialAttr(0, 0, 1),
 * sd_call.c:970) and the STAGED key-on fires (sh1_audio.c:6489-6516 —
 * the W207-XAANCHOR law; the fire itself only stages :6299). The
 * fire-path supersede (xa_stop_supersede, sh1_audio.c:6097-6130)
 * completes an in-flight machine NOW and arms a FRESH fade from the OLD
 * standing register (the ladder restarts 83 -> 59 -> 35 -> 11 -> 0, it
 * never resumes mid-fade); the W207 stage kill (:6129) and the
 * SD_Call(19) load-walk cancel (:6341-6345) mean a superseded/cancelled
 * staged line NEVER becomes audible. The standing register boots at 84
 * (SD_InitStruct sd_call.c:374 — the W197-XABOOT law: the first fire's
 * S is 7).
 *
 * This gate extracts the SHIPPED staging surface from the real page text
 * (the camtrack_xa_stopfade_harness.mjs extractFunction law, extended
 * with a comment/string-aware statement scanner — the machine object's
 * field comments carry braces) and EVALs the whole cluster with the
 * WebAudio surface stubbed (a fake ctx whose controllable currentTime
 * drives the 30 Hz accumulator — the injected-ctx pattern), then:
 *   A. the closed-form leg: sh1xXaStopWalkTicks(84)=7, (83)=7, (0)=4,
 *      (1)=4, (12)=4, (36)=5 + the machine/ladder lockstep over the
 *      whole 0..127 domain (the machine's own walk duration IS S);
 *   B. the staging leg: a fire makes NO key-on at fire+0 (the staged
 *      record: live populated, staged flag, src null) -> still staged
 *      at fire+S -> the key-on at fire+S+8 (src live, the law gain,
 *      the ledger flipped);
 *   C. the W222 supersede leg: fire A (audible) -> advance into A's
 *      fade -> fire B -> fire C: the in-flight machine's ladder
 *      RESTARTS from the standing register value (not A's mid-fade
 *      position), A's line keeps fading, C staged;
 *   D. the staged-cancel leg: fire A (staged) -> fire B before A's edge
 *      (A never becomes audible — exactly ONE key-on ever lands) + the
 *      panel-stop cancel (SD_Call(19) during the load walk kills the
 *      stage and the counters);
 *   E. the no-live-line S leg: a fire from a cold boot (no live line —
 *      the C's g_xaStopVoice = -1 class) walks S == 7 (the register 84)
 *      and the EnableAudio edge lands at tick 15 = fire + S + 8.
 *
 * usage: node camtrack_fire_staging_gate.mjs [camtrack.html]
 *   (default ../../tools/camtrack.html; RED on pristine main — the
 *    staging surface does not exist there: the extraction fails)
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

/* ---- the extraction: a comment/string-aware statement scanner ----------
 * (the stopfade harness's extractFunction counts raw braces; the staging
 * cluster's field comments carry braces — e.g. the machine object's line
 * record — so this scanner skips line comments, block comments and string
 * bodies before counting. For a FUNCTION the chunk ends at the closing
 * brace of the body; for a DECLARATION at the first semicolon at depth 0.) */
function scanEnd(start, fnMode) {
  let depth = 0, sawBrace = false;
  for (let j = start; j < html.length; j++) {
    const c = html[j], c2 = html[j + 1];
    if (c === '/' && c2 === '/') { while (j < html.length && html[j] !== '\n') j++; continue; }
    if (c === '/' && c2 === '*') { j += 2; while (j < html.length && !(html[j] === '*' && html[j + 1] === '/')) j++; j++; continue; }
    if (c === '"' || c === "'" || c === '`') {
      const q = c; j++;
      while (j < html.length && html[j] !== q) { if (html[j] === '\\') j++; j++; }
      continue;
    }
    if (c === '{' || c === '(' || c === '[') {
      depth++; if (c === '{') sawBrace = true;
      continue;
    }
    if (c === '}' || c === ')' || c === ']') {
      depth--;
      if (c === '}' && depth === 0 && sawBrace && fnMode) return j + 1;
      continue;
    }
    if (c === ';' && depth === 0 && !fnMode) return j + 1;
  }
  return -1;
}
function extractFunction(name) {
  /* the async modifier precedes the match — keep it (the body's awaits
   * are legal only inside the async form) */
  let i = html.indexOf('async function ' + name + '(');
  if (i < 0) i = html.indexOf('function ' + name + '(');
  if (i < 0) return null;
  const end = scanEnd(i, true);
  return end < 0 ? null : html.slice(i, end);
}
function extractDecl(name) {
  for (const kw of ['const ', 'let ']) {
    const i = html.indexOf(kw + name + ' ');
    if (i < 0) continue;
    const end = scanEnd(i, false);
    if (end < 0) return null;
    return html.slice(i, end);
  }
  return null;
}

/* ---- extract everything up front (the sandbox needs it all) ------------ */
const DECLS = {};
for (const n of ['SH1X_XA_STOP_FADE_OUT', 'SH1X_XA_STOP_MUTE', 'SH1X_XA_STOP_PAUSE_DISC',
  'SH1X_XA_STOP_CLEANUP', 'SH1X_XA_STOP_FADE_STEP', 'SH1X_XA_STOP_FADE_MIN',
  'sh1xVoices', 'sh1xXaStop', 'sh1xXaVol'])
  DECLS[n] = extractDecl(n);
const FNAMES = ['sh1xXaStopLadder', 'sh1xXaStopWalkTicks', 'sh1xVoicesStopSupersede',
  'sh1xVoicesStopArm', 'sh1xXaStopComplete', 'sh1xXaStopEnd', 'sh1xVoicesPlayRow',
  'sh1xVoicesStart', 'sh1xVoicesStopLive', 'sh1xVoicesTick', 'sh1xVoicesEdgeKeyon',
  'sh1xVoicesStop', 'sh1xVoicesPos', 'sh1xVoicesFreeze', 'sh1xVoicesResume',
  'sh1xVoicesSetRoom'];
const FN = {};
for (const n of FNAMES) FN[n] = extractFunction(n);

/* ---- the structural presence checks (RED on main at the first one) ---- */
check(!!FN.sh1xXaStopWalkTicks, 'sh1xXaStopWalkTicks extracted (the C\'s xa_stop_walk_ticks closed form, sh1_audio.c:572-576)');
check(!!FN.sh1xVoicesStopSupersede, 'sh1xVoicesStopSupersede extracted (xa_stop_supersede, sh1_audio.c:6097-6130)');
check(!!FN.sh1xVoicesEdgeKeyon, 'sh1xVoicesEdgeKeyon extracted (the EnableAudio edge key-on, sh1_audio.c:6489-6516)');
check(!!DECLS.sh1xXaVol && /sh1xXaVol\s*=\s*84/.test(DECLS.sh1xXaVol),
  'the standing serial register sh1xXaVol ships (init 84 — SD_InitStruct sd_call.c:374, the W197-XABOOT law)');
check(!!DECLS.sh1xXaStop && /stopTicks/.test(DECLS.sh1xXaStop) && /loadTicks/.test(DECLS.sh1xXaStop),
  'the machine object carries the W166 task-pool countdowns (stopTicks/loadTicks — the C\'s g_xaStopTicks/g_xaLoadTicks)');
let allCluster = true;
for (const n of FNAMES) if (!FN[n]) { bad(`${n} extracted`); allCluster = false; }
for (const n of Object.keys(DECLS)) if (!DECLS[n]) { bad(`the declaration ${n} extracted`); allCluster = false; }
if (allCluster) ok('the whole staging cluster extracts (the fire/start/tick/arm/stop/live/complete/end/ladder/walk-ticks/supersede/edge/pos/freeze/resume/setRoom surface + the statics)');
const canSandbox = allCluster;

/* ---- A: the closed-form leg (no sandbox needed) ----------------------- */
if (FN.sh1xXaStopWalkTicks && FN.sh1xXaStopLadder) {
  const WT = new Function(
    'const SH1X_XA_STOP_FADE_STEP = 24; const SH1X_XA_STOP_FADE_MIN = 2;\n' +
    FN.sh1xXaStopWalkTicks + '\nreturn sh1xXaStopWalkTicks;')();
  check(WT(84) === 7 && WT(83) === 7, 'S(84) = 7 and S(83) = 7 (the boot register + the default line\'s Initialize, sh1_audio.c:572-576)');
  check(WT(0) === 4 && WT(1) === 4, 'S(0) = S(1) = 4 (the W187-B F4 edge: a standing volume already < 2 still spends ONE FadeOut tick + 3)');
  check(WT(12) === 4 && WT(36) === 5, 'S(12) = 4 and S(36) = 5 (the -24 ladder length edge)');
  const LAD = new Function(
    'const SH1X_XA_STOP_FADE_STEP = 24; const SH1X_XA_STOP_FADE_MIN = 2;\n' +
    FN.sh1xXaStopLadder + '\nreturn sh1xXaStopLadder;')();
  let lock = true;
  for (let v = 0; v <= 127; v++) if (LAD(v).length + 2 !== WT(v)) { lock = false; bad(`ladder/walk-ticks lockstep at ${v}`); break; }
  check(lock, 'the machine\'s own walk duration IS S over 0..127 (ladder length + Mute + PauseDisc + Cleanup — the load walk\'s gate)');
} else {
  bad('the closed-form leg: the extraction failed');
}

/* ---- the sandbox: the shipped cluster + the stubbed WebAudio surface -- */
function makeCtx() {
  const srcs = [];
  const ctx = {
    T: 0,
    get currentTime() { return ctx.T; },
    createBufferSource() {
      const s = {
        buffer: null, playbackRate: { value: 1 }, started: 0, when: null, off: null,
        onended: null,
        connect(x) { return x; },
        disconnect() { },
        start(when, off) { s.started++; s.when = when; s.off = off; },
        stop() { }
      };
      srcs.push(s);
      return s;
    },
    createGain() {
      return { gain: { value: 1 }, connect(x) { return x; }, disconnect() { } };
    },
    srcs
  };
  return ctx;
}
function makeRow(idx, sfxId, serialVol) {
  return {
    idx, sfxId, speaker: 'ROW' + idx, gain: serialVol / 128, rate: 44100,
    frames: 44100 * 4, channels: 1, durationSec: 4,
    dataOnly: false, drop: null, buf: null, bufPromise: null, rawDecoded: false
  };
}
/* buildSandbox: eval the SHIPPED texts with the stubs injected as the
 * functions' free-variable bindings (the volserial harness's new Function
 * law). rows: the room's voices rows (the serialVol per the volume law). */
function buildSandbox(rows) {
  const ctx = makeCtx();
  const audio = { ctx, muted: false, master: { connect() { } } };
  const duckLog = [];
  const three = { loaded: new Map([['R.glb', { sh1xCharaVoices: { rows } }]]) };
  const parts = [];
  for (const n of ['SH1X_XA_STOP_FADE_OUT', 'SH1X_XA_STOP_MUTE', 'SH1X_XA_STOP_PAUSE_DISC',
    'SH1X_XA_STOP_CLEANUP', 'SH1X_XA_STOP_FADE_STEP', 'SH1X_XA_STOP_FADE_MIN',
    'sh1xVoices', 'sh1xXaStop', 'sh1xXaVol'])
    parts.push(DECLS[n]);
  for (const n of FNAMES) parts.push(FN[n]);
  parts.push('return { sh1xVoices, sh1xXaStop, register: () => sh1xXaVol,' +
    ' sh1xVoicesPlayRow, sh1xVoicesStart, sh1xVoicesTick, sh1xVoicesStop,' +
    ' sh1xVoicesStopArm, sh1xVoicesStopSupersede, sh1xVoicesSetRoom,' +
    ' sh1xVoicesFreeze, sh1xVoicesPos };');
  const src = parts.join('\n');
  const sandbox = new Function('sh1xAudio', 'sh1xAudioCtx', 'sh1xBgmXaDuck',
    'renderVoicesPanel', 'three', 'sh1xVoicesBuffer', src)(
    audio, () => ctx, (on) => duckLog.push(on), () => { }, three,
    async (v) => (v.dataOnly ? null : { ok: true }));
  const TICK_S = 1 / 30;
  const tick = () => { ctx.T += TICK_S; sandbox.sh1xVoicesTick(); };
  return { sandbox, ctx, audio, duckLog, tick };
}
const flush = () => new Promise(r => setTimeout(r, 0));

/* ---- B: the staging leg (no key-on at fire+0; the edge at fire+S+8) ---- */
if (canSandbox) {
  const row = makeRow(0, 4662, 83);           /* the default line: gain 83/128 */
  const { sandbox, ctx, tick } = buildSandbox([row]);
  await sandbox.sh1xVoicesPlayRow('R.glb', 0);
  const S = 7;                                /* xa_stop_walk_ticks(84) — the boot register */
  let l = sandbox.sh1xVoices.live;
  check(!!l && l.staged === true && l.src === null && l.idx === 0,
    'the fire+0 class: the ledger opens AT THE FIRE staged (the sync xaAudioIdx window, sd_call.c:840) with NO source — the W122-era fire+0 key-on is gone');
  check(ctx.srcs.length === 0, 'fire+0: NO key-on (zero BufferSources created — the mix only opens at EnableAudio, sd_call.c:970)');
  for (let i = 0; i < S; i++) tick();
  l = sandbox.sh1xVoices.live;
  check(!!l && l.staged === true && l.src === null && sandbox.sh1xXaStop.stopTicks === 0,
    'fire+S: still staged (the stop walk ran its S ticks to the Cleanup — the load walk\'s gate)');
  check(sandbox.sh1xXaStop.loadTicks === 8, 'fire+S: the 8-state load walk armed (TaskPoolAdd(1), sd_call.c:842)');
  for (let i = 0; i < 7; i++) tick();
  l = sandbox.sh1xVoices.live;
  check(!!l && l.staged === true && l.src === null,
    'fire+S+7: still staged (the load walk\'s 7th tick — one short of the edge)');
  tick();
  await flush();
  l = sandbox.sh1xVoices.live;
  check(!!l && l.staged === false && !!l.src && l.src.started === 1,
    'fire+S+8: THE ENABLEAUDIO EDGE — the staged record flips live and the key-on fires (SdSetSerialAttr(0,0,1), sd_call.c:970)');
  check(l.gainNode.gain.value === row.gain,
    'the edge\'s gain == the row\'s volume-law gain (the Initialize write rides the key-on primitive — the C\'s :6484-6485 re-assert has no separate twin)');
  check(sandbox.sh1xXaStop.loadTicks === 0 && !sandbox.sh1xXaStop.stopping,
    'the pool drains at the edge (loadTicks 0, the machine at rest)');
  check(sandbox.register() === 83, 'the standing register holds the fired line\'s Initialize value (83 — the next fire\'s fade origin)');
} else {
  bad('the staging leg: the sandbox build failed (the cluster did not extract)');
}

/* ---- C: the W222 supersede leg (the FRESH ladder from the register) --- */
if (canSandbox) {
  const A = makeRow(0, 4662, 83), B = makeRow(1, 4149, 82), C = makeRow(2, 4664, 83);
  const { sandbox, ctx, tick } = buildSandbox([A, B, C]);
  await sandbox.sh1xVoicesPlayRow('R.glb', 0);       /* A fires (cold: S=7) */
  for (let i = 0; i < 15; i++) tick();              /* the edge: A audible */
  await flush();
  const aSrc = sandbox.sh1xVoices.live.src;
  check(!!aSrc && aSrc.started === 1 && !sandbox.sh1xVoices.live.staged,
    'C-setup: line A is live and audible at its own edge');
  await sandbox.sh1xVoicesPlayRow('R.glb', 1);      /* B fires: A's fade arms */
  const m = sandbox.sh1xXaStop;
  check(m.stopping === true && m.line && m.line.src === aSrc && m.ladder[0] === 83,
    'the supersede arms the machine on the OLD line A from the STANDING register (83 — A\'s own Initialize value)');
  tick(); tick();                                   /* A fades 83 -> 59 -> 35 */
  check(m.vol === 35 && m.line.src === aSrc, 'A\'s line keeps fading (the fresh ladder\'s second write 59, third 35 — the fade rides the machine\'s own snapshot)');
  await sandbox.sh1xVoicesPlayRow('R.glb', 2);      /* C fires MID-FADE */
  check(m.ladder[0] === 82 && m.vol === 82 && m.line && m.line.src === aSrc,
    'THE W222 LAW: the mid-fade machine completes NOW and the FRESH ladder RESTARTS from the standing register (82 — B\'s Initialize), NOT A\'s mid-fade 35');
  const l = sandbox.sh1xVoices.live;
  check(!!l && l.staged === true && l.voice === C && l.src === null,
    'the superseding fire stages ITS OWN line (C) — the fire\'s own key-on still waits for the edge');
  check(sandbox.register() === 83, 'the fire\'s Initialize writes the NEW line\'s value (C\'s 83) and the fade never steps it (the gen guard, the C\'s :6542-6545)');
} else {
  bad('the supersede leg: the sandbox build failed (the cluster did not extract)');
}

/* ---- D: the staged-cancel leg (a superseded line NEVER keys on) ------ */
if (canSandbox) {
  const A = makeRow(0, 4662, 83), B = makeRow(1, 4664, 83);
  const { sandbox, ctx, tick } = buildSandbox([A, B]);
  await sandbox.sh1xVoicesPlayRow('R.glb', 0);      /* A staged */
  for (let i = 0; i < 5; i++) tick();               /* inside A's S+8 window */
  await sandbox.sh1xVoicesPlayRow('R.glb', 1);      /* B supersedes A's stage */
  let l = sandbox.sh1xVoices.live;
  check(!!l && l.staged === true && l.voice === B,
    'the supersede kills A\'s stage (the C\'s :6129 — the compaction removes the standing play task) and stages B');
  for (let i = 0; i < 25; i++) tick();             /* past every window */
  await flush();
  l = sandbox.sh1xVoices.live;
  check(ctx.srcs.filter(s => s.started > 0).length === 1 &&
    !!l && l.voice === B && !l.staged && l.src.started === 1,
    'A NEVER became audible (exactly ONE key-on in the whole timeline: B\'s edge)');
  /* the panel-stop cancel: SD_Call(19) during the load walk */
  const A2 = makeRow(0, 4662, 83);
  const sb2 = buildSandbox([A2]);
  await sb2.sandbox.sh1xVoicesPlayRow('R.glb', 0);  /* A2 staged */
  sb2.sandbox.sh1xVoicesStop();                     /* the panel stop mid-walk */
  check(sb2.sandbox.sh1xVoices.live === null && sb2.sandbox.sh1xXaStop.loadTicks === 0,
    'the PANEL STOP during the load walk kills the stage + clears the load walk (the C\'s :6341-6345)');
  for (let i = 0; i < 30; i++) sb2.tick();
  await flush();
  check(sb2.ctx.srcs.filter(s => s.started > 0).length === 0 &&
    sb2.sandbox.sh1xVoices.live === null,
    'the cancelled line NEVER keys on (zero key-ons — the engine\'s SdSetSerialAttr(0,0,1) at :970 never runs)');
} else {
  bad('the staged-cancel leg: the sandbox build failed (the cluster did not extract)');
}

/* ---- E: the no-live-line S leg (a cold boot: S == 7, the edge at 15) -- */
if (canSandbox) {
  const row = makeRow(0, 4662, 83);
  const { sandbox, ctx, tick } = buildSandbox([row]);
  check(sandbox.register() === 84, 'the cold-boot standing register is 84 (SD_InitStruct sd_call.c:374 — the W197-XABOOT law)');
  await sandbox.sh1xVoicesPlayRow('R.glb', 0);      /* no live line: the C\'s g_xaStopVoice = -1 class */
  let s = 0;
  while (sandbox.sh1xXaStop.stopping && s < 30) { tick(); s++; }
  check(s === 7, 'the stop walk walks S == 7 ticks from the register 84 with NO live line (the fade writes land nowhere but the WALK STILL RUNS)');
  check(sandbox.sh1xXaStop.line === null && !!sandbox.sh1xVoices.live && sandbox.sh1xVoices.live.staged,
    'the no-line arm: the machine fades nothing, the staging proceeds');
  for (let i = 0; i < 7; i++) tick();
  check(!!sandbox.sh1xVoices.live && sandbox.sh1xVoices.live.staged,
    'tick 14: still staged (one tick short of the edge)');
  tick();
  await flush();
  const l = sandbox.sh1xVoices.live;
  check(!!l && !l.staged && !!l.src && l.src.started === 1,
    'THE EDGE AT TICK 15 = fire + S(7) + 8 (the EnableAudio key-on — the engine\'s own first-boot cadence)');
} else {
  bad('the no-live-line S leg: the sandbox build failed (the cluster did not extract)');
}

console.log(`== fire-staging gate: ${PASS} pass, ${FAIL} fail ==`);
process.exit(FAIL ? 1 : 0);
