#!/usr/bin/env node
/* camtrack_w127_roombed_audit.mjs — W127: the ambient room-bed recognition
 * gate for the camtrack JS twin (the "recognised by all players" law).
 *
 * THE OWNER'S LAW (verbatim): "...The ipd2gltf ripper should embed this
 * audio into the EXTRAs field of the gltf generated. This should be
 * recognised by all players. The audio should be stored in a format that
 * is as close to the original ps1 format as possible."
 *
 * THE W127 EMISSION the twin must recognize (tools/ipd2gltf.py _room_bgm):
 *   scenes[0].extras.SH1X.audio = {
 *     schema "w95-audio-1", src{...}, bed[...voices[...wav+vagBytes]],
 *     vab{...vabBytes},          <- W118: the whole ambient .VAB bank
 *     bgm: { schema "w99-bgm-1", src{...layerChannels/layerFlags},
 *            events[...], vags[...],            <- W99-G1 (the consumers')
 *            kdt{...kdtBytes}, vab{...vabBytes} <- W127: the RAW PS1
 *                                                    MUSIC FORM (additive
 *                                                    under the same schema)
 *     } }
 * The camtrack readers (sh1xAudioFromExtras / sh1xBgmFromExtras) consume
 * the KNOWN keys only — the W127 raw blocks ride BESIDE them. This gate
 * drives the REAL editor (the file input, exactly like a user) on a GLB
 * converted FRESH by the W127 ripper and proves the twin still:
 *   - parses the ambient bed rows with their lossless WAV payloads (the
 *     SPU playback rate law 44100*pitch/0x1000, the sustain loop, the
 *     SdUtKeyOnV gain) and PLAYS them (the bed armed, the live sources);
 *   - parses + runs the KDT BGM ledger (the events walk ON, the B.KDT
 *     song with its 6709 timed rows, the layer law with [0]);
 *   - surfaces the audio note line ("audio: bed 2x ..." · "bgm B.KDT");
 *   - does it all with 0 page errors / 0 console errors (the additive
 *     raw blocks never break the parse).
 *
 * The conversion is the ZERO-FLAG form (the W127 default game rip
 * directory law): the ripper runs with NO --input and $SH1_RIP_ROOT set,
 * exactly like tools/tests/ambient_roombed_test.py section A.
 *
 * usage: node camtrack_w127_roombed_audit.mjs
 *   (needs playwright + the rip: $SH1_RIP_ROOT or ../../sh1_assets or
 *    /home/z/my-project/sh1_assets — BG/THRF905.IPD + SND/)
 * exit:  0 all PASS, 1 any FAIL, 2 environment SKIP (no rip/node modules)
 */
import { chromium } from 'playwright';
import { join, resolve, dirname } from 'path';
import { fileURLToPath } from 'url';
import { existsSync, mkdirSync, rmSync } from 'fs';
import { spawnSync } from 'child_process';

const here = dirname(fileURLToPath(import.meta.url));
const REPO = resolve(here, '../..');
const HTML = 'file://' + join(REPO, 'tools', 'camtrack.html');
const RIPPER = join(REPO, 'tools', 'ipd2gltf.py');
const PROBE = 'THRF905';

/* the rip root (the ambient_roombed_test.py find_rip law) */
function findRip() {
  for (const c of [process.env.SH1_RIP_ROOT,
                   join(REPO, '..', 'sh1_assets'),
                   '/home/z/my-project/sh1_assets']) {
    if (c && existsSync(join(c, 'BG', PROBE + '.IPD'))) return resolve(c);
  }
  return null;
}

const results = [];
function check(name, ok, detail = '') {
  results.push([name, ok, detail]);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? ' — ' + detail : ''}`);
  return ok;
}
const allErrors = [];

async function main() {
  const rip = findRip();
  if (!rip) {
    console.log('SKIP: no rip carrying BG/' + PROBE + '.IPD (set $SH1_RIP_ROOT)');
    process.exit(2);
  }
  const tmp = join(here, '.w127_roombed_tmp');
  rmSync(tmp, { recursive: true, force: true });
  mkdirSync(tmp, { recursive: true });

  /* ---- 1. the FRESH zero-flag W127 conversion (the default rip dir) -- */
  const conv = spawnSync('python3',
    // W155 log law: -v = the INFO milestones this audit asserts on
    [RIPPER, '-v', '--rooms', PROBE, '--output', join(tmp, 'out', 'glbs_all')],
    { cwd: tmp, env: { ...process.env, SH1_RIP_ROOT: rip },
      encoding: 'utf8', timeout: 900000 });
  const clog = (conv.stdout || '') + (conv.stderr || '');
  check('A the fresh zero-flag ripper conversion (exit 0)',
        conv.status === 0, `rc=${conv.status}`);
  check('A the W127 default --input logged the standard rip dir',
        clog.includes('W127 default --input:') && clog.includes(rip));
  const glb = join(tmp, 'out', 'glbs_all', PROBE + '.glb');
  check('A the fresh W127-emission GLB written', existsSync(glb), glb);
  if (!existsSync(glb)) process.exit(1);

  /* ---- 2. the twin reads it (the REAL editor, the file input) ------- */
  const browser = await chromium.launch();
  const page = await browser.newPage();
  page.on('pageerror', e => allErrors.push('page: ' + String(e)));
  page.on('console', m => { if (m.type() === 'error') allErrors.push('console: ' + m.text()); });
  await page.goto(HTML);
  await page.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
  await page.setInputFiles('#file-gltf', glb);
  await page.waitForFunction('window.__camtrack.loadedFiles.length === 1');

  /* the ambient bed: the parse + the boot play (the C's own reference
   * numbers on the same rows — the wheelchair creak vag 9 @ 9819 Hz,
   * loop [112,12768), the SdUtKeyOnV gain; the drone vag 5 @ 1680 Hz) */
  const aud = await page.evaluate('window.__camtrack.audioState()');
  console.log('audioState:', JSON.stringify(
    { rows: aud.rows, voices: aud.voices, playable: aud.playable,
      playing: aud.playing, liveSources: aud.liveSources, vab: aud.vab }));
  check('B the ambient bed parsed: 2 rows / 2 voices (the W115 table rows)',
        aud.rows === 2 && aud.voices === 2, `rows=${aud.rows} voices=${aud.voices}`);
  check('B both rows playable at boot (the !EventFlag conditions)',
        aud.playable === 2, `playable=${aud.playable}`);
  const v0 = (aud.bed[0] || {}).voices || [];
  const v1 = (aud.bed[1] || {}).voices || [];
  check('B the wheelchair creak voice: rate 9819Hz, loop [112,12768), '
        + 'sustain, gain 0.95385 (the raw SdUtKeyOnV 0.96142 x the W122 '
        + 'volumeMin base term 126/127 — the creak row carries volumeMin 0 '
        + 'and the descriptive-string `volume` takes the jnum default 1.0; '
        + 'the C applies the factors at sh1_audio.c:973/:1012-1029)',
        v0.length === 1 && v0[0].rate === 9819 && v0[0].loopStart === 112 &&
        v0[0].loopEnd === 12768 && v0[0].sustain === true &&
        Math.abs(v0[0].gain - 0.96142 * 126 / 127) < 1e-5,
        v0.length ? `rate=${v0[0].rate} loop=${v0[0].loopStart}..${v0[0].loopEnd} gain=${v0[0].gain}` : 'no voice');
  check('B the alley drone voice: rate 1680Hz, loop [84,27776)',
        v1.length === 1 && v1[0].rate === 1680 && v1[0].loopStart === 84 &&
        v1[0].loopEnd === 27776,
        v1.length ? `rate=${v1[0].rate} loop=${v1[0].loopStart}..${v1[0].loopEnd}` : 'no voice');
  check('B the ambient bank identity (audio.src.vab — the W118 bank name)',
        aud.vab === 'MEP000.VAB', aud.vab);
  check('B the bed is PLAYING (armed) with the live sources',
        aud.playing === true && aud.liveSources >= 1,
        `playing=${aud.playing} live=${aud.liveSources}`);

  /* the KDT BGM ledger: the events walk ON (the W127 raw kdt/vab blocks
   * ride beside the consumed events[]/vags[] — additive, never a break) */
  const bgm = await page.evaluate('window.__camtrack.bgmState()');
  console.log('bgmState:', JSON.stringify(
    { on: bgm.on, live: bgm.live.length,
      layer: bgm.layer ? { law: bgm.layer.law, targets: bgm.layer.targets } : null }));
  check('C the KDT BGM walk ON (the timed rows recognized + running)',
        bgm.on === true, `on=${bgm.on}`);
  check('C the layer law armed with the [0] flag target (the master fade)',
        !!(bgm.layer && bgm.layer.law && bgm.layer.targets &&
           bgm.layer.targets[0] === 1),
        bgm.layer ? `law=${bgm.layer.law} targets=${JSON.stringify(bgm.layer.targets)}` : 'no layer');

  /* the room info line carries the bed + the BGM (the recognition
   * surface the user sees) */
  const bodyText = await page.evaluate('document.body.textContent');
  check('C the room info line: "audio: bed 2x" + "bgm B.KDT" notes',
        /audio: bed 2x/.test(bodyText) && /bgm B\.KDT \d+ note/.test(bodyText));

  /* the walk fires notes (the ledger grows over a second of runtime) */
  await page.waitForTimeout(1500);
  const bgm2 = await page.evaluate('window.__camtrack.bgmState()');
  check('C the BGM walk fires its note voices (live ledger entries)',
        bgm2.live.length > 0, `live=${bgm2.live.length}`);

  check('D 0 page errors / 0 console errors (the additive raw blocks '
        + 'never break the parse)', allErrors.length === 0,
        allErrors.slice(0, 3).join(' | '));

  await browser.close();
  rmSync(tmp, { recursive: true, force: true });
}

try { await main(); } catch (e) { console.error('FATAL', e); process.exit(1); }
const bad = results.filter(r => !r[1]);
if (bad.length) {
  console.log(`\ncamtrack W127 roombed: FAIL (${bad.length}/${results.length})`);
  process.exit(1);
}
console.log(`\ncamtrack W127 roombed: PASS (${results.length}/${results.length})`);
