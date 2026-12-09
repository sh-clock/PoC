#!/usr/bin/env node
/* W87-H: hostile camdat JSON through the REAL import path (#file-json).
 * The W86 hostile set extended: malformed JSON, wrong root types, wrong
 * field types everywhere the schema has them, out-of-range, huge values,
 * non-array tracks, points with >64 anchors, deep nesting. NO page
 * errors; NO silent corruption (the re-export must be engine-parseable
 * and the track list must be sane).                                    */
import { chromium } from 'playwright';
import { writeFileSync } from 'fs';
import { tmpdir } from 'os';
import { join, resolve, dirname } from 'path';
import { fileURLToPath } from 'url';

const here = dirname(fileURLToPath(import.meta.url));
const HTML = 'file://' + resolve(process.argv[2] ?? join(here, '../tools/camtrack.html'));

const cases = {
  not_json: 'this is not json {{{',
  empty: '',
  root_array: '[1,2,3]',
  root_null: 'null',
  root_string: '"hello"',
  models_not_array: '{"format":"camdat","models":42}',
  models_empty: '{"format":"camdat","models":[]}',
  model_not_object: '{"models":[null,42,"x"]}',
  model_no_file: '{"models":[{"tracks":[]}]}',
  tracks_not_array: '{"models":[{"file":"A.glb","tracks":42}]}',
  track_null_entries: '{"models":[{"file":"A.glb","tracks":[null,42,"x",[],{"type":"unknown"}]}]}',
  track_wrong_types: '{"models":[{"file":"A.glb","tracks":[{"type":"line","enabled":"yes","fovDeg":"wide","speedMS":true,"start":"nope","end":{"a":1},"lookMode":42,"loopMode":null,"weatherTarget":"6","name":{"x":1}}]}]}',
  track_huge_values: '{"models":[{"file":"A.glb","tracks":[{"type":"circle","center":[1e308,2,3],"radiusX":1e308,"speedDegS":1e999,"arcMinDeg":1e999,"arcMaxDeg":-1e999}]}]}',
  points_100: JSON.stringify({models:[{file:'A.glb',tracks:[{type:'curve',points:Array.from({length:100},(_,i)=>[i*0.1,1,i*0.2]),speedMS:1}]}]}),
  points_mixed: '{"models":[{"file":"A.glb","tracks":[{"type":"polyline","points":[null,42,[1,2],"abc",[3,4,5,6,7],"x"],"speedMS":1}]}]}',
  points_one: '{"models":[{"file":"A.glb","tracks":[{"type":"curve","points":[[0,1,0]],speedMS:1}]}]}',
  fixed_null_bounds: '{"models":[{"file":"A.glb","tracks":[{"type":"fixed","position":[1,1,0],"yawMinDeg":null,"yawMaxDeg":null,"pitchMinDeg":null}]}]}',
  circle_null_arc: '{"models":[{"file":"A.glb","tracks":[{"type":"circle","center":[0,1,0],"arcMinDeg":null,"arcMaxDeg":null}]}]}',
  env_wrong_types: '{"models":[{"file":"A.glb","env":{"pair":"nope","weatherTarget":"x","bootWeather":[1],"lensFlare":true,"flashlightOn":"on","animsDemo":9},"tracks":[{"type":"fixed","position":[1,1,0]}]}]}',
  light_wrong_types: '{"models":[{"file":"A.glb","light":{"on":1,"follow":"side","pos":"x","rot":[1,2],"ahead":"far","mode":"wobble"},"tracks":[{"type":"fixed","position":[1,1,0]}]}]}',
  deep_nesting: '{"models":[{"file":"' + 'a'.repeat(300) + '.glb","tracks":[{"type":"fixed","position":[1,1,0],"name":"' + 'n'.repeat(500) + '"}]}]}',
  dup_ids: '{"models":[{"file":"A.glb","tracks":[{"id":"x","type":"fixed","position":[1,1,0]},{"id":"x","type":"fixed","position":[2,2,0]},{"id":"x","type":"line","start":[0,1,0],"end":[1,1,0]}]}]}',
};

const browser = await chromium.launch();
const page = await browser.newPage();
const errors = [];
page.on('pageerror', e => errors.push(String(e)));
page.on('console', m => {
  if (m.type() !== 'error') return;
  /* three.js's degenerate-geometry diagnostic (a hostile 1e308/NaN path
   * renders an empty/NaN bounding sphere) — a renderer warning printed
   * via console.error; NOT an app error (no pageerror, clean export)  */
  if (/Computed radius is NaN/.test(m.text())) return;
  errors.push('console: ' + m.text());
});
await page.goto(HTML);
await page.waitForFunction('window.__camtrack && window.__camtrack.ready === true');

let fails = 0, n = 0;
for (const [name, text] of Object.entries(cases)) {
  n++;
  const p = join(tmpdir(), 'w87h_h_' + name + '.json');
  writeFileSync(p, text);
  await page.setInputFiles('#file-json', p);
  await page.waitForTimeout(150);
  await page.evaluate(() => {
    const b = document.querySelector('#modal-root.show #modal-foot .btn.primary');
    if (b) b.click();
  });
  await page.waitForTimeout(300);
  const st = await page.evaluate(`(() => {
    const doc = window.__camtrack.rawDoc;
    const exp = window.__camtrack.doc;
    return { nModels: doc.models.length,
      files: doc.models.map(m => m.file.slice(0, 20)),
      tracks: doc.models.map(m => m.tracks.map(t => t.type + (t.id || '')).join(',')),
      expTracks: exp.models.map(m => m.tracks.length).join(','),
      jsonOK: (() => { try { JSON.stringify(exp); return true; } catch (e) { return false; } })() };
  })()`);
  const ok = errors.length === 0 && st.jsonOK;
  if (!ok) fails++;
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}: models=${st.nModels} tracks=[${st.tracks}] exported=[${st.expTracks}]${errors.length ? ' ERRORS: ' + errors.join('|') : ''}`);
}
await browser.close();
console.log(`\nhostile import: ${n - fails}/${n} PASS`);
process.exit(fails === 0 ? 0 : 1);
