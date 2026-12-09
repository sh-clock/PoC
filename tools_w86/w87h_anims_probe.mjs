#!/usr/bin/env node
/* W87-H (aim 5): the anims wiring — the editor must play the SH1X
 * prop-anim block (fan/TV etc.). W87-V3 (post-corpus-refresh): the two
 * drivers live in TWO rooms now — SPU0100 carries the fanArray FAN0_HID
 * (MAP4_S02) and SPU0401 the tvNoise REF_NEAR (MAP4_S03, the TV room —
 * the audited _PROP_ANIMS catalog's own binding; the pre-df11aa7 SPU0100
 * additionally carried a v46-2-vintage REF_NEAR waterAdd entry the
 * current catalog does not emit, so the refreshed corpus splits them).
 * Load each room, create a track, PLAY it, and read the live driver
 * state via the app bridge: the fan blades + the TV state machine must
 * ADVANCE on the 30 Hz session grid (the engine's sh1x_anims_tick
 * semantics, sh1_tvnoise.c:471). Paused/no-track = frozen is the
 * documented editor-mode rule (v45 F-5).                                */
import { chromium } from 'playwright';
import { resolve, dirname, join } from 'path';
import { fileURLToPath } from 'url';

const here = dirname(fileURLToPath(import.meta.url));
const HTML = 'file://' + resolve(process.argv[2] ?? join(here, '../tools/camtrack.html'));
const FAN_GLB = resolve(process.argv[3] ?? join(here, '../glbs_v33/SPU0100.glb'));
const TV_GLB = resolve(process.argv[4] ?? join(here, '../glbs_v33/SPU0401.glb'));

const browser = await chromium.launch();
const page = await browser.newPage();
const errors = [];
page.on('pageerror', e => errors.push(String(e)));
await page.goto(HTML);
await page.waitForFunction('window.__camtrack && window.__camtrack.ready === true');

let pass = 0, total = 0;
const check = (n, ok, d = '') => { total++; if (ok) pass++; console.log(`${ok ? 'PASS' : 'FAIL'}  ${n}${d ? ' — ' + d : ''}`); };
const state = () => page.evaluate('window.__camtrack.sh1xDebugState()');

async function playRoom(glbPath, fileName) {
  await page.setInputFiles('#file-gltf', glbPath);
  await page.waitForFunction(`window.__camtrack.activeFile === "${fileName}"`, { timeout: 20000 });
  await page.waitForTimeout(300);
  await page.evaluate('window.__camtrack.addTrack("fixed")');
  await page.waitForTimeout(200);
  await page.keyboard.press('Space');   /* the global play shortcut */
  await page.waitForTimeout(200);
  return await page.evaluate('window.__camtrack.playing');
}

/* ---- room 1: SPU0100 — the fan (fanArray) ---- */
const playingFan = await playRoom(FAN_GLB, 'SPU0100.glb');
console.log('playing (SPU0100):', playingFan);
const f0 = await state();
await page.waitForTimeout(1500);
const f1 = await state();
console.log('t0 fanAng:', JSON.stringify(f0[0].fanAng.slice(0, 6)));
console.log('t1 fanAng:', JSON.stringify(f1[0].fanAng.slice(0, 6)));

check('the fan (fanArray) driver is present', f0[0] && f0[0].object === 'FAN0_HID', f0[0] && f0[0].object);
const fanMoved = f1[0].fanAng.some(v => v !== 0);
check('the fan blades ADVANCED while playing', fanMoved, JSON.stringify(f1[0].fanAng.slice(0, 6)));

/* paused: freeze is the documented rule (checked again after room 2) */
await page.keyboard.press('Space');
await page.waitForTimeout(200);

/* ---- room 2: SPU0401 — the TV (tvNoise) ---- */
const playingTv = await playRoom(TV_GLB, 'SPU0401.glb');
console.log('playing (SPU0401):', playingTv);
const t0 = await state();
await page.waitForTimeout(1500);
const t1 = await state();
console.log('t0 tv ch:', t0[0].tv.ch, 'slot[0..3]:', JSON.stringify(t0[0].tv.slot.slice(0, 4)));
console.log('t1 tv ch:', t1[0].tv.ch, 'slot[0..3]:', JSON.stringify(t1[0].tv.slot.slice(0, 4)));

check('the TV (tvNoise) driver is present', t0[0] && t0[0].object === 'REF_NEAR', t0[0] && t0[0].object);
const tvAdv = JSON.stringify(t0[0].tv) !== JSON.stringify(t1[0].tv);
check('the TV state machine ADVANCED while playing', tvAdv,
  'slot ' + JSON.stringify(t1[0].tv.slot.slice(0, 4)) + ' t ' + JSON.stringify(t1[0].tv.t.slice(0, 4)));
check('no page errors', errors.length === 0, errors.join(' | '));

/* paused: freeze is the documented rule */
await page.keyboard.press('Space');
await page.waitForTimeout(200);
const s2 = await state();
await page.waitForTimeout(600);
const s3 = await state();
check('paused: the driver state holds (the v45 F-5 rule)', JSON.stringify(s2) === JSON.stringify(s3));
console.log(`\nanims wiring: ${pass}/${total} PASS`);
await browser.close();
process.exit(pass === total ? 0 : 1);
