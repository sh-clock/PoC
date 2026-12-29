#!/usr/bin/env node
/* camtrack_bgm_adsr_gate.mjs — W209 (BUG 1): THE W111 SPU-ADSR ENVELOPE
 * GATE for the camtrack BGM player.
 *
 * THE LAW (the C twin src/sh1_bgm.c + its verbatim SwanStation family
 * src/sh1_audio.c:123-372 — all cites read live from this checkout):
 *   - the pair parse (sh1_bgm.c:1870-1884): the event voice's "adsr":
 *     [adsr1, adsr2] — an array of >= 2 elements, each JV_NUM-strict and
 *     in the (-65536, 65536) magnitude window, truncated toward zero,
 *     each element INDEPENDENTLY (the C's okA/okB);
 *   - the fire (sh1_bgm.c:753-755): sh1_adsr_set_regs (the tone's own
 *     pair) + sh1_adsr_key_on — Attack from level 0 (Voice::KeyOn,
 *     spu.cpp:972-988);
 *   - the register decode (spu.h:106-125), the rate table
 *     (ComputeADSRTableEntries, spu.cpp:1033-1072), the tick
 *     (VolumeEnvelope::Tick, spu.cpp:1102-1135), the phases +
 *     the advance (UpdateADSREnvelope spu.cpp:1160-1193 + TickADSR
 *     spu.cpp:1195-1209 + GetNextADSRPhase spu.cpp:1008-1031);
 *   - the release (sh1_bgm.c:688-695): the armed envelope's key-off is
 *     sh1_adsr_key_off — the sustain loop KEEPS LOOPING through the
 *     release (the key-off never touches the loop flags, spu.c:678-693)
 *     and the voice dies when the level reaches 0 (Release -> Off,
 *     sh1_bgm.c:1595-1599);
 *   - the mix cadence (sh1_bgm.c:1586-1594): (smp * level) >> 15 BEFORE
 *     the layer/gain volume, TickADSR once per 44100-Hz output frame
 *     AFTER the frame's sample;
 *   - the flat contract (sh1_audio.c:171-177): a pair-less voice keeps
 *     the W110/W99 flat law EXACTLY; the rr_off pair (0,0) is flat too
 *     (smf_io.c:808-816).
 *
 * THIS GATE (no corpus GLBs, no rip — the camtrack_bgm_cc7_gate pattern):
 * extracts the SHIPPED law functions + the payload parse from the real
 * page text and evals them, then drives them against the W111 reference —
 * the INDEPENDENT Python port of the same swanstation law that
 * tools/tests/adsr_test.py (the W111 gate) checks the C against,
 * re-ported here 1:1 from adsr_test.py's own source. The corpus + the
 * law-variant probe pairs are the W111 gate's own set.
 *
 * usage: node camtrack_bgm_adsr_gate.mjs [camtrack.html]
 * exit:   0 all PASS, 1 any FAIL (run against pristine main to see the
 *         CONTROL — no ADSR law in the page, the extraction fails)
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
/* extract a top-level `const NAME = ...;` line verbatim */
function extractConst(name) {
  const i = html.indexOf('const ' + name);
  if (i < 0) return null;
  const j = html.indexOf(';', i);
  return html.slice(i, j + 1);
}

console.log('='.repeat(72));
console.log('W209 CAMTRACK BGM ADSR GATE (the W111 envelope law)');
console.log('='.repeat(72));

/* ---- 1. the structural leg -------------------------------------------- */
check(/if \(Array\.isArray\(v\.adsr\) && v\.adsr\.length >= 2\)/.test(html),
  'the payload parse reads the voice\'s "adsr" pair (sh1_bgm.c:1870-1884)');
check(/sh1xBgmAdsrSetRegs\(pv\.adsr\[0\], pv\.adsr\[1\]\)/.test(html) &&
  /sh1xBgmAdsrKeyOn\(adsrEnv\)/.test(html),
  'the key-on arms the tone\'s own pair + the Attack (the fire, sh1_bgm.c:753-755)');
check(/if \(l\.adsrEnv\) \{/.test(html) &&
  /sh1xBgmAdsrKeyOff\(env\)/.test(html) &&
  /KEEPS LOOPING through the\s*\*\s*release/i.test(html),
  'the noteOff branches on the armed envelope FIRST — key_off, the loop KEEPS LOOPING (sh1_bgm.c:688-695)');
check(/src\.connect\(envGain\)\.connect\(gn\)/.test(html) &&
  /bk\[1\] \/ 32768/.test(html),
  'the envelope rides its own gain node ahead of the layer gain — the (smp*level)>>15 shape (sh1_bgm.c:1586-1592)');
check(/cancelScheduledValues\(tAbs\)/.test(html) &&
  /sh1xBgmStopAt\(l, l\.adsrT0 \+ w\.endF \/ 44100\)/.test(html),
  'the release reshapes the live node\'s automation and stops the source at the envelope death (sh1_bgm.c:1595-1599)');
check(/adsrFr = started/.test(html) &&
  /l\.adsrT0 = when - \(l\.adsrFr \|\| 0\) \/ 44100/.test(html),
  'the K_X freeze parks the envelope frame and the resume rebases the walk onto it');
check(/function sh1xBgmAdsrCascade\(a\)/.test(html) &&
  /a\.frame\+\+;   \/\* the advance sounds one frame later \(a hold tick's check\) \*\//.test(html) &&
  /the entry cascade/.test(html) &&
  /sh1xBgmAdsrUpdate\(a\);\s*\n\s*sh1xBgmAdsrCascade\(a\);/.test(html),
  'the walk runs the TickADSR advance check on the HOLD frames too (the cascade — a phase entered at its own target advances the next frame, sh1_audio.c:313-323; the sl=15 decay-target clamp sh1_audio.c:252-253)');
check(/continue;\s*\/\* the flat law never touches an armed envelope voice \*\//.test(html),
  'the armed envelope voice never falls through to the flat head/tail handoff');

/* ---- 2. the shipped law family (eval the real page code) -------------- */
const FN = ['sh1xBgmAdsrTable', 'sh1xBgmAdsrSetRegs', 'sh1xBgmAdsrEnvReset',
  'sh1xBgmAdsrUpdate', 'sh1xBgmAdsrNextPhase', 'sh1xBgmAdsrTick',
  'sh1xBgmAdsrFrame', 'sh1xBgmAdsrKeyOn', 'sh1xBgmAdsrKeyOff',
  'sh1xBgmAdsrCascade', 'sh1xBgmAdsrWalk', 'sh1xBgmAdsrLvlAtBreaks',
  'sh1xBgmDecodeVag', 'sh1xBgmVoicePv', 'sh1xJi', 'sh1xAudioB64Bytes'];
const CN = ['SH1X_BGM_FPOS', 'SH1X_BGM_FNEG', 'SH1X_BGM_ADSR_OFF'];
let src = '';
for (const n of CN) {
  const t = extractConst(n);
  if (!t) { console.log(`  **FAIL const ${n} not found`); process.exit(1); }
  src += t + '\n';
}
for (const n of FN) {
  const t = extractFunction(n);
  if (!t) { console.log(`  **FAIL function ${n} not found (the W111 law is absent — the CONTROL page)`); process.exit(1); }
  src += t + '\n';
}
/* the parse's outer state: a minimal fake AudioContext (createBuffer) */
const prelude = `const sh1xAudio = { ctx: { createBuffer: (ch, n, r) => ({ getChannelData: () => new Float32Array(n) }) } };\n`;
const api = new Function(prelude + src + '\nreturn {' +
  FN.map(n => n).join(', ') + ', sh1xAudio };')();
ok(`the shipped ADSR law family extracted (${FN.length} functions + ${CN.length} consts)`);

/* ======================================================================
 * the W111 reference — adsr_test.py's INDEPENDENT swanstation port,
 * re-ported 1:1 (spu.cpp, not the page's JS)
 * ====================================================================== */
function refTable(dec, rate) {          /* ComputeADSRTableEntries */
  if (rate < 48) {
    const ticks = 1;
    let step;
    if (dec) step = (((-8 + (rate & 3)) & 0xFFFFFFFF) << (11 - (rate >> 2))) | 0;
    else step = (7 - (rate & 3)) << (11 - (rate >> 2));
    return [ticks, step];
  }
  const ticks = 1 << ((rate >> 2) - 11);
  return [ticks, dec ? -8 + (rate & 3) : 7 - (rate & 3)];
}
function refDecode(adsr1, adsr2) {      /* the ADSRRegister decode */
  return {
    sustain_level: adsr1 & 0xF, decay_rate: (adsr1 >> 4) & 0xF,
    attack_rate: (adsr1 >> 8) & 0x7F, attack_exp: (adsr1 >> 15) & 1,
    release_rate: adsr2 & 0x1F, release_exp: (adsr2 >> 5) & 1,
    sustain_rate: (adsr2 >> 6) & 0x7F, sustain_dec: (adsr2 >> 14) & 1,
    sustain_exp: (adsr2 >> 15) & 1,
  };
}
function refEnvReset(e, rate, dec, exp) {
  e.rate = rate; e.dec = dec; e.exp = exp;
  e.counter = refTable(dec, rate)[0];
}
function refUpdate(r, e, phase) {       /* UpdateADSREnvelope */
  if (phase === 0) { refEnvReset(e, 0, 0, 0); return 0; }
  if (phase === 1) { refEnvReset(e, r.attack_rate, 0, r.attack_exp); return 32767; }
  if (phase === 2) { refEnvReset(e, r.decay_rate << 2, 1, 1); return Math.min((r.sustain_level + 1) * 0x800, 0x7FFF); }
  if (phase === 3) { refEnvReset(e, r.sustain_rate, r.sustain_dec, r.sustain_exp); return 0; }
  if (phase === 4) { refEnvReset(e, r.release_rate << 2, 1, r.release_exp); return 0; }
  throw new Error(phase);
}
function refEnvTick(e, level) {         /* VolumeEnvelope::Tick */
  e.counter -= 1;
  if (e.counter > 0) return level;
  const [ticks, step0] = refTable(e.dec, e.rate);
  let step = step0;
  e.counter = ticks;
  if (e.exp) {
    if (e.dec) step = (step * level) >> 15;
    else if (level >= 0x6000) {
      if (e.rate < 40) step >>= 2;
      else if (e.rate >= 44) e.counter >>= 2;
      else { step >>= 1; e.counter >>= 1; }
    }
  }
  let nl = level + step;
  if (nl < 0) nl = 0;
  if (nl > 0x7FFF) nl = 0x7FFF;
  return nl;
}
const refNextPhase = (p) => ({ 1: 2, 2: 3, 3: 3 }[p] ?? 0);
function refWalk(adsr1, adsr2, nFrames, keyOff) {
  /* the full envelope walk: KeyOn at frame 0, TickADSR once per frame,
   * KeyOff at keyOff — returns [(level, phase)] per frame (the level
   * frame f sounds) + the W111 stats */
  const r = refDecode(adsr1 & 0xFFFF, adsr2 & 0xFFFF);
  const e = { counter: 0 };
  let phase = 1, level = 0, target = refUpdate(r, e, 1);
  const out = [];
  for (let f = 0; f < nFrames; f++) {
    if (f === keyOff && phase !== 0 && phase !== 4) {
      phase = 4;
      target = refUpdate(r, e, 4);
    }
    out.push([level, phase]);
    if (phase !== 0) {
      level = refEnvTick(e, level);
      if (phase !== 3) {
        const reached = e.dec ? level <= target : level >= target;
        if (reached) { phase = refNextPhase(phase); target = refUpdate(r, e, phase); }
      }
    }
  }
  let attackDone = -1, decayDone = -1, sustainLvl = -1, releaseZero = -1;
  for (let f = 0; f < out.length; f++) {
    if (attackDone < 0 && out[f][1] !== 1) attackDone = f;
    if (decayDone < 0 && out[f][1] === 3) { decayDone = f; sustainLvl = out[f][0]; }
    if (releaseZero < 0 && f >= keyOff && out[f][1] === 0) releaseZero = f;
  }
  return { out, attackDone, decayDone, sustainLvl, releaseZero };
}

/* the W111 pair set (adsr_test.py's own corpus + law-variant probes) */
const WALK_FRAMES = 352800, WALK_KEYOFF = 132300;   /* 8.0 s / 3.0 s */
const PAIRS = [
  ['the HUFC01 bed vag 9 (MAP303.VAB)', 39935, 57323],
  ['the HUFC01 bed vag 16 (MAP303.VAB)', 33023, 57319],
  ['the A2.VAB BGM first noteOn voice', 33023, 57325],
  ['BASE.VAB tone 8 (a true sustain level + decay)', 0xADD2, 0xC72E],
  ['B.VAB tone 0 (the LINEAR sustain/release modes)', 0x80FF, 0x5890],
  ['B2.VAB tone 0 (rate<40 step>>=2 past-0x6000)', 0xA7FF, 0xDFE9],
  ['C.VAB tone 0 (rate 42 both-halved + sl 10)', 0xAAFA, 0xCF2E],
];

/* ---- 3. the per-frame law vs the reference ---------------------------- */
let allExact = true;
for (const [name, a1, a2] of PAIRS) {
  const ref = refWalk(a1, a2, WALK_FRAMES, WALK_KEYOFF);
  /* the shipped law: set_regs + key_on, then TickADSR per frame (the
   * C harness order, sh1_audio.c:1396-1415: the key-off fires at the
   * frame, the record reads pre-tick, then sh1_adsr_frame — and the
   * harness GUARDS the frame call on phase != Off, sh1_audio.c:1414-
   * 1415: a dead envelope never ticks again, exactly the mix's own
   * gate at sh1_bgm.c:1593-1599)                                */
  const env = api.sh1xBgmAdsrSetRegs(a1, a2);
  let mism = -1;
  if (!env) { allExact = false; bad(`${name}: set_regs armed (got null)`); continue; }
  api.sh1xBgmAdsrKeyOn(env);
  for (let f = 0; f < WALK_FRAMES; f++) {
    if (f === WALK_KEYOFF) api.sh1xBgmAdsrKeyOff(env);
    if (env.level !== ref.out[f][0] || env.phase !== ref.out[f][1]) { mism = f; break; }
    if (env.phase !== 0) api.sh1xBgmAdsrFrame(env);   /* the C harness's own guard */
  }
  if (mism >= 0) {
    allExact = false;
    bad(`${name}: frame ${mism} diverges (page ${env.level}/${env.phase} vs ref ${ref.out[mism][0]}/${ref.out[mism][1]})`);
  } else {
    ok(`${name}: all ${WALK_FRAMES} frames (level, phase) equal the W111 reference (key-off @ ${WALK_KEYOFF})`);
  }
  /* the stats — the W111 gate's own checkpoints (adsr_test.py ref_stats) */
  const env2 = api.sh1xBgmAdsrSetRegs(a1, a2);
  api.sh1xBgmAdsrKeyOn(env2);
  let atkDone = -1, decDone = -1, susLvl = -1, relZero = -1;
  for (let f = 0; f < WALK_FRAMES; f++) {
    if (f === WALK_KEYOFF) api.sh1xBgmAdsrKeyOff(env2);
    if (atkDone < 0 && env2.phase !== 1) atkDone = f;
    if (decDone < 0 && env2.phase === 3) { decDone = f; susLvl = env2.level; }
    if (relZero < 0 && f >= WALK_KEYOFF && env2.phase === 0) relZero = f;
    if (env2.phase !== 0) api.sh1xBgmAdsrFrame(env2);
  }
  check(atkDone === ref.attackDone && decDone === ref.decayDone,
    `${name}: the attack/decay timing exact (${atkDone}/${decDone} vs ref ${ref.attackDone}/${ref.decayDone})`);
  check(Math.abs(susLvl - ref.sustainLvl) <= 0x800,
    `${name}: the sustain plateau within a decay step (${susLvl} vs ref ${ref.sustainLvl})`);
  check(Math.abs(relZero - ref.releaseZero) <= 2,
    `${name}: the released-to-zero timing within 2 frames (${relZero} vs ref ${ref.releaseZero})`);
}
check(allExact, `the full-law sweep: ${PAIRS.length} pairs x ${WALK_FRAMES} frames, every (level, phase) exact`);

/* ---- 4. the walk (the scheduling form) vs the per-frame law ------------ */
{
  let allWalk = true;
  for (const [name, a1, a2] of PAIRS) {
    /* the exact walk: every level change, no epsilon */
    const env = api.sh1xBgmAdsrSetRegs(a1, a2);
    api.sh1xBgmAdsrKeyOn(env);
    env.frame = 0;
    const w = api.sh1xBgmAdsrWalk(env, Infinity, 1 << 20, 0);
    /* the UNKEYED per-frame reference (no key-off — the walk's own
     * form). The reference's OWN level-change list within the walked
     * window must equal the walk's emitted breakpoints CHANGE FOR
     * CHANGE — a wrong frame, a wrong level, a MISSING change, or an
     * EXTRA one all fail (the compressed walk must be the per-frame
     * law exactly, the holds included; both are integer laws).     */
    const ref = refWalk(a1, a2, WALK_FRAMES, -1);
    const refCh = [];
    for (let f = 1; f < WALK_FRAMES && f <= w.endF; f++)
      if (ref.out[f][0] !== ref.out[f - 1][0])
        refCh.push([f, ref.out[f][0]]);
    const wkCh = w.breaks.filter(b => b[0] < WALK_FRAMES);
    let diverge = -1;
    if (wkCh.length !== refCh.length) diverge = Math.min(wkCh.length, refCh.length);
    else for (let i = 0; i < wkCh.length; i++)
      if (wkCh[i][0] !== refCh[i][0] || wkCh[i][1] !== refCh[i][1]) { diverge = i; break; }
    if (diverge >= 0) {
      allWalk = false;
      const i = diverge;
      const A = i < wkCh.length ? wkCh[i] : '(end)';
      const B = i < refCh.length ? refCh[i] : '(end)';
      bad(`${name}: the walk's breakpoints diverge from the per-frame law (change #${i}: walk ${A} vs ref ${B})`);
    } else {
      ok(`${name}: the walk's ${wkCh.length} breakpoints equal the per-frame law change-for-change (the holds exact)`);
    }
  }
  /* the key-off release walk: the death frame == the reference's
   * release_zero (the W111 stats law: the zeroing tick's breakpoint
   * frame IS the voice's end — frames < endF sound) AND the release
   * breakpoints themselves equal the reference's own change list from
   * the key-off to the death (the zeroing change at the death frame
   * itself does not sound — frames < endF)                        */
  let allDeath = true;
  for (const [name, a1, a2] of PAIRS) {
    const ref = refWalk(a1, a2, WALK_FRAMES, WALK_KEYOFF);
    /* the shipped key-off path: the quiet walk to F, key_off, release */
    const env = api.sh1xBgmAdsrSetRegs(a1, a2);
    api.sh1xBgmAdsrKeyOn(env);
    env.frame = 0;
    api.sh1xBgmAdsrWalk(env, WALK_KEYOFF, 0, 0);
    env.frame = WALK_KEYOFF;
    api.sh1xBgmAdsrKeyOff(env);
    const w = api.sh1xBgmAdsrWalk(env, Infinity, 1 << 20, 0);
    const death = w.dead ? w.endF : WALK_FRAMES;
    const refCh = [];
    for (let f = WALK_KEYOFF + 1; f < WALK_FRAMES && f < death; f++)
      if (ref.out[f][0] !== ref.out[f - 1][0])
        refCh.push([f, ref.out[f][0]]);
    const wkCh = w.breaks.filter(b => b[0] < WALK_FRAMES && b[0] < death);
    const relOk = wkCh.length === refCh.length &&
      wkCh.every((b, i) => b[0] === refCh[i][0] && b[1] === refCh[i][1]);
    /* both sides are pure integer walks of the same law — the death
     * frame is EXACT (the old <=2 tolerance was the compiled-C gate's
     * own bar, adsr_test.py:459; here both are JS, no float slack)  */
    if (!w.dead || w.endF !== ref.releaseZero || !relOk) {
      allDeath = false;
      bad(`${name}: the release death ${w.dead ? w.endF : '(no death)'} vs the reference release_zero ${ref.releaseZero}` +
        (relOk ? '' : ` (the release breaks diverge: ${wkCh.length} vs the reference's ${refCh.length})`));
    } else {
      ok(`${name}: the release reaches Off — the death frame ${w.endF} == the reference's release_zero ${ref.releaseZero}, all ${wkCh.length} release breaks exact`);
    }
  }
  check(allWalk && allDeath, 'the walk form (breakpoints + the release death) exact across the W111 set');

  /* the shipped key-on form (the sustain epsilon 8) — the emitted
   * breakpoints are a PREFIX of the exact walk (the epsilon only stops
   * the emission; the level at any later frame is re-derived at the
   * key-off)                                                          */
  const [name, a1, a2] = PAIRS[0];
  const ex = api.sh1xBgmAdsrSetRegs(a1, a2);
  api.sh1xBgmAdsrKeyOn(ex); ex.frame = 0;
  const exact = api.sh1xBgmAdsrWalk(ex, Infinity, 1 << 20, 0);
  const sh = api.sh1xBgmAdsrSetRegs(a1, a2);
  api.sh1xBgmAdsrKeyOn(sh); sh.frame = 0;
  const shipped = api.sh1xBgmAdsrWalk(sh, Infinity, 16384, 8);
  const pref = shipped.breaks.every((b, i) => i < exact.breaks.length &&
    b[0] === exact.breaks[i][0] && b[1] === exact.breaks[i][1]);
  check(pref && shipped.breaks.length <= exact.breaks.length,
    `the shipped key-on walk (eps 8) is a prefix of the exact walk (${shipped.breaks.length} <= ${exact.breaks.length} breaks)`);
  /* the A2 pair's slow sustain (5 levels per 2^20 frames) is inaudible:
   * the epsilon stops it at the decay's end (0.024%/s << the 8/s law) */
  const a2env = api.sh1xBgmAdsrSetRegs(33023, 57325);
  api.sh1xBgmAdsrKeyOn(a2env); a2env.frame = 0;
  const a2w = api.sh1xBgmAdsrWalk(a2env, Infinity, 16384, 8);
  check(a2w.breaks.length < 64,
    `the A2 pair's key-on walk is small under the epsilon (${a2w.breaks.length} breaks — the -5/2^20-frames sustain holds instead of scheduling thousands)`);
}

/* ---- 5. the flat law + the key_off no-op ------------------------------ */
{
  check(api.sh1xBgmAdsrSetRegs(0, 0) === null,
    'the rr_off pair (0,0) decodes to null — the flat law (smf_io.c:808-816; sh1_audio.c:355-358)');
  check(api.sh1xBgmAdsrSetRegs(0, 0) === null &&
    /stopT: pv\.dec\.sustain \? Infinity : tAbs \+ pv\.dec\.frames \/ pv\.rate/.test(html),
    'a null envelope keeps the flat law exactly (the flat stopT handoff unchanged)');
  /* the key_off no-op from Off/Release (spu.cpp:992) */
  const env = api.sh1xBgmAdsrSetRegs(0x80FF, 0x5890);
  api.sh1xBgmAdsrKeyOn(env);
  api.sh1xBgmAdsrKeyOff(env);
  const ph = env.phase;
  api.sh1xBgmAdsrKeyOff(env);
  check(ph === 4 && env.phase === 4,
    'a second key-off from Release is the C\'s own no-op (spu.cpp:992)');
  const dead = api.sh1xBgmAdsrSetRegs(0x80FF, 0x5890);
  api.sh1xBgmAdsrKeyOn(dead);
  dead.frame = 0;
  api.sh1xBgmAdsrWalk(dead, Infinity, 1 << 20, 0);   /* no key-off */
  /* a Release walked to Off — key_off from Off is a no-op too */
  const r0 = api.sh1xBgmAdsrSetRegs(0x80FF, 0x5890);
  api.sh1xBgmAdsrKeyOn(r0); r0.frame = 0;
  api.sh1xBgmAdsrWalk(r0, WALK_KEYOFF, 0, 0);
  r0.frame = WALK_KEYOFF;
  api.sh1xBgmAdsrKeyOff(r0);
  const w0 = api.sh1xBgmAdsrWalk(r0, Infinity, 1 << 20, 0);
  check(w0.dead && r0.phase === 0,
    'the release walk always reaches Off (the death — Release -> Off ends the voice, sh1_bgm.c:1595-1599)');
}

/* ---- 6. the payload parse (the shipped sh1xBgmVoicePv) ----------------- */
{
  /* one valid 16-byte VAG block -> 28 frames (the decode stub is the
   * page's own sh1xBgmDecodeVag; the buffer is the fake ctx's)        */
  const VAG64 = Buffer.alloc(16, 0).toString('base64');
  const mk = (extra) => Object.assign({
    vag: 1, tone: 100, toneVol: 127, pitch: 0x1000,
    vagBytes: VAG64, sampleRate: 44100,
  }, extra);
  const ev = { vel: 127 };
  const data = { vagPcm: new Map(), bufCache: new Map() };
  const pvA = api.sh1xBgmVoicePv(data, ev, mk({ adsr: [33023, 57325] }));
  check(pvA && pvA.adsr && pvA.adsr[0] === 33023 && pvA.adsr[1] === 57325,
    'the payload parse: pv.adsr = the verbatim pair (the C\'s dv->adsr1/adsr2, sh1_bgm.c:1881-1882)');
  const pvB = api.sh1xBgmVoicePv(data, ev, mk({}));
  check(pvB && pvB.adsr === null,
    'an absent "adsr" field keeps the flat law (null — the pair never arms)');
  const pvC = api.sh1xBgmVoicePv(data, ev, mk({ adsr: [0, 0] }));
  check(pvC && pvC.adsr[0] === 0 && pvC.adsr[1] === 0 &&
    api.sh1xBgmAdsrSetRegs(pvC.adsr[0], pvC.adsr[1]) === null,
    'the rr_off (0,0) pair parses through to the flat law (set_regs -> null)');
  const pvD = api.sh1xBgmVoicePv(data, ev, mk({ adsr: [50000, 'x'] }));
  check(pvD && pvD.adsr[0] === 50000 && pvD.adsr[1] === 0,
    'a junk ELEMENT drops independently (the C\'s okA/okB — [50000,"x"] -> [50000,0], sh1_bgm.c:1875-1882)');
  const pvE = api.sh1xBgmVoicePv(data, ev, mk({ adsr: [1e999, 33023] }));
  check(pvE && pvE.adsr[0] === 0 && pvE.adsr[1] === 33023,
    'a hostile magnitude (1e999) drops that element only (the C\'s (-65536,65536) window)');
  const pvF = api.sh1xBgmVoicePv(data, ev, mk({ adsr: [33023] }));
  check(pvF && pvF.adsr === null,
    'a short array (< 2 elements) keeps the flat law (the C\'s jcount >= 2 gate)');
  const pvG = api.sh1xBgmVoicePv(data, ev, mk({ adsr: [-1.9, 57325] }));
  check(pvG && pvG.adsr[0] === -1 && pvG.adsr[1] === 57325,
    'the (int) cast truncates toward zero (-1.9 -> -1), the u16 mask at set_regs');
  check(api.sh1xBgmAdsrSetRegs(-1, 57325).adsr1 === 0xFFFF,
    'a negative adsr1 masks to its u16 register (the C\'s & 0xFFFFu)');
  /* the flat voice's gain unchanged by the pair */
  check(Math.abs(pvA.gain - pvB.gain) < 1e-15,
    'the pair does NOT touch the voice gain (gain0/pv.gain unchanged — the envelope is a separate node)');
}

console.log(`== bgm adsr gate: ${PASS} pass, ${FAIL} fail ==`);
process.exit(FAIL ? 1 : 0);
