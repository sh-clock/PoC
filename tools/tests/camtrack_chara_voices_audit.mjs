#!/usr/bin/env node
/* camtrack_chara_voices_audit.mjs — W115-REM: the chara XA voicelines gate
 * (the extras.chara.voices player in tools/camtrack.html).
 *
 * The W115 REMAINS item "camtrack's chara.voices read": the camtrack
 * editor/player must READ AND PLAY the chara.voices data embedded in the
 * character GLB scene extras — the owner's embed law ("audio embedded in
 * the GLB EXTRAs must be recognized by ALL players") — the same way it
 * already plays the room ambient bed (scenes[0].extras.SH1X.audio, the
 * W95-P2 player this gate's sibling camtrack_audio_audit.mjs drives).
 *
 * This gate drives the REAL editor the way a user does (the file input,
 * the Voicelines panel buttons, the AUDIO toolbar toggle) against the
 * REAL chara GLBs (glbs_chara/BLISA.glb + HERO.glb — the ilm2gltf.py
 * --all-chara emission) and asserts:
 *   - BLISA: the parse reads extras.chara (NOT .SH1X — the chara GLB's
 *     scene extras are the SH1X object itself): chara BloodyLisa,
 *     2 rows (sfxId 4662 "BloodyLisa" 9.233 s + sfxId 4664 "Lisa"
 *     6.15 s), both playable — payload.wav44 preferred (rate 44100,
 *     the zigzag output-stage form), frames 406896/270480 (the native
 *     348768/231840 x 7/6), the gSDXATable rows 566/568 on XA/35_26008;
 *   - the VOLUME LAW (the engine's own sfx-index switch, sd_call.c:867-898
 *     via the C twin sh1_audio.c:3604-3626 — the switch PLUS the W117
 *     SECOND Q7 mult, Sd_XaVolumeSet(vol,vol) -> SdSetSerialVol(
 *     Q7_MULT(vol, globalVolumeXa=127))): both BLISA lines land the
 *     DEFAULT branch — serial gain (84*127)>>7 = 83, 83/128 = 0.6484375;
 *   - HERO: 132 rows — the W124-B4 demand set (tools/chara_voice_table.
 *     json's own census: 10 charas / 617 lines, HERO 132) with the W128
 *     factory payload gate (poc.yml: every voice row must carry a payload
 *     — 0 data-only rows in the corpus), and the sfxId 4149 line
 *     (Sfx_XaAudio53 — xaIdx 53) at the Sd_SeVolumeGet
 *     branch: first mult 83, W117 serial (83*127)>>7 = 82 -> 82/128 =
 *     0.640625;
 *   - the PANEL: the "Voicelines" sidebar rows + the model-note status
 *     line ("voices: 2 lines" / "voices: 132 lines");
 *   - PLAYBACK: a click on the row's button starts the line (the live
 *     ledger), the AUDIO toggle's K_X freezes it at its played position
 *     and the unmute resumes it AT the frozen position, and loading the
 *     second chara GLB STOPS the live line (the scene-switch law);
 *   - THE DECODE LAW (the proof): __camtrack.decodeXaVoice(i) runs the
 *     ported SwanStation decode (tools/xa_adpcm.py — cd_xa.cpp:10-106
 *     DecodeXA_ADPCMChunk + cdrom.cpp:2160-2237 ResampleXAADPCM) on the
 *     row's raw payload.xaBytes and byte-compares BOTH embedded WAV
 *     twins — the native decode vs payload.wav and the zigzag output
 *     stage vs payload.wav44: ZERO mismatches on every tested line
 *     (the JS port is byte-exact vs the Python ripper twin);
 *   - 0 page errors / 0 console errors everywhere.
 *
 * usage: node camtrack_chara_voices_audit.mjs [camtrack.html] [--glbs-dir DIR]
 *   camtrack.html : defaults to ../../tools/camtrack.html (sibling-gate
 *                   positional convention)
 *   --glbs-dir    : the chara corpus dir (default ../../glbs_chara)
 * exit:  0 all PASS, 1 any FAIL
 */
import { chromium } from 'playwright';
import { resolve, dirname, join } from 'path';
import { fileURLToPath } from 'url';
import { existsSync } from 'fs';

const here = dirname(fileURLToPath(import.meta.url));

/* ---- args: positional (sibling convention) + the named overrides -------- */
const argv = process.argv.slice(2);
let html = null, glbsDir = null;
for (let i = 0; i < argv.length; i++) {
  const a = argv[i];
  if (a === '--glbs-dir') glbsDir = argv[++i];
  else if (!a.startsWith('--')) {
    if (html === null) html = a;
    else if (glbsDir === null) glbsDir = a;
  }
}
const HTML = 'file://' + resolve(html ?? join(here, '../../tools/camtrack.html'));
const GLBS_DIR = resolve(glbsDir ?? join(here, '../../glbs_chara'));

function fixture(name) {
  const p = join(GLBS_DIR, name + '.glb');
  if (!existsSync(p)) {
    console.error(`FAIL  fixture ${name}.glb not found (glbs-dir ${GLBS_DIR})`);
    process.exit(1);
  }
  return p;
}

/* ------------------------------------------------------------------ run */
const results = [];
function check(name, ok, detail = '') {
  results.push([name, ok, detail]);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? ' — ' + detail : ''}`);
}
const allErrors = [];

const F_BLISA = fixture('BLISA');
const F_HERO = fixture('HERO');
console.log(`camtrack.html: ${HTML}\nfixtures (the chara corpus): glbs-dir ${GLBS_DIR}` +
  `\n  BLISA ${F_BLISA}\n  HERO  ${F_HERO}`);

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

/* ===== 1. BLISA — the parse (the C's corpus-scan law on the real GLB) ===== */
const p1 = await freshPage('BLISA');
await loadGlb(p1, F_BLISA, 1);
await p1.waitForFunction(() => {
  const v = window.__camtrack.voicesState();
  return v.rows.length === 2 && v.rows.every(r => !r.dataOnly);
});
let vs = await p1.evaluate(() => window.__camtrack.voicesState());
console.log('BLISA voicesState:', JSON.stringify({
  room: vs.room, chara: vs.chara,
  rows: vs.rows.map(r => ({ sfxId: r.sfxId, speaker: r.speaker, dur: r.durationSec,
    rate: r.rate, frames: r.frames, gain: r.gain, row: r.gSDXATableRow,
    xaFile: r.xaFile, dataOnly: r.dataOnly }))
}));
check('BLISA: extras.chara parsed (NOT .SH1X) — chara BloodyLisa, 2 rows, 2 playable',
  vs.chara === 'BloodyLisa' && vs.rows.length === 2 && vs.rows.every(r => !r.dataOnly),
  `chara ${vs.chara} rows ${vs.rows.length}`);
check('BLISA: the rows are sfxId 4662 (BloodyLisa, 9.233 s) + 4664 (Lisa, 6.15 s) on XA/35_26008',
  vs.rows[0].sfxId === 4662 && vs.rows[0].speaker === 'BloodyLisa' &&
  Math.abs(vs.rows[0].durationSec - 9.233) < 1e-9 &&
  vs.rows[1].sfxId === 4664 && vs.rows[1].speaker === 'Lisa' &&
  Math.abs(vs.rows[1].durationSec - 6.15) < 1e-9 &&
  vs.rows.every(r => r.xaFile === '35_26008'),
  `sfxIds ${vs.rows.map(r => r.sfxId)} speakers ${vs.rows.map(r => r.speaker)}`);
check('BLISA: the gSDXATable rows ride the rows (566 / 568 — the engine\'s own seek values)',
  vs.rows[0].gSDXATableRow === 566 && vs.rows[1].gSDXATableRow === 568 &&
  vs.rows[0].row && vs.rows[0].row.sector === 4 && vs.rows[1].row.sector === 6,
  `rows ${vs.rows.map(r => r.gSDXATableRow)} sectors ${vs.rows.map(r => r.row.sector)}`);
check('BLISA: the register picks payload.wav44 (44100 Hz — the CD-ROM output-stage form)',
  vs.rows[0].rate === 44100 && vs.rows[1].rate === 44100,
  `rates ${vs.rows.map(r => r.rate)}`);
check('BLISA: the wav44 frames are the native 348768/231840 x 7/6 (406896/270480)',
  vs.rows[0].frames === 406896 && vs.rows[1].frames === 270480,
  `frames ${vs.rows.map(r => r.frames)}`);
check('BLISA: the VOLUME LAW — both lines the DEFAULT branch, W117 serial gain 83/128 = 0.6484375',
  vs.rows.every(r => r.gain === 0.6484375),
  `gains ${vs.rows.map(r => r.gain)}`);

/* the panel + the status line */
const ui1 = await p1.evaluate(() => {
  const panel = document.getElementById('voices-panel');
  const rows = document.querySelectorAll('#voices-list .voice-row');
  const hint = document.getElementById('voices-chara').textContent;
  const sub = rows.length ? rows[0].querySelector('.mr-sub').textContent : '';
  const note = document.getElementById('model-note').textContent;
  return {
    visible: panel.style.display !== 'none',
    nRows: rows.length, hint, sub, note
  };
});
console.log('BLISA panel:', JSON.stringify({ visible: ui1.visible, nRows: ui1.nRows, hint: ui1.hint }));
check('BLISA: the Voicelines panel shows 2 rows (the embed-law recognition in the UI)',
  ui1.visible && ui1.nRows === 2 && /BloodyLisa/.test(ui1.hint),
  `visible ${ui1.visible} rows ${ui1.nRows}`);
check('BLISA: the row carries the law surface (sfxId 4662 · 9.23 s · 44100 Hz · gain 83/128)',
  /sfxId 4662/.test(ui1.sub) && /9\.23 s/.test(ui1.sub) && /44100 Hz/.test(ui1.sub) &&
  /gain 83\/128/.test(ui1.sub),
  JSON.stringify(ui1.sub));
check('BLISA: the model-note line carries the voices status ("voices: 2 lines")',
  /voices: 2 lines/.test(ui1.note), JSON.stringify(ui1.note));

/* the ambient bed player is untouched by the chara load (no SH1X.audio) */
let as1 = await p1.evaluate(() => window.__camtrack.audioState());
check('BLISA: the ambient bed player stays silent (a chara GLB carries no SH1X.audio bed)',
  as1.rows === 0 && as1.playing === false && as1.liveSources === 0,
  `rows ${as1.rows} playing ${as1.playing}`);

/* ===== 2. the playback walk — click / K_X freeze / resume ================= */
await p1.click('#voices-list .voice-row:first-child .tr-btn');
await p1.waitForFunction(() => {
  const v = window.__camtrack.voicesState();
  return v.live && v.live.idx === 0;
});
vs = await p1.evaluate(() => window.__camtrack.voicesState());
console.log('BLISA playing line 0:', JSON.stringify({ live: vs.live }));
check('BLISA: the click PLAYS the line (the live ledger — the same WebAudio chain as the bed)',
  vs.live && vs.live.idx === 0 && vs.live.sfxId === 4662 && vs.live.pos >= 0,
  JSON.stringify(vs.live));
await p1.waitForTimeout(300);
const btnState = await p1.evaluate(() => {
  const b = document.querySelector('#voices-list .voice-row:first-child .tr-btn');
  return { label: b.textContent.trim(), playing: document.querySelector('#voices-list .voice-row:first-child').classList.contains('playing') };
});
check('BLISA: the row reflects the playing state (the ■ button + the accent row)',
  btnState.label === '\u25a0' && btnState.playing === true,
  JSON.stringify(btnState));

/* the K_X mute toggle — the live line freezes at its played position */
await p1.click('#btn-audio');
await p1.waitForFunction(() => window.__camtrack.voicesState().muted === true);
vs = await p1.evaluate(() => window.__camtrack.voicesState());
console.log('BLISA muted (K_X):', JSON.stringify({ live: vs.live, pending: vs.pending }));
check('BLISA: the K_X AUDIO toggle FREEZES the line at its played position (live stops, pending pos > 0)',
  vs.live === null && vs.pending && vs.pending.idx === 0 && vs.pending.pos > 0,
  JSON.stringify(vs.pending));
await p1.click('#btn-audio');
await p1.waitForFunction(() => {
  const v = window.__camtrack.voicesState();
  return v.muted === false && v.live && v.live.idx === 0 && v.live.pos > 0;
});
vs = await p1.evaluate(() => window.__camtrack.voicesState());
check('BLISA: the unmute RESUMES the frozen line AT the frozen position (pos > 0)',
  vs.live && vs.live.idx === 0 && vs.live.pos > 1000,
  JSON.stringify(vs.live));
await p1.evaluate(() => window.__camtrack.stopVoices());
vs = await p1.evaluate(() => window.__camtrack.voicesState());
check('BLISA: stopVoices clears the live ledger', vs.live === null && vs.pending === null);

/* ===== 3. THE DECODE LAW — the ported SwanStation decode vs BOTH twins ==== */
let dec = await p1.evaluate(() => window.__camtrack.decodeXaVoice(0));
console.log('BLISA decodeXaVoice(0):', JSON.stringify(dec));
check('decode law: the ported cd_xa.cpp chunk decode BYTE-MATCHES the embedded payload.wav twin (line 4662)',
  dec.nativeMatches === dec.nativeTotal && dec.nativeTotal === 697536 && dec.firstNativeDiff === -1,
  `${dec.nativeMatches}/${dec.nativeTotal} firstDiff ${dec.firstNativeDiff}`);
check('decode law: the ported cdrom.cpp zigzag output stage BYTE-MATCHES payload.wav44 (line 4662)',
  dec.wav44Matches === dec.wav44Total && dec.wav44Total === 813792 && dec.first44Diff === -1,
  `${dec.wav44Matches}/${dec.wav44Total} firstDiff ${dec.first44Diff}`);
check('decode law: the census — 173 sectors, 348768 stereo frames @ 37800 Hz (the native form)',
  dec.sectors === 173 && dec.frames === 348768 && dec.rate === 37800 && dec.samples === 697536,
  `sectors ${dec.sectors} frames ${dec.frames} rate ${dec.rate}`);
dec = await p1.evaluate(() => window.__camtrack.decodeXaVoice(1));
console.log('BLISA decodeXaVoice(1):', JSON.stringify({ ...dec, law: dec.law.slice(0, 30) }));
check('decode law: line 4664 (115 sectors) also byte-matches BOTH twins',
  dec.nativeMatches === dec.nativeTotal && dec.nativeTotal === 463680 &&
  dec.wav44Matches === dec.wav44Total && dec.wav44Total === 540960,
  `native ${dec.nativeMatches}/${dec.nativeTotal} wav44 ${dec.wav44Matches}/${dec.wav44Total}`);

/* ===== 4. HERO — the dialog corpus + the data-only row + the 53-family === */
await loadGlb(p1, F_HERO, 2);
await p1.waitForFunction(() => {
  const v = window.__camtrack.voicesState();
  return v.rows.length === 132 && v.room === 'HERO.glb';
});
vs = await p1.evaluate(() => window.__camtrack.voicesState());
console.log('HERO voicesState:', JSON.stringify({
  room: vs.room, chara: vs.chara, rows: vs.rows.length,
  dataOnly: vs.rows.filter(r => r.dataOnly).map(r => r.sfxId),
  gains: vs.rows.filter(r => !r.dataOnly).slice(0, 3).map(r => ({ sfxId: r.sfxId, gain: r.gain }))
}));
check('HERO: the scene switch re-keys the list (132 rows, chara Harry) and the BLISA line STOPPED',
  vs.room === 'HERO.glb' && vs.chara === 'Harry' && vs.rows.length === 132 && vs.live === null,
  `room ${vs.room} rows ${vs.rows.length} live ${JSON.stringify(vs.live)}`);
const dataOnlyRows = vs.rows.filter(r => r.dataOnly);
check('HERO: 0 data-only rows — the W124-B4 demand set + the W128 factory payload gate (every row carries a payload; the sfxId 4658 song-class row registers like every other line)',
  dataOnlyRows.length === 0 && vs.rows.some(r => r.sfxId === 4658),
  JSON.stringify(dataOnlyRows.map(r => r.sfxId)));
const g4149 = vs.rows.find(r => r.sfxId === 4149);
check('HERO: the Sfx_XaAudio53 line (xaIdx 53) takes the Sd_SeVolumeGet branch — W117 serial gain 82/128 = 0.640625',
  g4149 && Math.abs(g4149.gain - 0.640625) < 1e-9,
  `gain ${g4149 && g4149.gain}`);
const noteH = await p1.evaluate(() => document.getElementById('model-note').textContent);
check('HERO: the status line carries the payload census ("voices: 132 lines")',
  /voices: 132 lines/.test(noteH), JSON.stringify(noteH));
const uiH = await p1.evaluate(() => ({
  nRows: document.querySelectorAll('#voices-list .voice-row').length,
  nDataOnly: document.querySelectorAll('#voices-list .voice-row.dataonly').length
}));
check('HERO: the panel lists all 132 rows (the W124-B4 demand set)',
  uiH.nRows === 132 && uiH.nDataOnly === 0,
  JSON.stringify(uiH));

/* the HERO decode proof on the small 4177 line (27 sectors) */
vs = await p1.evaluate(() => window.__camtrack.voicesState());
const i4177 = vs.rows.findIndex(r => r.sfxId === 4177);
dec = await p1.evaluate(i => window.__camtrack.decodeXaVoice(i), i4177);
console.log('HERO decodeXaVoice(4177):', JSON.stringify({
  sfxId: dec.sfxId, sectors: dec.sectors, frames: dec.frames,
  nativeMatches: dec.nativeMatches, nativeTotal: dec.nativeTotal,
  wav44Matches: dec.wav44Matches, wav44Total: dec.wav44Total
}));
check('decode law: the HERO 4177 line byte-matches BOTH embedded twins',
  dec.nativeMatches === dec.nativeTotal && dec.nativeTotal === 108864 &&
  dec.wav44Matches === dec.wav44Total && dec.wav44Total === 127008,
  `native ${dec.nativeMatches}/${dec.nativeTotal} wav44 ${dec.wav44Matches}/${dec.wav44Total}`);

/* ===== 5. a HERO line plays too (the walk on the second chara GLB) ======== */
const i4150 = vs.rows.findIndex(r => r.sfxId === 4150);
await p1.evaluate(i => window.__camtrack.playVoice(i), i4150);
await p1.waitForFunction(i => {
  const v = window.__camtrack.voicesState();
  return v.live && v.live.sfxId === 4150;
}, i4150);
vs = await p1.evaluate(() => window.__camtrack.voicesState());
check('HERO: a dialog line plays through the same chain (sfxId 4150 live)',
  vs.live && vs.live.sfxId === 4150 && vs.live.pos >= 0,
  JSON.stringify(vs.live));
await p1.close();

check('NO page errors / NO console errors (all pages)', allErrors.length === 0, allErrors.join(' | '));

await browser.close();
const nPass = results.filter(r => r[1]).length;
console.log(`\nchara voices audit: ${nPass}/${results.length} PASS`);
process.exit(nPass === results.length ? 0 : 1);
