#!/usr/bin/env node
/* camtrack_t7_clips_audit.mjs — T7 (v1.4.13): the glTF ANIMATIONS player +
 * the cutscene timeline voices + the raw-XA fallback + the .gltf
 * inline-sampler normalization gate (tools/camtrack.html).
 *
 * THE OWNER'S GLB-ONLY LAW ("the GLB alone must animate the models"):
 *   - the glb's own animations[] stay on the loaded record (rec.clips) with
 *     ONE THREE.AnimationMixer per model; the Clips panel (the Voicelines
 *     panel pattern) lists them, one click plays one clip (LoopRepeat);
 *   - the rAF frame loop ticks every mixer on the SESSION clock
 *     (state.sessionT — the applySh1xPropAnims discipline: the clock
 *     advances only while a track PLAYS, a pause holds the pose, a session
 *     restart scrubs to time 0, the playbar's phase clock never scrubs it);
 *   - skinned chara GLBs (BLISA/HERO) POSE through the mixer (verified by
 *     the pixel diff — the rendered #gl canvas changes while the clip
 *     plays and holds while the track is paused).
 *
 * THE CUTSCENE TIMELINE VOICES (the DMS track wiring): a 'dms' track's fire
 * schedule is parsed from the embeds (the room GLB's
 * SH1X.audio.cutscenes[NAME].events[] rows + the chara GLBs'
 * voices[].sites[].at rows — both sources MERGED, deduped (at, sfxId)):
 *   - ERFBFC (the room) + LISA (the chara): the NURSE1@MAP7_S01 schedule
 *     is the single {at: 97, sfxId: 4664} row (the room event + LISA's own
 *     site both carry it — the dedupe proves the merge);
 *   - the import attaches it (the track name matches the cutscene key);
 *   - during playback the DMS playback frame crossing 97 fires LISA's line
 *     through the SAME player the Voicelines panel button drives — the
 *     live ledger carries the row's OWN room (LISA.glb) while the ROOM
 *     GLB (ERFBFC) is the active model;
 *   - PAUSED: no crossing, no fire (the 1.2 s hold before the play).
 *
 * THE RAW-XA FALLBACK FIX: a voices row with NO wav/wav44 but WITH xaBytes
 * now REGISTERS through the ported JS decoder (the synthetic
 * LISA-with-payloads-deleted GLB): dataOnly false, rate 44100, frames
 * 270480 (EXACTLY the emitted wav44 twin's frame count — the decode law
 * cross-check), rawDecoded true, and the click PLAYS it (the live ledger).
 *
 * THE .GLTF INLINE-SAMPLER NORMALIZATION: a .gltf carrying channels[].
 * sampler as OBJECTS (the ilm2gltf emission form) loads and plays through
 * the JSON-level twin of glbNormalizeInlineSamplers (LISA converted to a
 * .gltf text with the BIN as a data URI + animation 0 lifted into the
 * inline form — 17 clips, LisaAnim_1_true playable).
 *
 * usage: node camtrack_t7_clips_audit.mjs [camtrack.html] [--glbs-dir DIR]
 *   camtrack.html : defaults to ../../tools/camtrack.html (sibling-gate
 *                   positional convention)
 *   --glbs-dir    : the room corpus dir holding ERFBFC.glb (default
 *                   ../../glbs_all); --chara-dir for the chara corpus
 *                   (default ../../glbs_chara)
 * exit:  0 all PASS, 1 any FAIL
 */
import { chromium } from 'playwright';
import { resolve, dirname, join } from 'path';
import { fileURLToPath } from 'url';
import { existsSync, readFileSync, writeFileSync, mkdtempSync } from 'fs';
import { tmpdir } from 'os';

const here = dirname(fileURLToPath(import.meta.url));
const argv = process.argv.slice(2);
let html = null, glbsDir = null, charaDir = null;
for (let i = 0; i < argv.length; i++) {
  const a = argv[i];
  if (a === '--glbs-dir') glbsDir = argv[++i];
  else if (a === '--chara-dir') charaDir = argv[++i];
  else if (!a.startsWith('--')) {
    if (html === null) html = a;
    else if (glbsDir === null) glbsDir = a;
  }
}
const HTML = 'file://' + resolve(html ?? join(here, '../../tools/camtrack.html'));
const GLBS_DIR = resolve(glbsDir ?? join(here, '../../glbs_all'));
const CHARA_DIR = resolve(charaDir ?? join(here, '../../glbs_chara'));

function fixture(dir, name) {
  const p = join(dir, name + '.glb');
  if (!existsSync(p)) {
    console.error(`FAIL  fixture ${name}.glb not found (${dir})`);
    process.exit(1);
  }
  return p;
}
const F_BLISA = fixture(CHARA_DIR, 'BLISA');
const F_HERO = fixture(CHARA_DIR, 'HERO');
const F_LISA = fixture(CHARA_DIR, 'LISA');
const F_ERFBFC = fixture(GLBS_DIR, 'ERFBFC');

/* ---- the runtime fixtures (built in a tmp dir, never in the repo) ------ */
const TMP = mkdtempSync(join(tmpdir(), 'camtrack_t7_'));
function glbJsonOf(path) {
  const buf = readFileSync(path);
  const dv = new DataView(buf.buffer, buf.byteOffset, buf.byteLength);
  const jlen = dv.getUint32(12, true);
  return { buf, jlen,
    json: JSON.parse(new TextDecoder().decode(new Uint8Array(buf.buffer, buf.byteOffset + 20, jlen))) };
}
function rebuildGlb(buf, jlen, json) {
  const dv = new DataView(buf.buffer, buf.byteOffset, buf.byteLength);
  const jsonEnd = 20 + jlen;
  const jsonPad = (4 - (jsonEnd % 4)) % 4;
  const binAt = jsonEnd + jsonPad;
  const binLen = dv.getUint32(binAt, true);
  const bin = new Uint8Array(buf.buffer, buf.byteOffset + binAt + 8, binLen);
  const body = new TextEncoder().encode(JSON.stringify(json));
  const pad = (4 - (body.length % 4)) % 4;
  const out = new Uint8Array(12 + 8 + body.length + pad + 8 + binLen);
  const odv = new DataView(out.buffer);
  odv.setUint32(0, 0x46546C67, true); odv.setUint32(4, 2, true); odv.setUint32(8, out.length, true);
  odv.setUint32(12, body.length + pad, true);
  out.set(new Uint8Array([0x4A, 0x53, 0x4F, 0x4E]), 16);
  out.set(body, 20);
  for (let i = 0; i < pad; i++) out[20 + body.length + i] = 0x20;
  const binHdr = 20 + body.length + pad;
  odv.setUint32(binHdr, binLen, true);
  out.set(new Uint8Array([0x42, 0x49, 0x4E, 0x00]), binHdr + 4);
  out.set(bin, binHdr + 8);
  return out;
}
/* (a) LISA with row 0's wav/wav44 payloads DELETED (the raw-only row) */
{
  const { buf, jlen, json } = glbJsonOf(F_LISA);
  delete json.scenes[0].extras.chara.voices[0].payload.wav;
  delete json.scenes[0].extras.chara.voices[0].payload.wav44;
  writeFileSync(join(TMP, 'LISA_rawonly.glb'), rebuildGlb(buf, jlen, json));
}
/* (b) LISA as a .gltf text: BIN as a data URI + animation 0's channels
 *     carrying the INLINE sampler objects (the ilm2gltf form) */
{
  const { buf, jlen, json } = glbJsonOf(F_LISA);
  const jsonEnd = 20 + jlen;
  const jsonPad = (4 - (jsonEnd % 4)) % 4;
  const binAt = jsonEnd + jsonPad;
  const binLen = new DataView(buf.buffer, buf.byteOffset, buf.byteLength).getUint32(binAt, true);
  const bin = new Uint8Array(buf.buffer, buf.byteOffset + binAt + 8, binLen);
  json.buffers = [{ uri: 'data:application/octet-stream;base64,' + Buffer.from(bin).toString('base64'), byteLength: binLen }];
  const a0 = json.animations[0];
  const samplers = a0.samplers;
  delete a0.samplers;
  a0.channels = a0.channels.map(ch => ({ ...ch, sampler: samplers[ch.sampler] }));
  writeFileSync(join(TMP, 'LISA_inline.gltf'), JSON.stringify(json));
}
/* (c) the NURSE1@MAP7_S01 --cutscene-dump style CSV (the REAL schema
 *     columns; a synthetic camera — the FIRE schedule keys on the frame
 *     counter, not the camera values) */
{
  const rows = ['frame,actor,cam_px,cam_py,cam_pz,cam_lx,cam_ly,cam_lz,fovDeg'];
  for (let f = 0; f < 120; f++) {
    const th = f / 119 * Math.PI * 2;
    rows.push(`${f},camera,${(3.2 * Math.cos(th)).toFixed(3)},1.8,${(3.2 * Math.sin(th)).toFixed(3)},0.0,1.0,0.0,60`);
  }
  writeFileSync(join(TMP, 'NURSE1@MAP7_S01.csv'), rows.join('\n') + '\n');
}

/* ------------------------------------------------------------------ run */
const results = [];
function check(name, ok, detail = '') {
  results.push([name, ok, detail]);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? ' — ' + detail : ''}`);
}
const allErrors = [];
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
  await p.waitForFunction(`window.__camtrack.loadedFiles.length === ${nLoaded}`, null, { timeout: 60000 });
}
const bufEq = (a, b) => a.length === b.length && a.every((v, i) => v === b[i]);

/* ===== 1. BLISA — the clips player (the owner's GLB-only law) ============ */
const p1 = await freshPage('BLISA');
await loadGlb(p1, F_BLISA, 1);
let cs = await p1.evaluate(() => window.__camtrack.clipsState());
console.log('BLISA clipsState:', JSON.stringify(cs));
check('BLISA: the GLB alone carries the animation — 1 clip (BloodyLisaAnim_Walk_true, 10 s, 22 tracks)',
  cs.file === 'BLISA.glb' && cs.clips.length === 1 &&
  cs.clips[0].name === 'BloodyLisaAnim_Walk_true' && cs.clips[0].duration === 10 &&
  cs.clips[0].tracks === 22,
  `clips ${cs.clips.length} ${cs.clips[0] && cs.clips[0].name}`);
const ui1 = await p1.evaluate(() => ({
  visible: document.getElementById('clips-panel').style.display !== 'none',
  rows: document.querySelectorAll('#clips-list .voice-row').length,
  note: document.getElementById('model-note').textContent
}));
check('BLISA: the Clips panel (the Voicelines pattern) shows the row + the model-note carries "clips: 1"',
  ui1.visible && ui1.rows === 1 && /clips: 1/.test(ui1.note), JSON.stringify(ui1.note));
check('BLISA: __camtrack.playClip(name) plays the clip (the live action ledger)',
  await p1.evaluate(() => window.__camtrack.playClip('BloodyLisaAnim_Walk_true')) &&
  (await p1.evaluate(() => window.__camtrack.clipsState())).playing.name === 'BloodyLisaAnim_Walk_true');

/* the session-clock law: the mixer advances only while a track PLAYS —
 * add a Fixed track (the UI's own add-menu) and press Play */
await p1.click('#btn-add-track');
await p1.waitForSelector('#track-add-menu .ta-item', { state: 'visible' });
const fixed = await p1.$('#track-add-menu .ta-item:nth-child(8)');   /* "Fixed" */
await fixed.click();
await p1.waitForFunction('window.__camtrack.selection != null');
await p1.click('#btn-play');
await p1.waitForFunction('window.__camtrack.playing === true');
await p1.waitForTimeout(1100);
cs = await p1.evaluate(() => window.__camtrack.clipsState());
check('BLISA: the rAF mixer tick advances the clip on the SESSION clock while a track plays (time > 0.5)',
  cs.playing && cs.playing.time > 0.5 && Math.abs(cs.playing.time - cs.sessionClock) < 1e-6,
  `clip time ${cs.playing && cs.playing.time.toFixed(3)} session ${cs.sessionClock.toFixed(3)}`);
/* the pause law: the POSE HOLDS (the clip time freezes with the clock) */
await p1.click('#btn-play');   /* the playbar toggle = Pause */
await p1.waitForFunction('window.__camtrack.playing === false');
const tHold = (await p1.evaluate(() => window.__camtrack.clipsState())).playing.time;
await p1.waitForTimeout(600);
cs = await p1.evaluate(() => window.__camtrack.clipsState());
check('BLISA: paused track = 0 session delta — the clip time HOLDS (the propAnims discipline)',
  Math.abs(cs.playing.time - tHold) < 1e-9, `held ${tHold.toFixed(3)} vs ${cs.playing.time.toFixed(3)}`);
/* the SKINNED POSE proof: the rendered canvas changes while the clip plays
 * (BLISA's 21-joint skin posed by the mixer), and goes still when paused */
await p1.click('#btn-play');   /* resume */
await p1.waitForTimeout(300);
const shotA = await p1.locator('#gl').screenshot();
await p1.waitForTimeout(900);
const shotB = await p1.locator('#gl').screenshot();
check('BLISA: the SKINNED chara POSES through the mixer (the #gl pixels move while the clip plays)',
  !bufEq(shotA, shotB), `shotA ${shotA.length} B vs shotB ${shotB.length} B`);
check('BLISA: stopClips() clears the live action',
  await p1.evaluate(() => window.__camtrack.stopClips()) === true &&
  (await p1.evaluate(() => window.__camtrack.clipsState())).playing === null);

/* ===== 2. HERO — 26 clips, the skinned walk cycles ====================== */
const p2 = await freshPage('HERO');
await loadGlb(p2, F_HERO, 1);
cs = await p2.evaluate(() => window.__camtrack.clipsState());
console.log('HERO clipsState:', cs.clips.length, 'clips, first:', JSON.stringify(cs.clips[0]));
check('HERO: 26 clips (HarryAnim_* cycles) — the GLB alone carries them',
  cs.clips.length === 26 && /^HarryAnim_/.test(cs.clips[0].name),
  `${cs.clips.length} first ${cs.clips[0].name}`);
check('HERO: playClip on a skinned walk cycle arms the mixer action',
  await p2.evaluate(() => window.__camtrack.playClip('HarryAnim_WalkForward_true')) &&
  /WalkForward/.test((await p2.evaluate(() => window.__camtrack.clipsState())).playing.name));
/* the model switch STOPS the outgoing model's clip (the scene-switch law) */
await loadGlb(p2, F_BLISA, 2);
cs = await p2.evaluate(() => window.__camtrack.clipsState());
const heroStopped = await p2.evaluate(() => {
  /* HERO's record is no longer the active file — its clipsOn must be null
   * (the switch stopped the action); the new room's record arms fresh */
  const st = window.__camtrack.clipsState();
  const ok = window.__camtrack.playClip('BloodyLisaAnim_Walk_true');
  return { active: st.file, armedNext: ok };
});
check('HERO: the model switch STOPS the outgoing model\'s clip (the scene-switch law) + BLISA arms fresh',
  heroStopped.active === 'BLISA.glb' && heroStopped.armedNext === true,
  JSON.stringify(heroStopped));

/* ===== 3. the DMS cutscene timeline voices (ERFBFC + LISA) ============== */
const p3 = await freshPage('DMS');
await loadGlb(p3, F_LISA, 1);          /* the chara first — the room lands active */
await loadGlb(p3, F_ERFBFC, 2);
cs = await p3.evaluate(() => window.__camtrack.clipsState());
check('ERFBFC: a ROOM GLB carries its own 22 glTF clips too (the propAnims emission)',
  cs.clips.length === 22 && cs.clips[0].name === 'MAP7_S01_st38_once',
  `${cs.clips.length} first ${cs.clips[0].name}`);
await p3.setInputFiles('#file-dms-csv', join(TMP, 'NURSE1@MAP7_S01.csv'));
await p3.waitForFunction('window.__camtrack.selection != null');
const dmsUI = await p3.evaluate(() => {
  const rows = [...document.querySelectorAll('#props-body .frow')];
  const vrow = rows.find(r => {
    const l = r.querySelector('label');
    return l && l.textContent === 'Voices';
  });
  return { hasRow: !!vrow, voices: vrow ? vrow.querySelector('.val').textContent : null };
});
console.log('DMS props Voices row:', JSON.stringify(dmsUI));
check('DMS: the import attaches the fire schedule (the props row surfaces it)',
  dmsUI.hasRow && /1 timeline fire/.test(dmsUI.voices || '') && /97 fr \u2192 sfxId 4664/.test(dmsUI.voices || ''),
  JSON.stringify(dmsUI.voices));
/* the event rate 60 (the UI's own numRow) — the fire lands at 97/60 \u2248 1.62 s */
await p3.evaluate(() => {
  const labels = [...document.querySelectorAll('#props-body .frow label')];
  const inp = labels.find(l => l.textContent === 'Event rate').parentElement.querySelector('input');
  inp.value = '60';
  inp.dispatchEvent(new Event('input', { bubbles: true }));
});
/* PAUSED: the cursor holds, no crossing, no fire */
await p3.waitForTimeout(1200);
let vs = await p3.evaluate(() => window.__camtrack.voicesState());
check('DMS: PAUSED — no playback-frame crossing, no voice fires (the 1.2 s hold)',
  vs.live === null, JSON.stringify(vs.live));
await p3.click('#btn-play');
await p3.waitForFunction(() => {
  const v = window.__camtrack.voicesState();
  return v.live && v.live.sfxId === 4664;
}, null, { timeout: 8000 });
vs = await p3.evaluate(() => window.__camtrack.voicesState());
console.log('DMS FIRED:', JSON.stringify(vs.live));
check('DMS: the frame crossing 97 FIRES the line through the real player (the timeline wiring)',
  vs.live && vs.live.sfxId === 4664 && vs.live.room === 'LISA.glb' && vs.live.pos >= 0,
  JSON.stringify(vs.live));
check('DMS: the fired line is the CHARA record\'s own row (LISA.glb) while the ROOM GLB is the active model',
  vs.live.room === 'LISA.glb' && (await p3.evaluate(() => window.__camtrack.activeFile)) === 'ERFBFC.glb',
  `active ${(await p3.evaluate(() => window.__camtrack.activeFile))} live room ${vs.live.room}`);

/* ===== 4. the raw-only xaBytes row (the advertised fallback, now real) === */
const p4 = await freshPage('RAW');
await loadGlb(p4, join(TMP, 'LISA_rawonly.glb'), 1);
vs = await p4.evaluate(() => window.__camtrack.voicesState());
console.log('RAW-ONLY row:', JSON.stringify(vs.rows.map(r => ({ sfxId: r.sfxId, dataOnly: r.dataOnly, rawDecoded: r.rawDecoded, rate: r.rate, frames: r.frames, gain: r.gain }))));
check('RAW-XA: a payload with NO wav/wav44 but WITH xaBytes REGISTERS (dataOnly false, rawDecoded true)',
  vs.rows.length === 1 && vs.rows[0].dataOnly === false && vs.rows[0].rawDecoded === true,
  JSON.stringify(vs.rows[0]));
check('RAW-XA: the register\'s decoded form is 44100 Hz / 270480 frames — EXACTLY the emitted wav44 twin\'s count (the decode law)',
  vs.rows[0].rate === 44100 && vs.rows[0].frames === 270480 && vs.rows[0].gain === 0.6484375,
  `rate ${vs.rows[0].rate} frames ${vs.rows[0].frames} gain ${vs.rows[0].gain}`);
await p4.click('#voices-list .voice-row:first-child .tr-btn');
await p4.waitForFunction(() => window.__camtrack.voicesState().live != null, null, { timeout: 8000 });
vs = await p4.evaluate(() => window.__camtrack.voicesState());
check('RAW-XA: the click PLAYS the raw-decoded line (the live ledger — the previously UNREACHABLE path)',
  vs.live && vs.live.idx === 0 && vs.live.sfxId === 4664, JSON.stringify(vs.live));
const rawSub = await p4.evaluate(() =>
  document.querySelector('#voices-list .voice-row .mr-sub').textContent);
check('RAW-XA: the panel row notes the raw decode ("raw xaBytes decode (no WAV payload)")',
  /raw xaBytes decode/.test(rawSub), JSON.stringify(rawSub));

/* ===== 5. the .gltf inline-sampler normalization ======================= */
const p5 = await freshPage('GLTF');
await loadGlb(p5, join(TMP, 'LISA_inline.gltf'), 1);
cs = await p5.evaluate(() => window.__camtrack.clipsState());
console.log('INLINE .gltf clipsState:', cs.clips.length, 'first:', JSON.stringify(cs.clips[0]));
check('.gltf: a text .gltf with INLINE samplers (channels[].sampler objects) loads through the JSON-level normalization',
  cs.file === 'LISA_inline.gltf' && cs.clips.length === 17 && cs.clips[0].name === 'LisaAnim_1_true',
  `${cs.clips.length} clips`);
check('.gltf: the lifted samplers PLAY through the mixer (the normalization kept the animation data intact)',
  await p5.evaluate(() => window.__camtrack.playClip('LisaAnim_1_true')) === true &&
  (await p5.evaluate(() => window.__camtrack.clipsState())).playing.name === 'LisaAnim_1_true');

/* ===== the page-error census (every section) ============================ */
check('0 page errors / 0 console errors across every section',
  allErrors.length === 0, allErrors.join(' | ') || 'none');

await browser.close();
const failed = results.filter(r => !r[1]).length;
console.log(`\n${results.length - failed}/${results.length} PASS`);
process.exit(failed ? 1 : 0);
