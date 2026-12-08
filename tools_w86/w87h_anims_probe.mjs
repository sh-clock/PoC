#!/usr/bin/env node
/* W87-H (aim 5): the anims wiring — the editor must play the SH1X
 * prop-anim block (fan/TV etc.). Load SPU0100 (fanArray FAN0_HID +
 * tvNoise REF_NEAR), create a track, PLAY it, and read the live driver
 * state via the app bridge: the fan blades + the TV state machine must
 * ADVANCE on the 30 Hz session grid (the engine's sh1x_anims_tick
 * semantics, sh1_tvnoise.c:471). Paused/no-track = frozen is the
 * documented editor-mode rule (v45 F-5).                                */
import { chromium } from 'playwright';
import { resolve, dirname, join } from 'path';
import { fileURLToPath } from 'url';

const here = dirname(fileURLToPath(import.meta.url));
const HTML = 'file://' + resolve(process.argv[2] ?? join(here, '../tools/camtrack.html'));
const GLB = resolve(process.argv[3] ?? join(here, '../glbs_v33/SPU0100.glb'));

const browser = await chromium.launch();
const page = await browser.newPage();
const errors = [];
page.on('pageerror', e => errors.push(String(e)));
await page.goto(HTML);
await page.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
await page.setInputFiles('#file-gltf', GLB);
await page.waitForFunction('window.__camtrack.activeFile === "SPU0100.glb"', { timeout: 20000 });
await page.waitForTimeout(300);

/* add a fixed track at the model center + PLAY */
await page.evaluate('window.__camtrack.addTrack("fixed")');
await page.waitForTimeout(200);
await page.keyboard.press('Space');   /* the global play shortcut */
await page.waitForTimeout(200);
const playing = await page.evaluate('window.__camtrack.playing');
console.log('playing:', playing);

const state = () => page.evaluate('window.__camtrack.sh1xDebugState()');
const s0 = await state();
await page.waitForTimeout(1500);
const s1 = await state();
console.log('t0 fanAng:', JSON.stringify(s0[0].fanAng.slice(0, 6)), 'tv ch:', s0[1].tv.ch, 'slot[0..3]:', s0[1].tv.slot.slice(0, 4));
console.log('t1 fanAng:', JSON.stringify(s1[0].fanAng.slice(0, 6)), 'tv ch:', s1[1].tv.ch, 'slot[0..3]:', s1[1].tv.slot.slice(0, 4));

let pass = 0, total = 0;
const check = (n, ok, d = '') => { total++; if (ok) pass++; console.log(`${ok ? 'PASS' : 'FAIL'}  ${n}${d ? ' — ' + d : ''}`); };
check('the fan (fanArray) driver is present', s0[0] && s0[0].object === 'FAN0_HID', s0[0] && s0[0].object);
check('the TV (tvNoise) driver is present', s0[1] && s0[1].object === 'REF_NEAR', s0[1] && s0[1].object);
const fanMoved = s1[0].fanAng.some(v => v !== 0);
check('the fan blades ADVANCED while playing', fanMoved, JSON.stringify(s1[0].fanAng.slice(0, 6)));
const tvAdv = JSON.stringify(s0[1].tv) !== JSON.stringify(s1[1].tv);
check('the TV state machine ADVANCED while playing', tvAdv,
  'slot ' + JSON.stringify(s1[1].tv.slot.slice(0, 4)) + ' t ' + JSON.stringify(s1[1].tv.t.slice(0, 4)));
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
