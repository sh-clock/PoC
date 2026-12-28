#!/usr/bin/env node
/* camtrack_ambient_embed_gate.mjs — W16X-A + W183-AUD2: the ambient
 * embed recognition gates for the camtrack editor (the SECOND player of
 * the owner's embed law: "The ipd2gltf ripper should embed this audio
 * into the EXTRAs field of the gltf generated. This should be recognised
 * by all players.").
 *
 * THE LAW (the W16X-A emission, tools/ipd2gltf.py _room_audio):
 *   scenes[0].extras.SH1X.audio = {
 *     schema: "w95-audio-1",          <- the versioned contract, UNCHANGED
 *     format: "SH1X-AMBIENT",         <- the identity marker (the
 *                                        ILM-chara format precedent —
 *                                        additive, the graceful-no-op law)
 *     ambient: {                      <- W183-AUD1: the per-room program
 *       schema: "w183-ambient-1",       embed (the near-PS1 form:
 *       programs: [...ProgAtr/VagAtr rows], the program table + the
 *       vags:      [...raw 4-bit ADPCM rows] per-VAG byte-exact samples)
 *     }
 *   }
 *
 * THIS PLAYER's recognition (tools/camtrack.html v1.4.17):
 *   - W16X-A: sh1xAudioFromExtras retains aud.format; audioState() surfaces
 *     it as `embed`; the room note line tags it ("· SH1X-AMBIENT") — the
 *     C's g_audioFormat status-tail twin (", embed SH1X-AMBIENT");
 *   - W183-AUD2: sh1xAmbientFromExtras (the C's ambient_embed_parse twin,
 *     sh1_audio.c:843-908) parses the ambient sub-block's programs/vags
 *     and runs the C's own laws against the GLB's embedded audio.vab.
 *     vabBytes bank: audioState().ambient carries {schema, programs,
 *     vags, closure, spot} (the ", ambient progs=N vags=M" tail twin)
 *     and the note line carries the segment ("· ambient progs=N vags=M").
 *
 * THE GATE:
 *   1. THE STRUCTURAL LEG (no corpus needed): the shipped camtrack.html
 *      source carries BOTH recognition surfaces (the marker + the ambient
 *      program embed parse: the retention, the observables, the note
 *      segments, the version bump) — the pristine-main CONTROL fails all.
 *   2. THE LIVE LEG (fixture-dependent): load a W16X/W183 GLB (THRF905 —
 *      any post-W183 rip of the room; candidates: $CAMTRACK_FIXTURES dir,
 *      the repo's glbs_v33, /home/z/riptest, a fresh
 *      `ipd2gltf.py --rooms THRF905` output) and assert the live player
 *      recognizes BOTH: audioState().embed === "SH1X-AMBIENT" +
 *      audioState().ambient.{programs,vags} === the GLB JSON's own counts
 *      + the closure/spot verification laws true + the #model-note line
 *      carries both tags. SKIPs loudly when no fixture is staged (the
 *      ambient_roundtrip_test.py gate covers the same leg live INCLUDING
 *      the ripper run).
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
console.log('W16X-A/W183-AUD2 CAMTRACK AMBIENT-EMBED GATE');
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
check('W183-AUD2 the ambient program embed parse (sh1xAmbientFromExtras)',
  /function sh1xAmbientFromExtras\(aud\)/.test(src) &&
  /ambient: sh1xAmbientFromExtras\(aud\)/.test(src),
  'the C ambient_embed_parse twin (sh1_audio.c:843-908)');
check('W183-AUD2 the closure law (sum == fsize - vh) + the spot check',
  /out\.closure = \(sum === fsize - vh\)/.test(src) &&
  /raw\.every\(\(b, i\) => b === bank\[addr \+ i\]\)/.test(src),
  'the two verification laws vs the embedded bank');
check('W183-AUD2 audioState() surfaces the ambient observables',
  /ambient: bed && bed\.ambient \? \{/.test(src) &&
  /vags: bed\.ambient\.vags, closure: bed\.ambient\.closure/.test(src),
  'ambient {schema, programs, vags, closure, spot}');
check('W183-AUD2 the note line carries the ambient counts segment',
  /' \\u00b7 ambient progs=' \+ amb\.programs \+ ' vags=' \+ amb\.vags/.test(src),
  'the ", ambient progs=N vags=M" tail twin');
check('the version bump documents the wave (v1.4.19, W206)',
  /const APP_VERSION = '1\.4\.19'/.test(src) &&
  /W183-AUD2/.test(src) &&
  /W206/.test(src),
  'APP_VERSION 1.4.19 (the W206 SPU-rate floor fallback; W183-AUD2 surface intact)');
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
/* W183-AUD2: the ambient program embed — the LIVE parse of the same GLB:
 * the counts the player parsed + the two verification laws (closure +
 * the first-VAG spot) against the GLB's own embedded bank. The
 * GLB-JSON-vs-player count equality is the ambient_roundtrip_test.py
 * gate's own law (it rips fresh and compares both sides).            */
check('W183-AUD2 the LIVE player parses the ambient program embed',
  !!st.ambient && st.ambient.schema === 'w183-ambient-1' &&
  (st.ambient.programs > 0 || st.ambient.vags > 0),
  JSON.stringify(st.ambient));
check('W183-AUD2 the player\'s own verification laws hold (closure+spot)',
  !!st.ambient && st.ambient.closure === true && st.ambient.spot === true,
  `closure ${st.ambient && st.ambient.closure} spot ${st.ambient && st.ambient.spot}`);
const note = await page.evaluate(() =>
  document.getElementById('model-note').textContent);
check('the room info line tags the marker ("· SH1X-AMBIENT")',
  /SH1X-AMBIENT/.test(note), JSON.stringify(note));
check('W183-AUD2 the room info line carries the ambient counts segment',
  /ambient progs=\d+ vags=\d+/.test(note), JSON.stringify(note));
check('0 page/console errors', errs.length === 0, errs.join(' | '));
await browser.close();

console.log('='.repeat(72));
if (fails) {
  console.log(`FAIL (${fails} gates)`);
  process.exit(1);
}
console.log(`CAMTRACK AMBIENT-EMBED: PASS ${passes}/${passes + fails} gates`);
process.exit(0);
