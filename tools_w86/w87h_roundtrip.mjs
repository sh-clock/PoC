#!/usr/bin/env node
/* W87-H: FULL camdat round-trip gate. camtest_tracks.json (all 8 track
 * types, all lookModes/loopModes) -> REAL editor import -> editor export
 * -> engine --cam-dump on BOTH files -> the CSVs must be identical
 * (import -> export -> engine parse -> identical behavior).            */
import { chromium } from 'playwright';
import { spawnSync } from 'child_process';
import { readFileSync, writeFileSync } from 'fs';
import { tmpdir } from 'os';
import { join, resolve, dirname } from 'path';
import { fileURLToPath } from 'url';

const here = dirname(fileURLToPath(import.meta.url));
const HTML = 'file://' + resolve(process.argv[2] ?? join(here, '../tools/camtrack.html'));
const BIN = resolve(process.argv[3] ?? join(here, '../fog_poc'));
const GLB = resolve(process.argv[4] ?? join(here, '../glbs_v33/THRF9FD.glb'));
const SRC = resolve(process.argv[5] ?? join(here, '../tools/tests/camtest_tracks.json'));

const browser = await chromium.launch();
const page = await browser.newPage();
const errors = [];
page.on('pageerror', e => errors.push(String(e)));
await page.goto(HTML);
await page.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
await page.setInputFiles('#file-json', SRC);
await page.waitForSelector('#modal-root.show', { timeout: 10000 }).catch(() => {});
await page.waitForTimeout(200);
const mbtn = await page.$('#modal-foot .btn.primary');
if (mbtn) await mbtn.click();
await page.waitForTimeout(600);
const doc = await page.evaluate('window.__camtrack.doc');
const outPath = join(tmpdir(), 'w87h_roundtrip_export.json');
writeFileSync(outPath, JSON.stringify(doc, null, 1));
await browser.close();

const N = doc.models[0].tracks.length;
let fails = 0;
for (let i = 0; i < N; i++) {
  const dump = f => {
    const out = '/tmp/w87h_rt_c' + i + '.csv';
    const r = spawnSync(BIN, ['--glb', GLB, '--camdat', f, '--track', String(i),
      '--cam-dump', out + ',400'], { encoding: 'utf8' });
    return { status: r.status, csv: r.status === 0 ? readFileSync(out, 'utf8') : null };
  };
  const a = dump(SRC), b = dump(outPath);
  if (a.status !== 0 || b.status !== 0) { console.log(`track ${i}: dump FAIL ${a.status}/${b.status}`); fails++; continue; }
  if (a.csv === b.csv) console.log(`track ${i} (${doc.models[0].tracks[i].type}/${doc.models[0].tracks[i].lookMode || '-'}): BYTE-IDENTICAL`);
  else {
    const la = a.csv.split('\n'), lb = b.csv.split('\n');
    let first = null;
    for (let k = 0; k < Math.max(la.length, lb.length); k++)
      if (la[k] !== lb[k]) { first = [la[k], lb[k]]; break; }
    console.log(`track ${i}: DIVERGED (row ${k})\n  A: ${first[0]}\n  B: ${first[1]}`);
    fails++;
  }
}
console.log(fails === 0 ? `\nROUND-TRIP: all ${N} tracks byte-identical (page errors: ${errors.length})` : `\nROUND-TRIP: ${fails} FAILS`);
process.exit(fails === 0 ? 0 : 1);
