#!/usr/bin/env node
/* camfix_consumer_audit.mjs — W86-d (the consumer audit) hostile gate.
 *
 * The owner's report — "closely check the fixed camera angles. They look
 * incorrect in some cases" — decomposed at the CONSUMER layer into two
 * classes this gate pins:
 *
 *   (1) the PREVIEW CLASS: rooms whose zone table has NO true
 *       VC_MV_FIX_ANG record for the booted chunk (roomFixAngCount 0 —
 *       e.g. DR01FE, APU00FF) still carry cameras: the chase/rail ZONE
 *       cameras, which are MOVING-camera previews at a representative
 *       spot, NOT fixed angles. Every consumer must SAY so (the camtrack
 *       panel groups + styles them; --fixcam prints the note: line).
 *   (2) the INDEX STABILITY CONTRACT: N (the --fixcam boot index and the
 *       camdat fixCam reference) indexes the CONCATENATION
 *       [fixedAngles..., zoneCameras...] (byte-identical to the pre-W79
 *       single list — the W79 emission order is unchanged). The JS
 *       panel's list and the C twin's camFixed array must stay the SAME
 *       array — including on HOSTILE GLBs, where both sides must skip
 *       the SAME malformed entries (an index desync would silently boot
 *       a different camera than the panel suggested).
 *
 * This gate runs BOTH consumers against the same hostile GLB set
 * (tools_w86/build_hostile_glbs.py — a real room GLB with ONLY the
 * scenes[0].extras.SH1X.cameras block rewritten):
 *
 *   A. the CAMTRACK PANEL (playwright, the real camtrack.html): loads
 *      each hostile GLB through the real file input, opens the Game
 *      cameras panel, and asserts the DOM state (items, group headers,
 *      preview styling, no page errors, safe degradation).
 *   B. THE C TWIN (the PoC binary, --fixcam N 0..9 --shot): asserts the
 *      boot/error semantics, the preview note (present IFF the booted
 *      record is not VC_MV_FIX_ANG), the note's own census (the records'
 *      camMvType, never the possibly-lying roomFixAngCount), and that
 *      the bootable set == the panel's set (the index parity: an
 *      independent oracle re-implements the C skip rules over the GLB
 *      JSON and both consumers must match it).
 *   C. THE CAMDAT fixCam ROUND-TRIP (the hostile camdat against the C):
 *      OOB warned + authored fields stand; the non-finite (1e999)
 *      reference dropped exactly like the editor's sanitize (the W86-d
 *      twin-parity fix); the line-track reference ignored; a valid
 *      preview reference resolves WITH the [MOVING-camera preview]
 *      marker.
 *
 * usage: node camfix_consumer_audit.mjs [--bin PATH] [--html PATH] [--asan]
 *        (defaults: ../../fog_poc built from the repo root's Makefile,
 *         ../tools/camtrack.html; --asan uses tools_w86/fog_poc_asanr —
 *         the ASAN/UBSAN build with UBSan-recover for the pre-existing
 *         sh1_smoke.c:274 baseline shift — see the W86-d PR body)
 * exit:  0 all PASS, 1 any FAIL
 */
import { chromium } from 'playwright';
import { spawnSync } from 'child_process';
import { existsSync, readFileSync } from 'fs';
import { join, dirname, resolve } from 'path';
import { fileURLToPath } from 'url';

const here = dirname(fileURLToPath(import.meta.url));
const argv = process.argv.slice(2);
const argOf = (k, d) => { const i = argv.indexOf(k); return i >= 0 && argv[i + 1] ? resolve(argv[i + 1]) : d; };
const HTML = 'file://' + argOf('--html', join(here, '../tools/camtrack.html'));
const BIN = argOf('--bin', argv.includes('--asan')
  ? join(here, 'fog_poc_asanr') : join(here, '../fog_poc'));
const SHOT = 'camfix_consumer_audit_shot.png';   /* written under shots/ */

const results = [];
function check(name, ok, detail = '') {
  results.push([name, ok, detail]);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? ' — ' + detail : ''}`);
}

/* ---------------------------------------------------------------- the GLBs */
const HOSTILE = join(here, 'hostile');
const ROOMS = ['h1_no_block', 'h2_empty_block', 'h3_zone_only',
  'h3b_zone_only_nokey', 'h4_lying_counts', 'h5_mixed_order', 'h6_bad_entries'];

/* (re)build them so the gate never runs a stale set */
{
  const py = spawnSync('python3', [join(here, 'build_hostile_glbs.py'),
    join(here, '../glbs_v33/ER0201.glb'), HOSTILE], { encoding: 'utf8' });
  if (py.status !== 0) { console.error(py.stderr); process.exit(1); }
}

/* the ORACLE — the C twin's skip rules over the GLB JSON (sh1_scene.c
 * 1494-1543: an entry must be an object, eye/watch arrays with >= 3
 * elements whose first 3 are numbers, finite, |v| <= 1e5; degenerate fov
 * keeps the entry and falls back to the block default; camMvType is read
 * per-record). This is a THIRD implementation — the panel (JS) and the C
 * must both agree with it, which is exactly the index-parity claim. */
function glbCams(path) {
  const d = readFileSync(path);
  const jlen = d.readUInt32LE(12);
  const js = JSON.parse(d.toString('utf8', 20, 20 + jlen));
  const c = js?.scenes?.[0]?.extras?.SH1X?.cameras;
  if (!c || typeof c !== 'object') return null;
  const fa = Array.isArray(c.fixedAngles) ? c.fixedAngles : [];
  const zc = Array.isArray(c.zoneCameras) ? c.zoneCameras : [];
  const ok = f => f && typeof f === 'object' && !Array.isArray(f) &&
    Array.isArray(f.eye) && Array.isArray(f.watch) &&
    f.eye.length >= 3 && f.watch.length >= 3 &&
    [0, 1, 2].every(a => typeof f.eye[a] === 'number' && isFinite(f.eye[a]) &&
      typeof f.watch[a] === 'number' && isFinite(f.watch[a]) &&
      Math.abs(f.eye[a]) <= 1e5 && Math.abs(f.watch[a]) <= 1e5);
  const list = fa.concat(zc).filter(ok);
  /* the C's camFixAngCount: isFixAng records in PASS 0 (fixedAngles)
   * only — a hostile mixed list counts its fixedAngles members */
  const nFixAng = fa.filter(ok).filter(f => f.camMvType === 'VC_MV_FIX_ANG').length;
  return { list, nFixAng, faN: fa.length, zcN: zc.length, hasKey: true };
}

const oracle = {};
for (const r of ROOMS) {
  const c = glbCams(join(HOSTILE, r + '.glb'));
  oracle[r] = c;
}

/* ------------------------------------------------- part B: the C twin first */
console.log(`C twin: ${BIN}${BIN.includes('asan') ? ' (ASAN/UBSAN)' : ''}`);
if (!existsSync(BIN)) { console.error('binary missing — build it first'); process.exit(1); }
for (const r of ROOMS) {
  const o = oracle[r];
  const usable = o ? o.list.length : 0;
  for (let n = 0; n < 10; n++) {
    const run = spawnSync(BIN, ['--glb', join(HOSTILE, r + '.glb'),
      '--fixcam', String(n), '--shot', 't=0.5,file=' + SHOT], { encoding: 'utf8' });
    const out = (run.stdout || '') + (run.stderr || '');
    const clean = !/ERROR: AddressSanitizer|SEGV|Aborted|core dumped/.test(out);
    if (n < usable) {
      const rec = o.list[n];
      const isFix = rec.camMvType === 'VC_MV_FIX_ANG';
      const boot = new RegExp(`^fixcam ${n}: game camera zone ${rec.zone} `, 'm').test(run.stdout || '');
      const note = (run.stdout || '').includes(`note: --fixcam ${n} is NOT a VC_MV_FIX_ANG record`);
      check(`C ${r} N=${n}: boots the oracle's record`, run.status === 0 && boot && clean,
        `exit ${run.status}; ${boot ? 'boot line ok' : 'BOOT LINE MISSING'}`);
      check(`C ${r} N=${n}: the preview note ${isFix ? 'ABSENT (a true FIX_ANG)' : 'PRESENT'}`,
        note === !isFix, isFix ? 'no note (correct)' : 'note printed');
      if (!isFix) {
        const m = (run.stdout || '').match(new RegExp(
          `this GLB: (\\d+) true fixed angle\\(s\\) of (\\d+) camera\\(s\\)`));
        check(`C ${r} N=${n}: the note's census is the RECORDS' camMvType (never roomFixAngCount)`,
          m && +m[1] === o.nFixAng && +m[2] === usable,
          m ? `${m[1]} true of ${m[2]} (oracle: ${o.nFixAng} of ${usable})` : 'note counts missing');
      }
    } else if (n === 0 && (!o || usable === 0)) {
      /* the empty/absent block class: a CLEAN error exit, message on stderr */
      check(`C ${r}: no usable camera -> clean error exit`,
        run.status === 1 && /--fixcam 0:/.test(run.stderr || '') && clean,
        `exit ${run.status}; ${(run.stderr || '').split('\n')[0].slice(0, 90)}`);
      break;
    } else {
      check(`C ${r} N=${n}: OOB -> clean error exit`,
        run.status === 1 && /--fixcam \d+: only \d+ room camera/.test(run.stderr || '') && clean,
        `exit ${run.status}`);
      break;
    }
  }
}

/* ------------------------------------------- part A: the camtrack panel next */
console.log('panel:', HTML);
const browser = await chromium.launch();
const page = await browser.newPage();
const pageErrors = [];
page.on('pageerror', e => pageErrors.push(String(e)));
page.on('console', m => { if (m.type() === 'error') pageErrors.push('console: ' + m.text()); });
await page.goto(HTML);
await page.waitForFunction('window.__camtrack && window.__camtrack.ready === true');
const version = await page.evaluate('window.__camtrack.version');
console.log('app version:', version);
check('the panel build is the W86-d build (v1.4.4)', version === '1.4.4', 'got ' + version);
for (const r of ROOMS) {
  const o = oracle[r];
  const errs0 = pageErrors.length;
  await page.setInputFiles('#file-gltf', join(HOSTILE, r + '.glb'));
  await page.waitForFunction(
    `window.__camtrack.activeFile && window.__camtrack.activeFile.endsWith('${r}.glb')`,
    { timeout: 15000 });
  const st = await page.evaluate(() => {
    const btn = document.getElementById('btn-gamecam');
    return { btnDisabled: btn.disabled };
  });
  const usable = o ? o.list.length : 0;
  check(`panel ${r}: the button degrades (${usable} usable)`,
    st.btnDisabled === (usable === 0),
    st.btnDisabled ? 'disabled (correct)' : 'enabled');
  if (!st.btnDisabled) {
    await page.click('#btn-gamecam');
    await page.waitForTimeout(200);
    const menu = await page.evaluate(() => {
      const m = document.getElementById('gamecam-menu');
      const items = [...m.querySelectorAll('.ta-item')];
      return {
        nItems: items.length,
        classes: items.map(b => b.className),
        heads: [...m.querySelectorAll('.ta-head')].map(h => h.textContent.replace(/\s+/g, ' ').trim()),
      };
    });
    await page.click('body');
    /* the index parity: the panel's list IS the C's bootable list */
    check(`panel ${r}: ${usable} items == the C twin's bootable set (INDEX PARITY)`,
      menu.nItems === usable, `panel ${menu.nItems} vs C ${usable}`);
    /* every row's class matches its record's own class (FIX_ANG vs preview) */
    const wantClasses = o.list.map(f => (f.camMvType === 'VC_MV_FIX_ANG' ? 'ta-item' : 'ta-item preview'));
    check(`panel ${r}: row styling follows each record's camMvType`,
      JSON.stringify(menu.classes) === JSON.stringify(wantClasses),
      JSON.stringify(menu.classes));
    /* the group headers: >= 1; the first says FIXED ANGLES iff the first
     * record is a FIX_ANG; every FIX/preview transition adds a header */
    let nTrans = 1, prev = o.list[0].camMvType === 'VC_MV_FIX_ANG';
    for (const f of o.list) {
      const cur = f.camMvType === 'VC_MV_FIX_ANG';
      if (cur !== prev) { nTrans++; prev = cur; }
    }
    check(`panel ${r}: group headers at every class transition (${nTrans})`,
      menu.heads.length === nTrans, `heads ${menu.heads.length} vs transitions ${nTrans}`);
    const headSays = menu.heads.map(h => h.startsWith('FIXED ANGLES') ? 'F' : 'P').join('');
    let wantSays = '', p = null;
    for (const f of o.list) {
      const c = f.camMvType === 'VC_MV_FIX_ANG' ? 'F' : 'P';
      if (c !== p) { wantSays += c; p = c; }
    }
    check(`panel ${r}: the header order follows the list`, headSays === wantSays,
      `${headSays} vs ${wantSays}`);
    /* W87-H: each header carries ITS OWN RUN's count — the number parsed
     * out of header j must equal the size of the j-th contiguous class
     * run in the oracle's list (the old text showed the TOTAL on every
     * header — right only for the well-formed single-run emission). */
    const runSizes = [];
    {
      let cur = null, n = 0;
      for (const f of o.list) {
        const c = f.camMvType === 'VC_MV_FIX_ANG' ? 'F' : 'P';
        if (c !== cur) { if (cur !== null) runSizes.push(n); cur = c; n = 0; }
        n++;
      }
      if (cur !== null) runSizes.push(n);
    }
    const gotCounts = menu.heads.map(h => {
      const m = h.match(/\((\d+)\)/);
      return m ? +m[1] : -1;
    });
    check(`panel ${r}: every header's count is its own run's size`,
      gotCounts.length === runSizes.length &&
      gotCounts.every((v, j) => v === runSizes[j]),
      `headers ${gotCounts.join('/')} vs runs ${runSizes.join('/')}`);
  }
  check(`panel ${r}: no new page errors`, pageErrors.length === errs0,
    pageErrors.slice(errs0).join(' | ') || 'clean');
}
await browser.close();

/* --------------------------------- part C: the camdat fixCam hostile round */
/* the hostile camdat (tools_w86/hostile_camdat.json — oob 99 / -1 / null /
 * "1" / 1e999 / a line track) against ER0201 (4 usable cameras) */
{
  const run = spawnSync(BIN, ['--glb', join(here, '../glbs_v33/ER0201.glb'),
    '--camdat', join(here, 'hostile_camdat.json'), '--shot', 't=0.5,file=' + SHOT],
    { encoding: 'utf8' });
  const out = (run.stdout || '') + (run.stderr || '');
  check('C camdat: the OOB reference warned, authored fields stand',
    /fixCam 99 out of range — the GLB has 4 room camera\(s\)/.test(out), '');
  check('C camdat: the non-finite (1e999) reference DROPPED (the editor-twin rule — W86-d parity fix)',
    !/fixCam 0 <- game camera/.test(out) && !/1e999.*out of range/.test(out),
    'no resolve, no warn — absent (same as the JS sanitize)');
  check('C camdat: the line-track reference ignored',
    /fixCam is a FIXED-track reference \(this track is line/.test(out), '');
  check('C camdat: clean exit, no sanitizer errors', run.status === 0 &&
    !/ERROR: AddressSanitizer|SEGV/.test(out), `exit ${run.status}`);
}
/* and a VALID preview reference resolves WITH the marker */
{
  const run = spawnSync(BIN, ['--glb', join(here, '../glbs_v33/ER0201.glb'),
    '--camdat', join(here, 'valid_camdat.json'), '--shot', 't=0.5,file=' + SHOT],
    { encoding: 'utf8' });
  const out = (run.stdout || '') + (run.stderr || '');
  check('C camdat: a true FIX_ANG reference resolves WITHOUT the preview marker',
    /'true fixCam 0'.*zone 28.*53\.1301\)\n/.test(out), '');
  check('C camdat: a chase reference resolves WITH the [MOVING-camera preview] marker',
    /'preview fixCam 1'.*\[MOVING-camera preview\]/.test(out), '');
  check('C camdat valid: clean exit, no sanitizer errors', run.status === 0 &&
    !/ERROR: AddressSanitizer|SEGV/.test(out), `exit ${run.status}`);
}

check('no page errors across the whole panel run', pageErrors.length === 0,
  pageErrors.join(' | ') || 'clean');

const nPass = results.filter(r => r[1]).length;
console.log(`\nconsumer audit: ${nPass}/${results.length} PASS`);
process.exit(nPass === results.length ? 0 : 1);
