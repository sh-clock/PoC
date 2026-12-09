#!/usr/bin/env node
/* W87-H: the v13 env / weather round-trip through the REAL editor import +
 * export, then the C engine parses BOTH files — the env/weather boot
 * printouts must be identical (import -> export -> engine parse identical).
 *
 * The hostile values are written as RAW TEXT (JSON.stringify(1e999) ===
 * 'null' — the JS writer can never emit a non-finite, so a hostile camdat
 * is by definition HAND-WRITTEN; the file keeps the literal 1e999 and the
 * browser's JSON.parse yields Infinity exactly like the C's strtod).
 *
 * Cases:
 *  A. hostile env VALUES (right types, out-of-range) — export clamps,
 *     engine parses both identically.
 *  B. hostile env TYPES (wrong types everywhere) — export drops the
 *     ill-typed fields, engine parses both identically.
 *  C. hostile TRACK-level weatherTarget 1e999 (raw text) — the editor's
 *     sanitizeTrack DROPS it (isFinite, camtrack.html:7314) so the track
 *     inherits the model env; the re-export must be engine-identical to a
 *     hand-written clean equivalent. The ORIGINAL (raw 1e999) is the known
 *     W86-d-class ENGINE gap (the C's JV_NUM gate lacks the isfinite the
 *     fixCam parse got — sh1_camdat.c:261-270 vs :283-287): the C takes
 *     ToInt32(inf)=0 and boots D0B18(0) weather-NONE, overriding the
 *     authored env weather. That divergence is checked, reported, and
 *     must be EXACTLY the one known class (anything else = a new bug).
 *  D. env-level weatherTarget 1e999 (raw text) — BOTH sides take 0
 *     (the editor's sanitizeEnv has no isFinite: Infinity|0 = 0, the C's
 *     jint32(inf) = 0) — PARITY holds; the export carries 0 and both
 *     files boot the same weather.                                    */
import { chromium } from 'playwright';
import { spawnSync } from 'child_process';
import { readFileSync, writeFileSync } from 'fs';
import { tmpdir } from 'os';
import { join, dirname, resolve } from 'path';
import { fileURLToPath } from 'url';

const here = dirname(fileURLToPath(import.meta.url));
const HTML = 'file://' + resolve(process.argv[2] ?? join(here, '../tools/camtrack.html'));
const BIN = resolve(process.argv[3] ?? join(here, '../fog_poc'));
const GLB = resolve(process.argv[4] ?? join(here, '../glbs_v33/ER0201.glb'));

const results = [];
function check(name, ok, detail = '') {
  results.push([name, ok, detail]);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? ' — ' + detail : ''}`);
}

/* the engine's env/weather boot printout, path-normalized (the camdat
 * banner names the file — normalized away; everything else must match) */
function engineEnvOut(f) {
  const r = spawnSync(BIN, ['--glb', GLB, '--camdat', f, '--track', '0', '--shot', 't=0.1'],
    { encoding: 'utf8' });
  return { status: r.status, out: (r.stdout || '').split('\n')
    .filter(l => /v2 env:|\[weather\]|bootWeather|Particle_EnvironmentSet|D0B18/.test(l))
    .map(l => l.replace(f, '<camdat>')).join('\n') };
}

const CASES = {
  /* A: right types, out-of-range values (the clamp twin) */
  w87h_env_values: JSON.stringify({
    format: 'camdat', version: 1, generatedBy: 'W87-H env values',
    models: [{
      file: 'ER0201.glb', fogon: false, nighton: false, flashlighton: false,
      env: { pair: [3, 4], weatherTarget: 5, bootWeather: 2, lensFlare: 3,
             flashlightOn: true, psxWobble: false, dither: true, particles: false,
             engine: true, animsDemo: true, dayEnv: 6, nightEnv: 7 },
      tracks: [{ id: 't1', type: 'fixed', name: 'values', enabled: true, fovDeg: 60,
                 position: [10, 2, -10] }]
    }]
  }, null, 1),
  /* B: wrong types everywhere the schema has fields */
  w87h_env_types: JSON.stringify({
    format: 'camdat', version: 1, generatedBy: 'W87-H env types',
    models: [{
      file: 'ER0201.glb', fogon: false, nighton: false, flashlighton: false,
      env: { pair: [3, 4, 5], weatherTarget: 'x', bootWeather: [1], lensFlare: true,
             flashlightOn: 'on', psxWobble: 1, dither: null, particles: 0,
             engine: 'true', animsDemo: 1.5, dayEnv: -3, nightEnv: 999 },
      tracks: [{ id: 't1', type: 'fixed', name: 'types', enabled: true, fovDeg: 60,
                 position: [10, 2, -10] }]
    }]
  }, null, 1),
  /* C: TRACK-level 1e999 (RAW — JSON.stringify would null it) */
  w87h_track_wt_inf: `{"format":"camdat","version":1,"generatedBy":"W87-H track wt inf",
 "models":[{"file":"ER0201.glb","fogon":false,"nighton":false,"flashlighton":false,
  "env":{"pair":[3,4],"weatherTarget":5,"bootWeather":2},
  "tracks":[{"id":"t1","type":"fixed","name":"wt 1e999","enabled":true,"fovDeg":60,
             "position":[10,2,-10],"weatherTarget":1e999},
            {"id":"t2","type":"fixed","name":"wt 7","enabled":true,"fovDeg":60,
             "position":[10,2,-10],"weatherTarget":7}]}]}`,
  /* C's clean twin: t1 with NO weatherTarget (what the editor exports) */
  w87h_track_wt_clean: `{"format":"camdat","version":1,"generatedBy":"W87-H track wt clean",
 "models":[{"file":"ER0201.glb","fogon":false,"nighton":false,"flashlighton":false,
  "env":{"pair":[3,4],"weatherTarget":5,"bootWeather":2},
  "tracks":[{"id":"t1","type":"fixed","name":"wt 1e999","enabled":true,"fovDeg":60,
             "position":[10,2,-10]},
            {"id":"t2","type":"fixed","name":"wt 7","enabled":true,"fovDeg":60,
             "position":[10,2,-10],"weatherTarget":7}]}]}`,
  /* D: ENV-level 1e999 (RAW) — both sides take 0 (parity) */
  w87h_env_wt_inf: `{"format":"camdat","version":1,"generatedBy":"W87-H env wt inf",
 "models":[{"file":"ER0201.glb","fogon":false,"nighton":false,"flashlighton":false,
  "env":{"pair":[3,4],"weatherTarget":1e999,"bootWeather":2},
  "tracks":[{"id":"t1","type":"fixed","name":"env wt inf","enabled":true,"fovDeg":60,
             "position":[10,2,-10]}]}]}`
};

/* write every case file FIRST (the gap check below reads the clean twin's
 * engine run — the file must exist before any case's engine compare) */
for (const [src, text] of Object.entries(CASES)) {
  writeFileSync(join(tmpdir(), src + '.json'), text);
}

for (const [src, text] of Object.entries(CASES)) {
  const path = join(tmpdir(), src + '.json');

  /* the editor round-trip (the real #file-json path) for the hostile cases */
  const browser = await chromium.launch();
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(String(e)));
  await page.goto(HTML);
  await page.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
  await page.setInputFiles('#file-json', path);
  await page.waitForSelector('#modal-root.show', { timeout: 10000 }).catch(() => {});
  await page.waitForTimeout(200);
  await page.evaluate(() => {
    const b = document.querySelector('#modal-root.show #modal-foot .btn.primary');
    if (b) b.click();
  });
  await page.waitForTimeout(400);
  const doc = await page.evaluate('window.__camtrack.doc');
  const outPath = join(tmpdir(), 'w87h_reexport_' + src + '.json');
  writeFileSync(outPath, JSON.stringify(doc, null, 1));
  const expModel = doc.models.find(m => m.file === 'ER0201.glb');
  console.log('[' + src + '] env:', JSON.stringify(expModel.env),
    ' track wt:', JSON.stringify(expModel.tracks.map(t => t.weatherTarget)));
  check(src + ': import is clean (no page errors)', errors.length === 0, errors.join(' | '));
  await browser.close();

  const a = engineEnvOut(path), b = engineEnvOut(outPath);
  if (src !== 'w87h_track_wt_inf') {
    /* the parity gate: the ORIGINAL and the RE-EXPORT boot identically */
    check(src + ': import -> export -> engine parse identical',
      a.status === 0 && b.status === 0 && a.out === b.out,
      `\n  A: ${a.out.replace(/\n/g, ' | ')}\n  B: ${b.out.replace(/\n/g, ' | ')}`);
  } else {
    /* the known engine gap: the C takes the raw 1e999 (D0B18(0) armed,
     * overriding the env's 5) while the editor drops it — the re-export
     * must equal the CLEAN hand-written twin; the original's divergence
     * must be EXACTLY the known class (the D0B18(0) boot line).        */
    const clean = engineEnvOut(join(tmpdir(), 'w87h_track_wt_clean.json'));
    check(src + ': the editor DROPPED the non-finite track wt (export == clean twin)',
      b.out === clean.out,
      `\n  B: ${b.out.replace(/\n/g, ' | ')}\n  C: ${clean.out.replace(/\n/g, ' | ')}`);
    check(src + ': the re-export kept t2\'s finite wt 7 (index-1 check)',
      expModel.tracks[1].weatherTarget === 7, JSON.stringify(expModel.tracks[1].weatherTarget));
    const gapKnown = /D0B18\(0\) — sine cross-fade armed/.test(a.out) &&
                     !/D0B18\(0\)/.test(b.out);
    console.log(`  [known engine gap] original: ${a.out.includes('D0B18(0)') ?
      'the C armed D0B18(0) weather-NONE (ToInt32(inf)=0) — REAL-BUT-UNFIXED-1' : 'no'}`);
    check(src + ': the original vs re-export divergence is EXACTLY the known ' +
      'W86-d-class engine gap (the C\'s missing isfinite, sh1_camdat.c:261-270)', gapKnown,
      a.out.includes('D0B18(0)') ? 'original armed D0B18(0); re-export did not (correct)' :
      'original did NOT arm — the engine gap may have been fixed upstream!');
  }
}
const nPass = results.filter(r => r[1]).length;
console.log(`\nenv round-trip: ${nPass}/${results.length} PASS`);
process.exit(nPass === results.length ? 0 : 1);
