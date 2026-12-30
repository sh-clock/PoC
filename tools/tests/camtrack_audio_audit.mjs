#!/usr/bin/env node
/* camtrack_audio_audit.mjs — W95-P2: the ambient bed audio gate (the
 * Web Audio player of scenes[0].extras.SH1X.audio in tools/camtrack.html).
 *
 * Provenance: the W95-P2 implementation audit — the camtrack editor is the
 * FOURTH player of the same playback contract (the engine C reference
 * src/sh1_audio.c; the other three: the C engine SDL2 path, its
 * deterministic --audio-dump render (md5 5a414ef1 — the mix-law byte
 * reference), and the wallpaper JNI AudioTrack path). This gate drives the
 * REAL editor the way a user does (the file input, the toolbar button) and
 * asserts the parsed bed + the playback law through the
 * __camtrack.audioState() automation surface:
 *   - THRF905 (the reference test case): the alley bed — TWO rows since
 *     the W115 sweep (tools/audio_bed_table.json THRF905): the wheelchair
 *     creak (Sfx_Unk1358, map0_s00_2.c:1232-1258) + the opening-alley drone
 *     (Sfx_Unk1361, map0_s00_2.c:116 — the one true looping per-chunk
 *     ambient). Both bootPlay TRUE at a fresh boot (the !EventFlag_24
 *     cleared-flag law), 2 playable voices: the creak at SPU rate 9819 Hz
 *     (44100*pitch/0x1000) with sustain loop [112, 12768) frames and gain
 *     0.95385 (the raw SdUtKeyOnV 0.96142 x the W122 volumeMin base term
 *     126/127 — the creak row carries volumeMin 0, tools/audio_bed_table
 *     .json THRF905; the C applies the factors at sh1_audio.c:1012-1029),
 *     the drone at SPU rate 1680 Hz with sustain loop [84, 27776) and
 *     gain 0.80245 (the volumeMin -20 base term 106/127) — W206: the
 *     drone rides the camtrack's upsample fallback (WebAudio's 3 kHz
 *     decodeAudioData/createBuffer floor — a documented deviation; the
 *     engine C mixes at the SPU rate natively and has no floor);
 *     the engine C prints
 *     "[audio] audio: PLAYING bed rows=2 voices=2 playable=2" on the same
 *     GLB;
 *   - the MUTE toggle (the toolbar AUDIO button — the C's K_X): the state
 *     flips AND the AudioBufferSourceNodes stop / re-start;
 *   - the weather gate (the boot-weather derivation the camtrack applies
 *     for env.particleCompile — sh1xBootRecipeGated): two SYNTHETIC
 *     weather variants of the REAL THRF905 bytes (only the bed row's
 *     weatherDependent flag + env.field17 flipped in the JSON chunk; the
 *     BIN chunk and the WAV payload byte-identical): a weatherDependent
 *     row does NOT play at a no-rain boot (f17=2 snow) and PLAYS at a rain
 *     boot (f17=5, compile snow+rain) — the C's gate at sh1_main.c:5413
 *     (`sh1_audio_bed_start(bclass & 2 ? 1 : 0)` on the boot
 *     Particle_EnvironmentSet bits — the [audio] boot status print at
 *     :5418);
 *   - SC00FF: 2 bed rows, both bootPlay false — data-only at boot, silent;
 *   - DR01FE: bed [] — no audio at all, silent, no errors;
 *   - APU0002: the data-only carousel bed (bootPlay false) — silent at boot;
 *   - the scene switch stops the previous bed (load DR01FE after THRF905,
 *     then switch back via the Models panel — the bed re-starts);
 *   - THRFF03 (the W109 BGM LAYER LAW gate): the cutscene OPEN block
 *     mounted as the ROOM bgm (a JSON-chunk variant — layerFlags [0] +
 *     the emitted 16-entry layerChannels row) renders its BGM SILENT
 *     while the walk RUNS (every noteOn channel on a managed slot 1..7
 *     at volume 0 — the game's intro-has-no-music law) and the MASTER
 *     fade rises at 2*dt*fadeSpeed (the @hack FP_MULTIPLY >>11
 *     doubling); the SAME block with the layer fields deleted (the
 *     legacy all-audible form) plays at full note gain; the plain GLB
 *     surfaces the cutscene audio blocks on the status line
 *     ("cutscenes: OPEN" — the data-only recognition contract);
 *   - 0 page errors / 0 console errors everywhere.
 *
 * usage: node camtrack_audio_audit.mjs [camtrack.html] [--glbs-dir DIR] [--riptest DIR]
 *   camtrack.html : defaults to ../../tools/camtrack.html (sibling-gate
 *                  positional convention)
 *   --glbs-dir   : the corpus dir (default ../../glbs_v33) — checked FIRST
 *                  for the fixtures; once the corpus carries SH1X.audio
 *                  (the post-W95-A re-rip) the gate runs on it unchanged
 *   --riptest    : the W95-A reference test dir (default /home/z/riptest —
 *                  the audio-carrying GLBs the engine C verified) — the
 *                  fallback for fixtures the corpus does not carry yet
 * exit:  0 all PASS, 1 any FAIL
 */
import { chromium } from 'playwright';
import { resolve, dirname, join } from 'path';
import { fileURLToPath } from 'url';
import { readFileSync, writeFileSync, existsSync, mkdirSync, rmSync } from 'fs';

const here = dirname(fileURLToPath(import.meta.url));

/* ---- args: positional (sibling convention) + the named overrides -------- */
const argv = process.argv.slice(2);
let html = null, glbsDir = null, riptest = null;
for (let i = 0; i < argv.length; i++) {
  const a = argv[i];
  if (a === '--glbs-dir') glbsDir = argv[++i];
  else if (a === '--riptest') riptest = argv[++i];
  else if (!a.startsWith('--')) {
    if (html === null) html = a;
    else if (glbsDir === null) glbsDir = a;
  }
}
const HTML = 'file://' + resolve(html ?? join(here, '../../tools/camtrack.html'));
const GLBS_DIR = resolve(glbsDir ?? join(here, '../../glbs_v33'));
const RIPTEST = resolve(riptest ?? '/home/z/riptest');

/* ---- fixture resolution: the corpus first (when it carries SH1X.audio),
 *      then the W95-A reference test dir ---------------------------------- */
function glbHasAudio(path) {
  try {
    const d = readFileSync(path);
    if (d.readUInt32LE(0) !== 0x46546C67) return false;        /* 'glTF' */
    const jlen = d.readUInt32LE(12);
    const json = JSON.parse(d.toString('latin1', 20, 20 + jlen));
    const sh1x = json.scenes && json.scenes[0] && json.scenes[0].extras &&
                 json.scenes[0].extras.SH1X;
    return !!(sh1x && sh1x.audio);
  } catch (e) { return false; }
}
function fixture(name) {
  const corpus = join(GLBS_DIR, name + '.glb');
  if (existsSync(corpus) && glbHasAudio(corpus)) return corpus;
  const rip = join(RIPTEST, name + '.glb');
  if (existsSync(rip)) return rip;
  console.error(`FAIL  fixture ${name}.glb not found (glbs-dir ${GLBS_DIR} carries no audio for it; riptest ${RIPTEST} has no such file)`);
  process.exit(1);
}

/* ---- the synthetic weather variants: the REAL THRF905 GLB with only the
 *      JSON chunk's bed row weatherDependent flag (and env.field17 for the
 *      rain variant) rewritten — the BIN chunk + the WAV payload stay
 *      byte-identical (the same voice the reference case plays) --------- */
function weatherVariant(srcPath, field17) {
  const d = readFileSync(srcPath);
  const jlen = d.readUInt32LE(12);
  const json = JSON.parse(d.toString('utf8', 20, 20 + jlen));
  const sh1x = json.scenes[0].extras.SH1X;
  sh1x.audio.bed[0].weatherDependent = true;
  if (field17 !== null) sh1x.env.field17 = field17;
  const jsonEnd = 20 + jlen;
  const jsonPad = (4 - (jsonEnd % 4)) % 4;
  const binAt = jsonEnd + jsonPad;
  const binLen = d.readUInt32LE(binAt);
  const bin = d.slice(binAt + 8, binAt + 8 + binLen);
  let body = Buffer.from(JSON.stringify(json), 'utf8');
  const pad = (4 - (body.length % 4)) % 4;
  if (pad) body = Buffer.concat([body, Buffer.alloc(pad, 0x20)]);
  const out = Buffer.alloc(12 + 8 + body.length + 8 + bin.length);
  out.write('glTF', 0, 'latin1');
  out.writeUInt32LE(2, 4);
  out.writeUInt32LE(out.length, 8);
  out.writeUInt32LE(body.length, 12);
  out.write('JSON', 16, 'latin1');
  body.copy(out, 20);
  const binHdr = 20 + body.length;
  out.writeUInt32LE(bin.length, binHdr);
  out.write('BIN\0', binHdr + 4, 'latin1');
  bin.copy(out, binHdr + 8);
  return out;
}

/* ---- the W109 layer-law variants: the REAL THRFF03 GLB with the JSON
 *      chunk's audio.bgm REPLACED by the cutscene OPEN block — the LAW
 *      form (layerChannels + layerFlags [0] verbatim, the block the C
 *      gate proves silent) or the LEGACY form (the same block with the
 *      layer fields deleted); the BIN chunk and the VAG payloads stay
 *      byte-identical (the same voices the cutscene block carries) ----- */
function bgmVariant(srcPath, legacy) {
  const d = readFileSync(srcPath);
  const jlen = d.readUInt32LE(12);
  const json = JSON.parse(d.toString('utf8', 20, 20 + jlen));
  const aud = json.scenes[0].extras.SH1X.audio;
  const open = aud.cutscenes.OPEN.bgm;
  const b = JSON.parse(JSON.stringify(open));
  if (legacy) { delete b.src.layerChannels; delete b.src.layerFlags; }
  aud.bgm = b;
  const jsonEnd = 20 + jlen;
  const jsonPad = (4 - (jsonEnd % 4)) % 4;
  const binAt = jsonEnd + jsonPad;
  const binLen = d.readUInt32LE(binAt);
  const bin = d.slice(binAt + 8, binAt + 8 + binLen);
  let body = Buffer.from(JSON.stringify(json), 'utf8');
  const pad = (4 - (body.length % 4)) % 4;
  if (pad) body = Buffer.concat([body, Buffer.alloc(pad, 0x20)]);
  const out = Buffer.alloc(12 + 8 + body.length + 8 + bin.length);
  out.write('glTF', 0, 'latin1');
  out.writeUInt32LE(2, 4);
  out.writeUInt32LE(out.length, 8);
  out.writeUInt32LE(body.length, 12);
  out.write('JSON', 16, 'latin1');
  body.copy(out, 20);
  const binHdr = 20 + body.length;
  out.writeUInt32LE(bin.length, binHdr);
  out.write('BIN\0', binHdr + 4, 'latin1');
  bin.copy(out, binHdr + 8);
  return out;
}

/* ------------------------------------------------------------------ run */
const results = [];
function check(name, ok, detail = '') {
  results.push([name, ok, detail]);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? ' — ' + detail : ''}`);
}
const allErrors = [];

const F_THR = fixture('THRF905');
const F_SC = fixture('SC00FF');
const F_DR = fixture('DR01FE');
const F_APU = fixture('APU0002');
const F_THR3 = fixture('THRFF03');
console.log(`camtrack.html: ${HTML}\nfixtures: glbs-dir ${GLBS_DIR} · riptest ${RIPTEST}` +
  `\n  THRF905 ${F_THR}\n  SC00FF  ${F_SC}\n  DR01FE  ${F_DR}\n  APU0002 ${F_APU}\n  THRFF03 ${F_THR3}`);

const tmp = join(here, '.w95p2_tmp');
rmSync(tmp, { recursive: true, force: true });
mkdirSync(tmp, { recursive: true });
const F_WNORAIN = join(tmp, 'THRF905_weather_norain.glb');
const F_WRAIN = join(tmp, 'THRF905_weather_rain.glb');
writeFileSync(F_WNORAIN, weatherVariant(F_THR, null));   /* f17=2 snow — no rain */
writeFileSync(F_WRAIN, weatherVariant(F_THR, 5));        /* f17=5 — the rain class */
const F_OPEN = join(tmp, 'THRFF03_open_law.glb');
const F_LEGACY = join(tmp, 'THRFF03_open_legacy.glb');
writeFileSync(F_OPEN, bgmVariant(F_THR3, false));       /* the layer LAW form   */
writeFileSync(F_LEGACY, bgmVariant(F_THR3, true));     /* the legacy no-fields */

const browser = await chromium.launch();
async function freshPage(tag) {
  const p = await browser.newPage();
  p.on('pageerror', e => allErrors.push(tag + ': ' + String(e)));
  p.on('console', m => { if (m.type() === 'error') allErrors.push(tag + ' console: ' + m.text()); });
  await p.goto(HTML);
  await p.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
  return p;
}
async function loadGlb(p, path, nLoaded) {
  await p.setInputFiles('#file-gltf', path);
  await p.waitForFunction(`window.__camtrack.loadedFiles.length === ${nLoaded}`);
}

/* ===== 1. THRF905 — the reference bed (rows=1, playable=1, rate 9819,
 *          loop [112,12768) sustain, gain 0.95385 = 0.96142 x 126/127)
 *          + the mute toggle =============================================== */
const p1 = await freshPage('THR');
await loadGlb(p1, F_THR, 1);
await p1.waitForFunction(() => {
  const a = window.__camtrack.audioState();
  return a.rows === 2 && a.playable === 2 && a.playing === true &&
         a.liveSources === 2 && a.muted === false;
});
let st = await p1.evaluate(() => window.__camtrack.audioState());
console.log('THRF905 audioState:', JSON.stringify({
  rows: st.rows, voices: st.voices, playable: st.playable, playing: st.playing,
  muted: st.muted, liveSources: st.liveSources, rain: st.rain, vab: st.vab
}));
const v0 = st.bed[0].voices[0];
/* W206: the CURRENT audio_bed_table carries TWO THRF905 bed rows — the
 * W95-R5 wheelchair creak (Sfx_Unk1358) + the W115-swept opening-alley
 * drone (Sfx_Unk1361, map0_s00_2.c:116 — the one true looping per-chunk
 * ambient). Both are bootPlay true at a fresh boot (!EventFlag_24 /
 * !EventFlag_24-class cleared flags), so the bed plays TWO voices. */
const v1 = st.bed[1].voices[0];
check('THRF905: bed rows==2, playable voices==2 (the C: the 1358 creak + the W115-swept 1361 drone)',
  st.rows === 2 && st.playable === 2 && st.voices === 2, `rows ${st.rows} voices ${st.voices} playable ${st.playable}`);
check('THRF905: the voice is SPU rate 9819Hz (44100*pitch/0x1000)', v0.rate === 9819, `rate ${v0.rate}`);
check('THRF905: sustain loop [112, 12768) frames', v0.sustain === true && v0.loopStart === 112 && v0.loopEnd === 12768,
  `loop {${v0.loopStart},${v0.loopEnd}} sustain ${v0.sustain}`);
check('THRF905: gain 0.95385 (the raw SdUtKeyOnV 0.96142 x the W122 volumeMin base term 126/127 — the creak row\'s volumeMin 0, sh1_audio.c:973/:1012-1029)',
  Math.abs(v0.gain - 0.96142 * 126 / 127) < 1e-5, `gain ${v0.gain}`);
check('THRF905 bed[1]: the W115-swept Sfx_Unk1361 alley drone is SPU rate 1680Hz (44100*pitch/0x1000)',
  v1.rate === 1680, `rate ${v1.rate}`);
check('THRF905 bed[1]: sustain loop [84, 27776) frames',
  v1.sustain === true && v1.loopStart === 84 && v1.loopEnd === 27776,
  `loop {${v1.loopStart},${v1.loopEnd}} sustain ${v1.sustain}`);
check('THRF905 bed[1]: gain 0.80245 (the raw 0.96142 x the volumeMin -20 base term 106/127 — sh1_audio.c:1012-1029)',
  Math.abs(v1.gain - 0.96142 * 106 / 127) < 1e-5, `gain ${v1.gain}`);
check('THRF905: the bed is PLAYING (g_active) with 2 live AudioBufferSourceNodes (the 1680Hz drone rides the W206 upsample fallback — WebAudio\'s 3 kHz decode floor)',
  st.playing === true && st.liveSources === 2, `playing ${st.playing} liveSources ${st.liveSources}`);
check('THRF905: the boot weather gate derives NO rain (f17=2 snow family, compile snow+rain)',
  st.rain === false, `rain ${st.rain}`);
const note = await p1.evaluate(() => document.getElementById('model-note').textContent);
check('THRF905: the room info line carries the audio status ("audio: bed 2x 9819/1680Hz")',
  /audio: bed 2x 9819\/1680Hz/.test(note), JSON.stringify(note));

/* the mute toggle — the real toolbar button (the C's K_X) */
await p1.click('#btn-audio');
await p1.waitForFunction(() => window.__camtrack.audioState().muted === true);
/* both voices stop under the mute */
st = await p1.evaluate(() => window.__camtrack.audioState());
const btnMuted = await p1.evaluate(() => document.getElementById('btn-audio').classList.contains('on'));
const noteMuted = await p1.evaluate(() => document.getElementById('model-note').textContent);
console.log('muted:', JSON.stringify({ muted: st.muted, liveSources: st.liveSources, btnOn: btnMuted }));
check('mute toggle: the state flips AND the sources STOP (both bed voices)', st.muted === true && st.liveSources === 0,
  `muted ${st.muted} liveSources ${st.liveSources}`);
check('mute toggle: the AUDIO button reflects it (the toolbar .on class drops)', btnMuted === false, `btn on=${btnMuted}`);
check('mute toggle: the room info line carries the muted state', /muted/.test(noteMuted), JSON.stringify(noteMuted));
await p1.click('#btn-audio');
await p1.waitForFunction(() => {
  const a = window.__camtrack.audioState();
  return a.muted === false && a.liveSources === 2;
});
check('mute toggle: unmuting re-starts the sources (the C: the frozen cursor resumes)', true);
st = await p1.evaluate(() => window.__camtrack.audioState());
check('mute toggle: unmuted round-trips the full state',
  st.muted === false && st.playing === true && st.liveSources === 2,
  `muted ${st.muted} playing ${st.playing} liveSources ${st.liveSources}`);

/* ===== 2. the scene switch stops the previous bed (load DR01FE, then
 *          switch back via the Models panel row) ========================== */
await loadGlb(p1, F_DR, 2);
await p1.waitForTimeout(300);
st = await p1.evaluate(() => window.__camtrack.audioState());
check('scene switch: loading DR01FE (bed []) STOPS the THRF905 bed',
  st.rows === 0 && st.playable === 0 && st.playing === false && st.liveSources === 0,
  `rows ${st.rows} playable ${st.playable} playing ${st.playing} liveSources ${st.liveSources}`);
check('scene switch: DR01FE derives RAIN via its own env (f17=5, compile rain — the rain class)',
  st.rain === true, `rain ${st.rain}`);
await p1.evaluate(() => {
  const rows = [...document.querySelectorAll('#models-list .model-row .mr-name')];
  const row = rows.find(r => r.textContent === 'THRF905.glb');
  row.closest('.model-row').click();
});
await p1.waitForFunction(() => {
  const a = window.__camtrack.audioState();
  return a.rows === 2 && a.playable === 2 && a.playing === true && a.liveSources === 2;
});
check('scene switch: switching BACK to THRF905 (the Models panel) re-starts its bed', true);
await p1.close();

/* ===== 3. the weather gate — the synthetic THRF905 weather variants ===== */
const pW1 = await freshPage('weather-norain');
await loadGlb(pW1, F_WNORAIN, 1);
await pW1.waitForTimeout(400);
st = await pW1.evaluate(() => window.__camtrack.audioState());
console.log('weatherDependent @ no-rain boot (f17=2):', JSON.stringify({ rows: st.rows, playable: st.playable, playing: st.playing, liveSources: st.liveSources, rain: st.rain }));
check('weather gate: a weatherDependent bootPlay row does NOT play at a no-rain boot (f17=2 snow) — the non-weather 1361 drone still plays',
  st.rain === false && st.rows === 2 && st.playable === 1 && st.playing === true && st.liveSources === 1,
  `rain ${st.rain} playable ${st.playable} liveSources ${st.liveSources}`);
await pW1.close();

const pW2 = await freshPage('weather-rain');
await loadGlb(pW2, F_WRAIN, 1);
await pW2.waitForFunction(() => {
  const a = window.__camtrack.audioState();
  return a.rain === true && a.playable === 2 && a.liveSources === 2;
});
st = await pW2.evaluate(() => window.__camtrack.audioState());
console.log('weatherDependent @ rain boot (f17=5):', JSON.stringify({ rows: st.rows, playable: st.playable, playing: st.playing, liveSources: st.liveSources, rain: st.rain }));
check('weather gate: the SAME row PLAYS at a rain boot (f17=5 — the compile gate passes snow+rain; BOTH bed rows live)',
  st.rain === true && st.playable === 2 && st.playing === true && st.liveSources === 2,
  `rain ${st.rain} playable ${st.playable} liveSources ${st.liveSources}`);
await pW2.close();

/* ===== 3b. muted BEFORE the scene load (the armed-but-silent boot) —
 *          the unmute must (re)start the sources from EITHER resume
 *          list (the mute-frozen pending or the raced-start fallback) */
const pW3 = await freshPage('muted-boot');
await pW3.evaluate(() => window.__camtrack.setAudioMuted(true));
await loadGlb(pW3, F_THR, 1);
await pW3.waitForFunction(() => window.__camtrack.audioState().playing === true);
await pW3.waitForTimeout(300);
st = await pW3.evaluate(() => window.__camtrack.audioState());
console.log('muted-before-load boot:', JSON.stringify({ playing: st.playing, muted: st.muted, liveSources: st.liveSources, playable: st.playable }));
check('muted boot: the bed is ARMED (g_active) but silent (0 live sources)',
  st.muted === true && st.playing === true && st.liveSources === 0,
  `muted ${st.muted} playing ${st.playing} liveSources ${st.liveSources}`);
await pW3.evaluate(() => window.__camtrack.setAudioMuted(false));
await pW3.waitForFunction(() => window.__camtrack.audioState().liveSources === 2);
st = await pW3.evaluate(() => window.__camtrack.audioState());
check('muted boot: unmuting starts the sources (the frozen-cursor resume)',
  st.muted === false && st.liveSources === 2, `muted ${st.muted} liveSources ${st.liveSources}`);
await pW3.close();

/* ===== 4. SC00FF — 2 rows, both bootPlay false: data-only at boot ======= */
const p2 = await freshPage('SC00FF');
await loadGlb(p2, F_SC, 1);
await p2.waitForTimeout(400);
st = await p2.evaluate(() => window.__camtrack.audioState());
const note2 = await p2.evaluate(() => document.getElementById('model-note').textContent);
console.log('SC00FF audioState:', JSON.stringify({ rows: st.rows, voices: st.voices, playable: st.playable, playing: st.playing, liveSources: st.liveSources }));
check('SC00FF: 2 bed rows parsed, 0 playable (both bootPlay false) — silent at boot',
  st.rows === 2 && st.voices === 2 && st.playable === 0 && st.playing === false && st.liveSources === 0,
  `rows ${st.rows} voices ${st.voices} playable ${st.playable} playing ${st.playing} liveSources ${st.liveSources}`);
check('SC00FF: the room info line marks the data-only bed', /none at boot/.test(note2), JSON.stringify(note2));
await p2.close();

/* ===== 5. DR01FE — bed []: no audio at all, silent, no errors =========== */
const p3 = await freshPage('DR01FE');
await loadGlb(p3, F_DR, 1);
await p3.waitForTimeout(300);
st = await p3.evaluate(() => window.__camtrack.audioState());
const note3 = await p3.evaluate(() => document.getElementById('model-note').textContent);
console.log('DR01FE audioState:', JSON.stringify({ rows: st.rows, voices: st.voices, playable: st.playable, playing: st.playing, liveSources: st.liveSources }));
check('DR01FE: bed [] — no rows, silent, no errors',
  st.rows === 0 && st.playable === 0 && st.playing === false && st.liveSources === 0,
  `rows ${st.rows} playing ${st.playing} liveSources ${st.liveSources}`);
check('DR01FE: the room info line reads "audio: none"', /audio: none/.test(note3), JSON.stringify(note3));
await p3.close();

/* ===== 6. APU0002 — the data-only carousel bed (bootPlay false) ========= */
const p4 = await freshPage('APU0002');
await loadGlb(p4, F_APU, 1);
await p4.waitForTimeout(300);
st = await p4.evaluate(() => window.__camtrack.audioState());
console.log('APU0002 audioState:', JSON.stringify({ rows: st.rows, voices: st.voices, playable: st.playable, playing: st.playing, liveSources: st.liveSources }));
check('APU0002: the carousel bed is data-only at boot (bootPlay false — the fresh-boot flag law)',
  st.rows === 1 && st.voices === 1 && st.playable === 0 && st.playing === false && st.liveSources === 0,
  `rows ${st.rows} playable ${st.playable} liveSources ${st.liveSources}`);
await p4.close();

/* ===== 7. THRFF03 — the W109 BGM LAYER LAW: the cutscene OPEN block
 *          mounted as the room bgm (layerFlags [0] + the managed row)
 *          renders its BGM SILENT while the walk RUNS; the master fade
 *          rises; the legacy form (the layer fields deleted) plays ==== */
const p5 = await freshPage('THRFF03-open-law');
await loadGlb(p5, F_OPEN, 1);
await p5.waitForFunction(() => {
  const s = window.__camtrack.bgmState();
  return s.on === true && s.live.length > 0 && s.live.some(l => l.hasSrc);
});
let bs = await p5.evaluate(() => window.__camtrack.bgmState());
console.log('THRFF03 OPEN-law bgmState:', JSON.stringify({
  on: bs.on, layer: bs.layer, live: bs.live.length,
  channels: [...new Set(bs.live.map(l => l.channel))].sort((a, b) => a - b)
}));
check('layer law: the emitted row + the [0] fresh-boot flags ARM the law (targets [1,0,..], fade 0.1)',
  bs.layer.law === true &&
  JSON.stringify(bs.layer.row) === JSON.stringify([0, 2, 2, 2, 0, 4, 3, 6, 6, 5, 6, 1, 1, 1, 0, 0]) &&
  JSON.stringify(bs.layer.targets) === JSON.stringify([1, 0, 0, 0, 0, 0, 0, 0]) &&
  bs.layer.fadeSpeed === 0.1,
  `law ${bs.layer.law} row ${JSON.stringify(bs.layer.row)} targets ${JSON.stringify(bs.layer.targets)}`);
check('layer law: every live voice is SILENT (its managed slot at volume 0) while the walk RUNS (gain 0, sources live)',
  bs.live.length > 0 && bs.live.every(l => l.hasSrc && l.gain === 0),
  `live ${bs.live.length} gains ${[...new Set(bs.live.map(l => l.gain))]}`);
const v0a = bs.layer.vols[0];
await p5.waitForTimeout(1500);
bs = await p5.evaluate(() => window.__camtrack.bgmState());
const v0b = bs.layer.vols[0];
check('master fade: slot 0 RISES (2*dt*fadeSpeed — the @hack FP_MULTIPLY >>11 doubling) while slots 1..7 stay 0',
  v0a > 0 && v0b > v0a && v0b < 1 && bs.layer.vols.slice(1).every(v => v === 0),
  `vols[0] ${v0a.toFixed(4)} -> ${v0b.toFixed(4)}`);
await p5.close();

/* ===== 7b. the LEGACY form — the same OPEN block with the layer fields
 *           deleted: the all-audible contract ============================== */
const p6 = await freshPage('THRFF03-open-legacy');
await loadGlb(p6, F_LEGACY, 1);
await p6.waitForFunction(() => {
  const s = window.__camtrack.bgmState();
  return s.on === true && s.live.length > 0 && s.live.some(l => l.hasSrc);
});
bs = await p6.evaluate(() => window.__camtrack.bgmState());
console.log('THRFF03 OPEN-legacy bgmState:', JSON.stringify({
  layer: bs.layer, live: bs.live.length,
  gainEq: bs.live.filter(l => Math.abs(l.gain - l.rawGain) <= Math.abs(l.rawGain) * 1e-6).length
}));
/* the gainNode AudioParam stores its value as FLOAT32 — the note's own
 * double gain rounds at the ~1.2e-7 relative epsilon; the comparison uses
 * that tolerance (a real layer factor is 0/0.2/0.4 — orders larger).
 * W219: the CC11 EXPRESS law is INDEPENDENT of the layer row — the OPEN
 * block (B.KDT, the 652-CC11-row carrier) head-latches express_5 per
 * channel at t=0 (ch 0..5 = 0/100/102/53/100/68), so the legacy form's
 * voices play at rawGain * express[ch]/127 (the engine's smf_io.c:310
 * product, unconditionally); the LAYER law alone is absent. The leg
 * asserts the per-channel express product via the bgmState tracker. */
{
  const ex = (bs.layer && bs.layer.express) ? bs.layer.express : null;
  const expOk = bs.layer.law === false && bs.layer.row === null &&
    bs.live.length > 0 && ex && bs.live.every(l => l.hasSrc &&
      l.gain != null && ex[l.channel] != null &&
      Math.abs(l.gain - l.rawGain * (ex[l.channel] / 127)) <=
        Math.abs(l.rawGain || 1e-9) * (ex[l.channel] / 127) * 1e-6 + 1e-9) &&
    bs.live.some(l => l.gain > 0);
  check('legacy form: no layer fields -> the LAYER law ABSENT (all-audible), the W219 express factor riding (the rawGain * express/127 product)',
    expOk,
    `law ${bs.layer.law} live ${bs.live.length} gains ${[...new Set(bs.live.map(l => l.gain))].slice(0, 3)} express ${ex ? ex.slice(0, 6) : null}`);
}
await p6.close();

/* ===== 7c. the plain THRFF03 — the cutscene audio blocks surface
 *           (the W108 REMAINS: data-only recognition, the status line) ==== */
const p7 = await freshPage('THRFF03-plain');
await loadGlb(p7, F_THR3, 1);
await p7.waitForTimeout(400);
const note7 = await p7.evaluate(() => document.getElementById('model-note').textContent);
console.log('THRFF03 note line:', JSON.stringify(note7));
check('cutscenes surface: the room info line carries the block names ("cutscenes: OPEN" — data-only)',
  /cutscenes: OPEN\b/.test(note7), JSON.stringify(note7));
await p7.close();

await browser.close();
rmSync(tmp, { recursive: true, force: true });

check('NO page errors / NO console errors (all pages)', allErrors.length === 0, allErrors.join(' | '));

const nPass = results.filter(r => r[1]).length;
console.log(`\naudio audit: ${nPass}/${results.length} PASS`);
process.exit(nPass === results.length ? 0 : 1);
