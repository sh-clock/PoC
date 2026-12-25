#!/usr/bin/env node
/* camtrack_ambient_embed_gate.mjs — W16X-A: the SH1X-AMBIENT schema
 * recognition gate for the camtrack editor (the SECOND player of the
 * owner's embed law: "The ipd2gltf ripper should embed this audio into
 * the EXTRAs field of the gltf generated. This should be recognised by
 * all players.").
 *
 * THE LAW (the W16X-A emission, tools/ipd2gltf.py _room_audio):
 *   scenes[0].extras.SH1X.audio = {
 *     schema: "w95-audio-1",          <- the versioned contract, UNCHANGED
 *     format: "SH1X-AMBIENT",         <- the NEW identity marker (the
 *                                        ILM-chara format precedent — the
 *                                        chara GLB's extras carry
 *                                        format:"ILM-chara"; additive, the
 *                                        graceful-no-op law)
 *   }
 *
 * THIS PLAYER's recognition (tools/camtrack.html v1.4.16):
 *   - sh1xAudioFromExtras retains aud.format on the parsed bed record;
 *   - sh1xAudioState() surfaces it as `embed` (the law-proof observable);
 *   - the room note line tags it ("audio: bed 1x 9819Hz · SH1X-AMBIENT")
 *     — the C's g_audioFormat status-tail twin (sh1_audio_status's
 *     ", embed SH1X-AMBIENT", src/sh1_audio.c).
 *
 * THE GATE:
 *   1. THE STRUCTURAL LEG (no corpus needed): the shipped camtrack.html
 *      source carries the recognition surface (the retention, the
 *      observable, the note tag, the version bump) — the pristine-main
 *      CONTROL fails all four.
 *   2. THE LIVE LEG (fixture-dependent): load a W16X GLB (THRF905 — any
 *      post-W16X rip of the room; candidates: $CAMTRACK_FIXTURES dir,
 *      the repo's glbs_v33, /home/z/riptest, a fresh
 *      `ipd2gltf.py --rooms THRF905` output) and assert the live player
 *      recognizes the marker: audioState().embed === "SH1X-AMBIENT" +
 *      the #model-note line carries the tag. SKIPs loudly when no fixture
 *      is staged (the ambient_roombed_test.py gate covers the C player's
 *      leg live, including the ripper run).
 *
 * usage: node camtrack_ambient_embed_gate.mjs [camtrack.html]
 * exit:  0 all PASS (or the documented SKIP), 1 any FAIL
 */
import { readFileSync } from 'node:fs';
import { existsSync } from 'node:fs';
import { join } from 'node:path';

const HERE = import.meta.dirname;
const REPO = join(HERE, '..', '..');
const HTML = process.argv[2] || join(REPO, 'tools', 'camtrack.html');

let fails = 0, passes = 0;
function check(name, ok, note) {
  console.log(`  ${ok ? 'PASS' : 'FAIL'}  ${name}${note ? ' — ' + note : ''}`);
  if (ok) passes++; else { fails++; if (note) process.exitCode = 1; }
}

console.log('='.repeat(72));
console.log('W16X-A CAMTRACK AMBIENT-EMBED SCHEMA GATE');
console.log('='.repeat(72));

/* ---- 1. the structural leg (the shipped source carries the surface) -- */
const src = readFileSync(HTML, 'utf8');
check('the parse retains the embed marker (sh1xAudioFromExtras: format)',
  /format: \(typeof aud\.format === 'string'\) \? aud\.format : ''/.test(src),
  'the bed record keeps aud.format');
check('the observable: audioState() surfaces `embed`',
  /embed: bed \? \(bed\.format \|\| ''\) : ''/.test(src),
  'audioState().embed');
check('the note line tags the recognized marker',
  /const embedS = bed\.format \? ' \\u00b7 ' \+ bed\.format : '';/.test(src),
  'the room info line carries "· SH1X-AMBIENT"');
check('the version bump documents the wave (v1.4.16, W16X-A)',
  /const APP_VERSION = '1\.4\.16'/.test(src) &&
  /SH1X-AMBIENT/.test(src),
  'APP_VERSION 1.4.16');
if (fails) {
  /* the structural leg failed — the live leg cannot pass either; stop */
  console.log(`FAIL: the structural leg — the recognition surface is absent`);
  process.exit(1);
}

/* ---- 2. the live leg (a staged W16X GLB) ------------------------------- */
const FIXTURES = [];
if (process.env.CAMTRACK_FIXTURES) FIXTURES.push(process.env.CAMTRACK_FIXTURES);
FIXTURES.push(join(REPO, 'glbs_v33'));
FIXTURES.push('/home/z/riptest');
let FIX = null;
for (const d of FIXTURES) {
  const p = join(d, 'THRF905.glb');
  if (existsSync(p)) { FIX = p; break; }
}
if (!FIX) {
  console.log('  [SKIP] no THRF905.glb fixture staged (tried: ' +
    FIXTURES.join(', ') + ') — the live leg needs a post-W16X rip ' +
    '(python3 tools/ipd2gltf.py --rooms THRF905 --output DIR) or ' +
    '$CAMTRACK_FIXTURES; the ambient_roombed_test.py gate covers the ' +
    'ripper+player legs live');
  console.log('='.repeat(72));
  console.log(`CAMTRACK AMBIENT-EMBED: PASS ${passes}/${passes + fails}` +
    ' (structural) + SKIP (live — no fixture)');
  process.exit(0);
}

const { chromium } = await import('playwright');
const browser = await chromium.launch();
const page = await browser.newPage();
const errs = [];
page.on('pageerror', e => errs.push(String(e)));
page.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
await page.goto('file://' + HTML);
await page.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
await page.setInputFiles('#file-gltf', FIX);
await page.waitForFunction('window.__camtrack.loadedFiles.length === 1');
await page.waitForTimeout(1500);
const st = await page.evaluate(() => window.__camtrack.audioState());
check('the LIVE player recognizes the ambient embed (embed === "SH1X-AMBIENT")',
  st.embed === 'SH1X-AMBIENT', `embed ${JSON.stringify(st.embed)} (vab ${st.vab})`);
check('the schema contract intact on the same GLB (the bed still parses)',
  st.rows > 0 && st.voices > 0, `rows ${st.rows} voices ${st.voices}`);
const note = await page.evaluate(() =>
  document.getElementById('model-note').textContent);
check('the room info line tags the marker ("· SH1X-AMBIENT")',
  /SH1X-AMBIENT/.test(note), JSON.stringify(note));
check('0 page/console errors', errs.length === 0, errs.join(' | '));
await browser.close();

console.log('='.repeat(72));
if (fails) {
  console.log(`FAIL (${fails} gates)`);
  process.exit(1);
}
console.log(`CAMTRACK AMBIENT-EMBED: PASS ${passes}/${passes + fails} gates`);
process.exit(0);
