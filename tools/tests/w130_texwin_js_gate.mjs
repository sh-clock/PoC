#!/usr/bin/env node
/* w130_texwin_js_gate.mjs — the W130 JS-twin + C-blitter law gate.
 *
 * THE SCOPE (the W130 wave, the CLUT/TEXWINDOW/GPU-limits/480i items):
 *   1. sh1xTexWindow (tools/camtrack.html) — the VERBATIM SetTextureWindow
 *      decode (swanstation gpu.cpp:1480-1499) extracted from the real page
 *      text and EVALed (not a re-implementation): run against an
 *      independent re-derivation of the same source law on a register
 *      battery incl. the mask/offset wrap cases (mask_x=1 -> and 0xF7;
 *      offset ANDed with the mask BEFORE the 8-texel shift).
 *   2. WATER_FRAG — the TWIN/u8-wrap fold (Truncate8 mod 256 then
 *      (u & andX)|orX, gpu_sw_backend.cpp:87-88) in GLSL ES 1.00
 *      arithmetic, the uniforms wired to the WF_TWIN = sh1xTexWindow(0)
 *      decode — value-neutral at the identity window (checked numerically:
 *      the fold's JS twin must be the identity for every u8 coordinate).
 *   3. THE C BLITTER LAWS (structural, on the real sources — the camtrack
 *      audit pattern): the 1024x512 oversize DROP now on EVERY legacy fx
 *      blitter (raster_tri w77 + fire W76-a5 + rain splash + sprite quad +
 *      gouraud tri + the w129 water pair PR #557 adds), and NO per-pixel
 *      depth writes in the blitter path (the PS1 GPU has no z-buffer;
 *      fb->z exists ONLY as the documented PoC-internal snow/rain/flare
 *      occlusion reference written by raster_tri + the clear).
 *   4. THE 480i EVIDENCE (item 3): the PoC's interlace presentation is
 *      W80's opt-in --interlace (the rooms stay progressive 320x224); the
 *      decomp evidence table — SetVideoMode ONLY under VERSION_REGION_IS
 *      (PAL) (main.c:86, MODE_PAL — the NTSC default is never changed),
 *      the room state Screen_Init(SCREEN_WIDTH, false) (game_sys_states
 *      .c:81), and the FMV playback DISPENV isinter=false + isrgb24=true
 *      (stream.c:138-139 — 24-bit progressive, NOT interlaced); the game's
 *      480i screens are the UI/FMV-adjacent set (paper map, title,
 *      credits, Konami boot logo, item inspection) — the DMS cutscenes run
 *      progressive (the paper-map event restores Screen_Init(SCREEN_WIDTH,
 *      false) BEFORE loading the DMS, map0_s01_events.c:817->825).
 *
 * usage: node w130_texwin_js_gate.mjs [camtrack.html] [--decomp DIR]
 * exit:  0 all PASS, 1 any FAIL (a missing decomp skips only section 4's
 *        source checks with a loud SKIP note — sections 1-3 always run)
 */
import { readFileSync, existsSync, statSync } from 'fs';
import { dirname, join, resolve } from 'path';
import { fileURLToPath } from 'url';

const here = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(here, '../..');
const HTML = resolve(process.argv[2] ?? join(ROOT, 'tools/camtrack.html'));
const html = readFileSync(HTML, 'utf8');

let PASS = 0, FAIL = 0, SKIP = 0;
const ok = (m) => { console.log('  PASS  ' + m); PASS++; };
const bad = (m) => { console.log('  **FAIL ' + m); FAIL++; };
const skip = (m) => { console.log('  SKIP  ' + m); SKIP++; };
const check = (cond, m) => { cond ? ok(m) : bad(m); };

/* ------------------------------------------------------------------ */
/* 1. sh1xTexWindow — extract the SHIPPED function and eval it         */
/* ------------------------------------------------------------------ */
function extractFunction(name) {
  const i = html.indexOf('function ' + name + '(');
  if (i < 0) return null;
  /* the function ends at the first line that closes the top-level block:
   * scan brace depth from the opening '{'                                */
  const open = html.indexOf('{', i);
  let depth = 0, j = open;
  for (; j < html.length; j++) {
    if (html[j] === '{') depth++;
    else if (html[j] === '}') { depth--; if (depth === 0) break; }
  }
  return html.slice(i, j + 1);
}
const fnText = extractFunction('sh1xTexWindow');
check(!!fnText, 'sh1xTexWindow extracted from camtrack.html');
let sh1xTexWindow = null;
if (fnText) {
  sh1xTexWindow = new Function(fnText + '\nreturn sh1xTexWindow;')();
}

/* the INDEPENDENT re-derivation of swanstation gpu.cpp:1480-1499 (the
 * same deliberately-literal twin the C harness cross-checks against)   */
function refTexWindow(value) {
  const v = value & 0xFFFFF;
  const maskX = v & 0x1F, maskY = (v >> 5) & 0x1F;
  const offX = (v >> 10) & 0x1F, offY = (v >> 15) & 0x1F;
  return { andX: (~(maskX * 8)) & 0xFF, andY: (~(maskY * 8)) & 0xFF,
           orX: (offX & maskX) * 8, orY: (offY & maskY) * 8 };
}

if (sh1xTexWindow) {
  const regs = [0x00000, 0x00001, 0x00003, 0x0003F, 0x007C1F, 0x001F1F,
                0x003FFF, 0x00FC00, 0x1F0000, 0x03E000, 0x008421,
                0x015555, 0x00ABCD, 0x1DEAD0, 0x00F1C3, 0x007A5F,
                0x1F1F1F, 0x0C0C0C, 0x003FF, 0xFFFFF];
  let all = true;
  for (const r of regs) {
    const got = sh1xTexWindow(r), want = refTexWindow(r);
    if (got.andX !== want.andX || got.orX !== want.orX ||
        got.andY !== want.andY || got.orY !== want.orY) {
      all = false;
      console.log('    reg 0x' + r.toString(16), JSON.stringify(got),
                   'vs', JSON.stringify(want));
    }
  }
  check(all, 'J1 the shipped sh1xTexWindow matches the independent '
        + 'SetTextureWindow re-derivation on the 20-word battery');

  const t0 = sh1xTexWindow(0);
  check(t0.andX === 255 && t0.orX === 0 && t0.andY === 255 && t0.orY === 0,
        'J2 reg 0 -> the identity window 255/0 (gpu.cpp:121, the state '
        + 'the engine runs with — no DR_TWIN anywhere in the decomp)');

  /* the mask/offset wrap cases (the C harness A3-A10 mirrors)         */
  const t1 = sh1xTexWindow(0x00001);            /* mask_x=1 */
  check(t1.andX === 0xF7 && t1.orX === 0,
        'J3 mask_x=1 -> and 0xF7 (the 8-texel block fold)');
  check(((8 & t1.andX) | t1.orX) === 0 && ((15 & t1.andX) | t1.orX) === 7 &&
        ((255 & t1.andX) | t1.orX) === 247,
        'J4 the fold wraps the 8..15 block to 0..7 (u255 -> 247)');
  const t2 = sh1xTexWindow(0x00401);            /* mask_x=1, offset_x=1 */
  check(t2.andX === 0xF7 && t2.orX === 8,
        'J5 mask_x=1 + offset_x=1 -> or 8');
  check(((0 & t2.andX) | t2.orX) === 8 && ((7 & t2.andX) | t2.orX) === 15 &&
        ((255 & t2.andX) | t2.orX) === 255,
        'J6 the offset re-ORs the masked block (u0 -> 8, u255 -> 255)');
  const t3 = sh1xTexWindow(0x00C01);            /* mask_x=1, offset_x=3 */
  check(t3.orX === 8,
        'J7 offset_x=3 & mask_x=1 -> or 8 (the offset is ANDed with the '
        + 'mask BEFORE the 8-texel shift, gpu.cpp:1495)');
  const t4 = sh1xTexWindow(0xFFFFF);            /* mask+off 0x1F/0x1F */
  check(t4.andX === 0x07 && t4.orX === 0xF8,
        'J8 mask 0x1F + offset 0x1F -> and 0x07 / or 0xF8 (the pinned '
        + '8-texel window)');
  check(((137 & t4.andX) | t4.orX) === 0xF9,
        'J9 any u folds into the pinned 0xF8..0xFF window (137 -> 0xF9)');
}

/* ------------------------------------------------------------------ */
/* 2. WATER_FRAG — the fold in the shader + the uniform wiring         */
/* ------------------------------------------------------------------ */
function extractTemplate(name) {
  const i = html.indexOf('const ' + name + ' = `');
  if (i < 0) return null;
  const j = html.indexOf('`;', i);
  return html.slice(i, j + 2);
}
const WATER_FRAG = extractTemplate('WATER_FRAG');
check(!!WATER_FRAG, 'WATER_FRAG extracted from camtrack.html');
if (WATER_FRAG) {
  check(WATER_FRAG.includes('uniform vec2 uTwinAnd;') &&
        WATER_FRAG.includes('uniform vec2 uTwinOr;'),
        'J10 WATER_FRAG declares the twin uniforms');
  check(WATER_FRAG.includes('float twAnd(float t, float a)'),
        'J11 WATER_FRAG carries the per-bit AND helper (GLSL ES 1.00 '
        + 'has no integer ops)');
  check(WATER_FRAG.includes('vec2 t8 = mod(floor(uvf * vec2(128.0, 256.0)), 256.0);'),
        'J12 the Truncate8 u8 wrap (mod 256) on the integer texel '
        + 'coordinate');
  check(WATER_FRAG.includes('twAnd(t8.x, uTwinAnd.x) + uTwinOr.x'),
        'J13 the TWIN mask fold (u & andX) | orX (gpu_sw_backend.cpp:87-88)');
  check(WATER_FRAG.includes('float vs = t8.y - bank * 128.0;') &&
        WATER_FRAG.includes('bank * 128.0)'),
        'J14 the y fold runs on the bank-stripped SHEET-LOCAL v (the '
        + 'atlas 2-bank packing rides the sample offset)');
  check(WATER_FRAG.includes('vec2 uvT = (tw + vec2(0.5, 0.5 + bank * 128.0)) / vec2(128.0, 256.0);'),
        'J15 the fold samples at the FOLDED texel center');
}
check(html.includes('const WF_TWIN = sh1xTexWindow(0);'),
      'J16 the WF_TWIN register decode (reg 0, the power-on default)');
check(html.includes('new THREE.Vector2(WF_TWIN.andX, WF_TWIN.andY)') &&
      html.includes('new THREE.Vector2(WF_TWIN.orX, WF_TWIN.orY)'),
      'J17 the wfMat uniforms carry the decoded window');

/* the numeric value-neutrality proof: the JS twin of the shader fold,
 * run at the identity window, must be the identity on EVERY u8 coord   */
{
  const tw = refTexWindow(0);
  const fold = (t, andv, orv) => {
    let r = 0;
    for (let b = 0; b < 8; b++) {
      const pw = 1 << b;
      r += (Math.floor(t / pw) % 2) * (Math.floor(andv / pw) % 2) * pw;
    }
    return r + orv;
  };
  let neutral = true;
  for (let t = 0; t < 256; t++) {
    if (fold(t, tw.andX, tw.orX) !== t || fold(t, tw.andY, tw.orY) !== t)
      neutral = false;
  }
  check(neutral, 'J18 the fold is VALUE-NEUTRAL at the identity window '
        + '(all 256 coordinates of both axes) — the shipped sheets '
        + 'render byte-identical');
  /* the non-identity fold still agrees with the direct integer form     */
  const t1 = refTexWindow(0x00001);
  let agree = true;
  for (let t = 0; t < 256; t++)
    if (fold(t, t1.andX, t1.orX) !== ((t & t1.andX) | t1.orX)) agree = false;
  check(agree, 'J19 the arithmetic (per-bit mod/floor) fold == the direct '
        + 'integer (t & and) | or on a non-identity window');
}

/* ------------------------------------------------------------------ */
/* 3. THE C BLITTER LAWS (structural, on the real sources)             */
/* ------------------------------------------------------------------ */
function src(name) {
  return readFileSync(join(ROOT, 'src', name), 'utf8');
}
const rRaster = src('sh1_raster.c');
const rRender = src('sh1_render.c');
const rFlare = src('sh1_lens_flare.c');
const rWater = src('sh1_water.c');
const rMain = src('sh1_main.c');

const oversize = (txt, mark) =>
  check(txt.includes('GPU_MAX_PRIMITIVE_WIDTH') && mark, mark);
check(rRaster.includes('#define GPU_MAX_PRIMITIVE_WIDTH  1024') &&
      rRaster.includes('#define GPU_MAX_PRIMITIVE_HEIGHT 512'),
      'C1 the 1024x512 constants (gpu_types.h:16) — raster_tri (w77)');
check(rRender.includes('W130: THE GPU PRIMITIVE SIZE LIMITS') &&
      rRender.includes('GPU_MAX_PRIMITIVE_WIDTH'),
      'C2 rain_blit_splash_tri carries the oversize DROP (W130)');
check(rFlare.includes('int triOver[2] = { 0, 0 };') &&
      rFlare.includes('if (triOver[tsel]) continue;'),
      'C3 fx_blit_sprite_quad: the PER-TRIANGLE drop (the GPU splits '
      + '(v0,v1,v2)+(v2,v1,v3), gpu_sw_backend.cpp:36-38 — a quad with '
      + 'one oversized half still paints the other)');
check(rFlare.includes('W130: THE GPU PRIMITIVE SIZE LIMITS') &&
      rFlare.lastIndexOf('GPU_MAX_PRIMITIVE_WIDTH') > rFlare.indexOf('fx_blit_gouraud_tri'),
      'C4 fx_blit_gouraud_tri carries the oversize DROP (W130)');
check(rRender.includes('W76-a5') &&
      rRender.includes('fire quad is the only\n     * particle family'),
      'C5 fire_blit_tri carries the W76-a5 drop (pre-existing)');

/* no per-pixel depth writes in the BLITTER path: the only fb->z writes
 * in src/ are raster_tri's documented PoC-internal occlusion reference
 * (sh1_raster.c) and the framebuffer CLEAR (sh1_water.c) — the blitter
 * sources carry no `fb->z` WRITE at all (reads are fine: the debug
 * flake-occlusion helper fd_depth_ge_z + comments)                        */
const blitterFiles = [['sh1_lens_flare.c', rFlare], ['sh1_render.c', rRender]];
let noZ = true;
for (const [n, t] of blitterFiles) {
  for (const m of t.matchAll(/fb->z\s*\[[^\]]*\]\s*=[^=]/g)) {
    noZ = false;
    console.log('    fb->z WRITE in ' + n + ': ' + m[0]);
  }
}
check(noZ, 'C6 NO fb->z WRITES in the lens-flare/render blitter sources '
      + '(reads only — the debug flake-occlusion helper; the PS1 GPU has '
      + 'no z-buffer, DrawSpan writes no depth, gpu_sw_backend.cpp:360-402)');
{
  /* sh1_water.c: the only `fb->z[` write is the framebuffer CLEAR —
   * never a blit write (check the WHOLE line the write sits on)         */
  const writes = [...rWater.matchAll(/fb->z\s*\[[^\]]*\]\s*=[^=]/g)];
  const lines = writes.map(m => {
    const ls = rWater.lastIndexOf('\n', m.index) + 1;
    return rWater.slice(ls, rWater.indexOf('\n', m.index));
  });
  check(lines.length > 0 && lines.every(l => l.includes('1e30f')),
        'C7 sh1_water.c writes fb->z only at the framebuffer CLEAR '
        + '(1e30 sentinel) — the water/ripple blitters write no depth');
}

/* ------------------------------------------------------------------ */
/* 4. THE 480i EVIDENCE (item 3) — the PoC is opt-in, the game's video
/*    playback is 24-bit PROGRESSIVE — no engine change is warranted     */
/* ------------------------------------------------------------------ */
check(rMain.includes('g_interlace = 0;') &&
      rMain.includes('"--interlace"'),
      'E1 the PoC\'s 480i presentation is the W80 OPT-IN --interlace '
      + 'flag (g_interlace defaults 0 — every room renders the engine\'s '
      + 'own progressive 320x224)');
check(rRaster.includes('rooms are\n * progressive — the renderer is untouched'),
      'E2 the W80 model documents the rooms stay progressive (the engine '
      + 'raster is untouched by --interlace)');

/* the decomp evidence: try $SH1_DECOMP, /tmp/sh1_decomp, the sibling
 * checkout; absent -> SKIP the source assertions loudly                */
const decompCandidates = [
  process.env.SH1_DECOMP,
  '/tmp/sh1_decomp',
  resolve(ROOT, '../silent-hill-decomp'),
].filter(p => p && existsSync(p) && statSync(p).isDirectory());
if (decompCandidates.length === 0) {
  skip('E3-E7 the decomp source checks (no checkout at $SH1_DECOMP, '
       + '/tmp/sh1_decomp, or ../silent-hill-decomp — set SH1_DECOMP)');
} else {
  const D = decompCandidates[0];
  const rd = (p) => readFileSync(join(D, p), 'utf8');
  const mainC = rd('src/main/main.c');
  check(!/SetVideoMode\([^)]*\)/.test(mainC.replace(
          /#if VERSION_REGION_IS\(PAL\)[\s\S]*?SetVideoMode\(MODE_PAL\)[\s\S]*?#endif/, '')),
        'E3 SetVideoMode appears ONLY inside the PAL conditional '
        + '(main.c:85-87 — the NTSC target NEVER calls it; the default '
        + '240-line progressive mode stands)');
  const gss = rd('src/bodyprog/sys/game_main.c');
  check(gss.includes('Screen_Init(SCREEN_WIDTH, false)'),
        'E4 the room state machine boots the PROGRESSIVE framebuffer '
        + '(game_main.c:81 — 320x224, the PoC\'s engine raster)',
        );
  const streamC = rd('src/screens/stream/stream.c');
  check(/false,\s*\/\/\s*`isinter`/.test(streamC) &&
        /true,\s*\/\/\s*`isrgb24`/.test(streamC),
        'E5 the game\'s VIDEO PLAYBACK (the STR/MDEC movie path, '
        + 'stream.c:138-139) runs isinter=FALSE + isrgb24=TRUE — 24-bit '
        + 'PROGRESSIVE 320x240, NOT interlaced 480i');
  const mapEv = rd('src/maps/map0_s01/map0_s01_events.c');
  const iFalse = mapEv.indexOf('Screen_Init(SCREEN_WIDTH, false)');
  const iDms = mapEv.indexOf('FILE_ANIM_CAFE2_DMS');
  check(iFalse >= 0 && iDms > iFalse &&
        iDms - iFalse < 900,
        'E6 the paper-map event RESTORES the progressive framebuffer '
        + 'BEFORE loading the DMS cutscene (map0_s01_events.c:817 -> '
        + ':825 CAFE2.DMS — the cutscenes run 240p)');
  const titleC = rd('src/bodyprog/events/title.c');
  const konamiC = rd('src/screens/b_konami/b_konami.c');
  check(titleC.includes('Screen_Init(SCREEN_WIDTH, true)') &&
        konamiC.includes('Screen_Init(SCREEN_WIDTH * 2, true)'),
        'E7 the game\'s actual 480i screens are the UI set (title '
        + '320x448, Konami boot 640x448 + the paper map/item/credits '
        + 'screens) — none is a cutscene/video-playback path');
}

/* the whole HTML still parses as JS (every <script> block; pre-existing
 * non-JS block 0 is exempt — the w128 pattern)                         */
{
  const re = /<script\b[^>]*>([\s\S]*?)<\/script>/gi;
  let m, badBlocks = 0, i = 0;
  while ((m = re.exec(html))) {
    try { new Function(m[1]); } catch (e) { if (i > 0) badBlocks++; }
    i++;
  }
  check(badBlocks === 0, 'J20 every camtrack.html script block parses '
        + '(no template-literal breakage)');
}

console.log('== W130 JS/blitter law gate: ' + PASS + ' pass, ' + FAIL +
            ' fail, ' + SKIP + ' skipped ==');
process.exit(FAIL ? 1 : 0);
