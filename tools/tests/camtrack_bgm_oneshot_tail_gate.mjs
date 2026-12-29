#!/usr/bin/env node
/* camtrack_bgm_oneshot_tail_gate.mjs — W209-B: THE ONE-SHOT DRAIN-TAIL
 * LAW GATE for the camtrack BGM player.
 *
 * THE LAW (the C twin src/sh1_bgm.c, read live from this checkout):
 *   - the exhaustion (sh1_bgm.c:920-926, the tail of sh1_bgm_tick —
 *     "the no-loop exhaustion: all events fired and nothing sounding"):
 *     `if (g_bgmCursor >= g_bgmEventCount && !g_bgmHaveLoop) {` then a
 *     live-voice count over g_bgmVoice[i].inUse && .playing, and
 *     `if (!live) g_bgmPlaying = 0;`.
 *     The player keeps PLAYING until NOTHING sounds: the event walk may
 *     idle once the one-shot's events are exhausted, but g_bgmPlaying
 *     stays 1 while any live voice is inUse && playing — a note keyed
 *     at tau <= dur whose span runs past the horizon keeps sounding in
 *     the mix (sh1_bgm.c:1586-1604 — the voice dies at its own natural
 *     end / envelope Off, never at the song's event horizon).
 *   - the JS mirror: b.on clears ONLY when the one-shot's events are
 *     all scheduled AND the pruned ledger is empty.
 *   - THE BUG: sh1xBgmTick's one-shot branch cleared b.on at the
 *     horizon-reaching-end scan while ledger voices could still sound
 *     (a note at tau <= dur with span > dur - 1 - tau). The tick's own
 *     early return (`if (!b.on || !b.data) return;`) then stranded the
 *     tail: the ledger prune stopped, sh1xBgmLayersTick stopped, and
 *     sh1xBgmPause's own !b.on early return never froze a K_X mute
 *     during the tail — the tail stayed AUDIBLE under the mute.
 *
 * THIS GATE (the camtrack_bgm_cc7_gate pattern — no corpus GLBs, no
 * rip): extracts the SHIPPED sh1xBgmTick + the freeze/resume/start/stop
 * family from the real page text and evals them against a fake
 * ledger/ctx, driving a synthetic one-shot song through the drain:
 *   1. the walk-to-exhaustion: the events fire through the lookahead,
 *      the exhaustion idles the walk WITHOUT clearing b.on while a tail
 *      voice (stopT > now) is still in the ledger;
 *   2. the ledger prunes (the finished voice drops; the tail voice
 *      survives) and the layer fade keeps advancing during the tail
 *      (sh1xBgmLayersTick runs past the exhaustion);
 *   3. the walk does not spin (the idled scan re-fires nothing);
 *   4. sh1xBgmPause FREEZES a tail voice (the K_X mute law covers the
 *      tail; the parked voice rides stopT = Infinity) and the resume
 *      restarts it; the drain then completes and b.on clears;
 *   5. the empty ledger clears b.on (the C's `if (!live)
 *      g_bgmPlaying = 0`);
 *   6. a NEW song starts cleanly after the drain (sh1xBgmStart's stop +
 *      re-arm), and bgmState surfaces the b.on observable.
 *
 * usage: node camtrack_bgm_oneshot_tail_gate.mjs [camtrack.html]
 * exit:   0 all PASS, 1 any FAIL (run against pristine main to see the
 *         CONTROL fail — the old form clears b.on at the horizon scan)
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

/* extract a top-level `function name(...)` verbatim (the cc7 form) */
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
/* extract a top-level `const NAME = ...;` line verbatim */
function extractConst(name) {
  const i = html.indexOf('const ' + name);
  if (i < 0) return null;
  const j = html.indexOf(';', i);
  return html.slice(i, j + 1);
}

console.log('='.repeat(72));
console.log('W209-B CAMTRACK BGM ONE-SHOT DRAIN-TAIL GATE');
console.log('='.repeat(72));

/* ---- 1. the structural leg ------------------------------------------- */
check(!/if \(!data\.haveLoop\) \{ b\.on = false; break; \}/.test(html),
  'the one-shot branch NEVER clears b.on at the horizon scan (the old stranded-tail form is gone)');
check(/if \(!data\.haveLoop\) break;/.test(html),
  'the one-shot branch idles the event walk (break) while the player stays armed (sh1_bgm.c:594-599 — no wrap fires)');
check(/if \(!data\.haveLoop && b\.cursor >= evs\.length && !b\.live\.length\)\s*\n\s*b\.on = false;/.test(html),
  'the drain-tail exhaustion test: b.on clears ONLY when the events are all scheduled AND the pruned ledger is empty (sh1_bgm.c:920-926)');
check(/W209-B: THE ONE-SHOT DRAIN TAIL/.test(html) &&
  /sh1_bgm\.c:920-926/.test(html),
  'the exhaustion carries the C cite (sh1_bgm.c:920-926 — g_bgmPlaying = 0 only when nothing sounds)');
check(/on: sh1xBgm\.on, paused: sh1xBgm\.paused/.test(html),
  'bgmState() surfaces the on observable (a truly-finished song reports stopped)');
const tickBody = extractFunction('sh1xBgmTick');
check(!!tickBody &&
  tickBody.indexOf('sh1xBgmLayersTick(now);') >= 0 &&
  tickBody.indexOf('sh1xBgmLayersTick(now);') < tickBody.indexOf('if (now < b.nextScan) return;'),
  'the layer fade (sh1xBgmLayersTick) runs on EVERY rAF call — before the scan gate, so it never stops during the drain');
check(!!tickBody &&
  tickBody.indexOf('b.live = b.live.filter(l => l.stopT > now);') >= 0 &&
  tickBody.indexOf('b.live = b.live.filter(l => l.stopT > now);') < tickBody.indexOf('if (!data.haveLoop && b.cursor >= evs.length && !b.live.length)'),
  'the ledger prune runs at every scan and feeds the exhaustion test (the drained ledger clears b.on)');

/* ---- 2. the shipped law family (eval the real page code) -------------- */
const FN = ['sh1xBgmTick', 'sh1xBgmLayersTick', 'sh1xBgmMixGain', 'sh1xBgmPos',
  'sh1xBgmPause', 'sh1xBgmResume', 'sh1xBgmStart', 'sh1xBgmStop'];
const CN = ['SH1X_BGM_SCAN', 'SH1X_BGM_HORIZON', 'SH1X_BGM_VOL_FULL',
  'SH1X_BGM_VOL_EPS'];
let src = '';
for (const n of CN) {
  const t = extractConst(n);
  if (!t) { console.log(`  **FAIL const ${n} not found`); process.exit(1); }
  src += t + '\n';
}
for (const n of FN) {
  const t = extractFunction(n);
  if (!t) { console.log(`  **FAIL function ${n} not found`); process.exit(1); }
  src += t + '\n';
}

/* the fake runtime: a controllable ctx clock (with the buffer-source /
 * gain factories the resume's restart needs), the stubbed event
 * dispatcher (records the walk's fires + pushes a ledger voice per
 * noteOn, exactly what the real sh1xBgmEvent's key-on does), and the
 * fake sh1xBgm state the extracted walk drives                    */
const prelude = `
const CLOCK = { t: 0 };
function mkSrc() {
  return { playbackRate: { value: 1 }, loop: false, loopStart: 0, loopEnd: 0,
    buffer: null, stopped: [], started: [],
    connect(n) { return n; }, disconnect() {}, start(t, o) { this.started.push([t, o]); }, stop(t) { this.stopped.push(t); } };
}
function mkGain() { return { gain: { value: 1 }, connect(n) { return n; }, disconnect() {} }; }
const sh1xAudio = { ctx: null, muted: false, master: { connect() {}, disconnect() {} } };
function sh1xAudioCtx() { return sh1xAudio.ctx; }
const evFired = [];
let voiceSpan = 2.0;
function sh1xBgmEvent(data, ev, tAbs) {
  evFired.push([ev.time, tAbs]);
  if (ev.type === 'noteOn')
    sh1xBgm.live.push({
      src: mkSrc(), gainNode: mkGain(), key: ev.channel + '|' + ev.note,
      tAbs, channel: ev.channel, evSeq: ++sh1xBgm.keyOnSeq,
      off0: 0, frozenOff: 0,
      stopT: tAbs + voiceSpan,
      pv: { dec: { sustain: false, frames: Math.round(voiceSpan * 44100),
                   loopStart: 0, loopEnd: 0 },
            rate: 44100, buf: null, gain: 0.5 },
      gain0: 0.5
    });
}
const sh1xBgm = {
  data: null, room: null, armed: false, keyOnSeq: 0, on: false, paused: false,
  cycleT0: 0, cursor: 0, nextScan: 0, live: [], layerVol: null, fadeT: 0,
  cc7: null, volTarget: 40, volSet: 40, volT: null, volAccum: 0, sdFadeSpeed: 0
};
`;
const api = new Function(prelude + src + '\nreturn {' +
  FN.map(n => n).join(', ') + ', sh1xBgm, sh1xAudio, evFired, CLOCK, getSpan: () => voiceSpan, setSpan: (s) => { voiceSpan = s; }, mkSrc, mkGain };')();
ok(`the shipped tick/freeze family extracted (${FN.length} functions + ${CN.length} consts)`);

/* the synthetic ONE-SHOT song: two noteOns (t=0 span 2s; t=3 span 5s —
 * the tail note keyed at tau=3 <= dur with a span running 5s PAST the
 * horizon), dur = lastT + 1e-6 (the parse's one-shot law), no loop     */
function mkSong() {
  return {
    events: [
      { time: 0.0, type: 'noteOn', channel: 0, note: 60 },
      { time: 3.0, type: 'noteOn', channel: 0, note: 62 },
    ],
    dur: 3.0 + 1e-6, period: 3.0 + 1e-6, haveLoop: false,
    loopStartT: 0, wrapIdx: 0, playableVoices: 2, notes: 2,
    hasLayerLaw: true, hasLayerCh: true,
    layerCh: new Array(16).fill(0),
    layerTargets: [1, 1, 1, 1, 1, 1, 1, 1],
    fadeSpeed: 1, kdt: 'T.KDT'
  };
}
const ctx = {
  currentTime: 0,
  createBufferSource: () => api.mkSrc(),
  createGain: () => api.mkGain()
};
api.sh1xAudio.ctx = ctx;

/* ---- 3. the drain-tail battery ---------------------------------------- */
{
  /* A. the walk-to-exhaustion keeps the player ALIVE through the tail */
  api.setSpan(2.0);          /* both voices span 2 s */
  const song = mkSong();
  api.sh1xBgmStart(song);    /* arms + the immediate tick at now=0 */
  check(api.sh1xBgm.on === true, 'the start arms the walk (b.on true)');
  check(api.evFired.length === 1 && api.evFired[0][0] === 0.0,
    'the t=0 scan fires the first noteOn through the lookahead');
  /* the horizon (1s) has not reached the second note (t=3): the walk waits */
  ctx.currentTime = 2.5; api.sh1xBgmTick();
  check(api.evFired.length === 2 && api.evFired[1][0] === 3.0,
    'the t=2.5 scan fires the tail noteOn (tAbs 3.0 <= the 3.5 horizon)');
  /* the first voice finished at 2.0 (pruned at 2.5); the tail voice
   * sounds until 3.0 + 2.0 = 5.0 — the horizon reached dur long ago    */
  check(api.sh1xBgm.cursor === 2, 'the one-shot cursor is exhausted (all events scheduled)');
  check(api.sh1xBgm.live.length === 1,
    'the drain is live: the finished voice pruned, the tail voice still sounding (stopT > now)');
  check(api.sh1xBgm.on === true,
    'THE LAW: the one-shot exhaustion keeps the player ALIVE while the tail voice sounds (the C plays until nothing sounds, sh1_bgm.c:920-926)');
  /* the idled walk must not re-fire or spin */
  const fired = api.evFired.length;
  ctx.currentTime = 3.2; api.sh1xBgmTick();
  ctx.currentTime = 4.4; api.sh1xBgmTick();
  check(api.evFired.length === fired && api.sh1xBgm.cursor === 2,
    'the idled event walk re-fires nothing (no spin — the scan breaks at the one-shot branch every pass)');
  /* the layer fade keeps advancing during the tail (LayersTick runs) */
  check(api.sh1xBgm.layerVol[0] > 0,
    `the layer fade keeps running through the drain (layerVol[0] = ${api.sh1xBgm.layerVol[0].toFixed(3)} > 0 — sh1xBgmLayersTick never stopped)`);
  check(api.sh1xBgm.on === true && api.sh1xBgm.live.length === 1,
    'the tail voice keeps the player alive through the whole drain');
  /* B. the empty ledger clears b.on (the exhaustion) */
  ctx.currentTime = 5.5; api.sh1xBgmTick();   /* the tail voice's stopT 5.0 passed */
  check(api.sh1xBgm.live.length === 0 && api.sh1xBgm.on === false,
    'the drained ledger clears b.on (the C\'s `if (!live) g_bgmPlaying = 0`, sh1_bgm.c:925 — a truly-finished song reports stopped)');

  /* C. the K_X freeze covers the tail (THE audibility bug) */
  ctx.currentTime = 0;
  api.setSpan(5.0);           /* both voices span 5 s from their keys */
  const song2 = mkSong();
  api.sh1xBgmStart(song2);     /* arms + the immediate tick at now=0 */
  ctx.currentTime = 2.5; api.sh1xBgmTick();   /* both voices keyed; the walk exhausted */
  check(api.sh1xBgm.on === true && api.sh1xBgm.live.length === 2,
    'the second song\'s drain is live (both voices sounding past the horizon)');
  /* advance INTO the tail (the tail voice keyed at tAbs 3.0 is now
   * sounding: 1 s in, 176400 of 220500 frames played)                  */
  ctx.currentTime = 4.0; api.sh1xBgmTick();
  /* the K_X mute DURING the tail: the old !b.on early return stranded
   * this — the pause must now freeze the tail voices                 */
  api.sh1xAudio.muted = true;
  api.sh1xBgmPause();
  const tail = api.sh1xBgm.live.find(l => l.tAbs === 3.0);
  check(api.sh1xBgm.paused === true,
    'the K_X pause runs during the drain (its !b.on early return no longer blocks the tail)');
  check(!!tail && tail.src === null && tail.stopT === Infinity &&
    tail.frozenOff === 44100 && tail.stopAfter === 4.0,
    'the tail voice FREEZES at its played offset (frozenOff 44100, stopT -> Infinity, stopAfter = the remaining span — the C\'s gated-mix cursor freeze)');
  check(!!tail && api.sh1xBgm.on === true,
    'the paused tail keeps the player alive (the C\'s frozen voice keeps playing=1 — g_bgmPlaying stays 1)');
  ctx.currentTime = 4.5; api.sh1xBgmTick();
  check(api.sh1xBgm.live.length === 2 && api.sh1xBgm.on === true,
    'the parked tail voices survive the tick\'s prune under K_X (stopT = Infinity)');
  /* the unmute: the tail resumes and the drain completes */
  ctx.currentTime = 5.0;
  api.sh1xAudio.muted = false;
  api.sh1xBgmResume();
  check(!!tail && !!tail.src && tail.stopT === 9.0 && tail.off0 === 44100,
    'the unmute restarts the tail at its frozen offset with the stop restored (stopT = resume + the remaining span)');
  ctx.currentTime = 10.5; api.sh1xBgmTick();
  check(api.sh1xBgm.live.length === 0 && api.sh1xBgm.on === false,
    'the resumed tail drains and the player reports stopped');

  /* D. a NEW song starts cleanly after a finished drain */
  ctx.currentTime = 0;
  const song3 = mkSong();
  api.sh1xBgmStart(song3);
  check(api.sh1xBgm.on === true && api.sh1xBgm.cursor === 1 &&
    api.sh1xBgm.live.length === 1 && api.sh1xBgm.live[0].tAbs === 0,
    'a new song starts cleanly after the drain (the stop/re-arm: the fresh walk from t=0, only the new song\'s voice in the ledger)');
  const fired3 = api.evFired.length;
  ctx.currentTime = 11.5; api.sh1xBgmTick();
  check(api.evFired.length > fired3,
    'the re-armed walk fires the new song\'s events');

  /* E. the CONTROL form would have failed: the old code cleared b.on at
   * the horizon scan — prove the ledger/prune path is what keeps it     */
  check(/if \(!b\.on \|\| !b\.data\) return;/.test(extractFunction('sh1xBgmTick')),
    'the tick\'s own b.on early return stays (the guard the drain law now feeds correctly)');
}

console.log(`== bgm oneshot-tail gate: ${PASS} pass, ${FAIL} fail ==`);
process.exit(FAIL ? 1 : 0);
