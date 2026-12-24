#!/usr/bin/env python3
"""Extract the waterRipple sel tiles from BLD.TIM -> src/bld_ripple_data.h.

The map5_s00 waterRipple prims (func_800CB0D8 spawn / func_800CB25C draw) are
NOT textured from the DR_WAVE sheet: they read tpage 43 (mesh, 0x2B = page 11
x 704, ABR-1 additive) / tpage 75 (sprites, 0x4B = page 11, ABR-2 subtractive)
at u 224..255, v 160+(sel<<5)..+31 — the boot-loaded BLD.TIM strip:
  - b_konami.c:43 Map_EffectTexturesLoad(NO_VALUE) queues FILE_TIM_BLD_TIM via
    D_800A9084 (data.c:112 NTSC = {tPage{0,11}, u 0, v 0, clutX 304, clutY 0})
    at GAME BOOT (the Konami logo state) — pixels land at VRAM page 11
    (x 704, y 0), the 16 CLUT rows at (304, 0..15).
  - VRAM persists across map loads; the sewer's DR_WAVE.TIM upload targets
    page 13 via D_800A908C (env_effects.c:195-197) and never touches page 11.
  - the mesh quads' clut word 0x0293 (map5_s00.c:227) = getClut(304, 10) =
    BLD clut row 10; the sprites' clut word 19 (map5_s00.c:160) =
    getClut(304, 0) = BLD clut row 0.
So the sel content IS on disc — in BLD.TIM (256x256 4bpp, 16 clut rows).

Emits: g_bldRippleIdx[96][32] (u8 nibbles, the u 224..255 x v 160..255 window,
row = sel*32 + tile-row) + g_bldRippleClut[2][16] (row 0 = the SPRITE palette
= BLD clut row 0; row 1 = the MESH palette = BLD clut row 10).

Source: input/BLD.TIM (md5 cdf7c0793a92bf90ccbf29e8315b1a2f, CDN-identical).
Run:  python3 tools/extract_bld_ripple_tim.py [BLD.TIM] [src/bld_ripple_data.h]
"""
import logging
import os
import struct
import sys

log = logging.getLogger("extract_bld_ripple_tim")


def _log_setup(argv):
    """Log law (W155): default WARNING (quiet success); -v INFO; -vv
    DEBUG. The -v/-vv tokens are stripped so the positional argv is
    unchanged (the CLI contract holds — only the flags are additive)."""
    lvl, kept = logging.WARNING, []
    for a in argv:
        if a in ("-v", "--verbose"):
            lvl = logging.INFO
        elif a in ("-vv", "--debug"):
            lvl = logging.DEBUG
        else:
            kept.append(a)
    logging.basicConfig(level=lvl, format="%(levelname)s %(message)s")
    return kept


_argv = _log_setup(sys.argv[1:])
TIM = _argv[0] if len(_argv) > 0 else 'input/BLD.TIM'
OUT = _argv[1] if len(_argv) > 1 else 'src/bld_ripple_data.h'

if not os.path.exists(TIM):
    raise SystemExit(
        "BLD.TIM not found: " + TIM + "\n"
        "Place the file at input/BLD.TIM or pass its path as the first\n"
        "argument (md5 cdf7c0793a92bf90ccbf29e8315b1a2f, the CDN upload).")

data = open(TIM, 'rb').read()

magic, flags = struct.unpack_from('<II', data, 0)
assert magic == 0x10, 'not a TIM'
assert (flags & 8) and (flags & 3) == 0, \
    'expected 4bpp CLUT TIM (PMODE bits 0-1 == 0, CLT bit 3)'

off = 8
clen, cx, cy, cw, ch = struct.unpack_from('<IHHHH', data, off); off += 12
clut = data[off:off + clen - 12]; off += clen - 12
blen, bx, by, bw, bh = struct.unpack_from('<IHHHH', data, off); off += 12
W, H = bw * 4, bh
assert (W, H) == (256, 256) and (cw, ch) == (16, 16), \
    f'unexpected BLD.TIM geometry: clut {cw}x{ch}, pixels {W}x{H}'

# the rippled window: u 224..255 x v 160..255 (96 rows x 32 texels).
# 4bpp: FOUR texels per halfword (nibble k = texel 4h+k) — 32 texels = 8
# halfwords starting at (U0//4). (r3 fix: the first draft walked 16
# halfwords x 2 low nibbles — an 8bpp-style read that skipped every u%4
# >= 2 texel and ran off the row's end into row y+1's u 0..31.)
ROWS, COLS = 96, 32
U0, V0 = 224, 160
px = []
for y in range(V0, V0 + ROWS):
    row = []
    base = off + y * bw * 2 + (U0 // 4) * 2
    for hw in range(COLS // 4):
        w = struct.unpack_from('<H', data, base + hw * 2)[0]
        row.append(w & 0xF)
        row.append((w >> 4) & 0xF)
        row.append((w >> 8) & 0xF)
        row.append((w >> 12) & 0xF)
    px.append(row)

# clut rows: 0 = the SPRITE palette, 10 = the MESH palette
rows = []
for r in (0, 10):
    rows.append([struct.unpack_from('<H', clut, (r * cw + c) * 2)[0]
                 for c in range(16)])

out = []
out.append('/* W87-A: BLD.TIM (the boot strip) — the map5_s00 waterRipple sel')
out.append(' * tiles, VERBATIM pixel data. The ripple prims read tpage 43/75')
out.append(' * (page 11 x 704) u 224..255, v 160+(sel<<5)..+31 — the')
out.append(' * boot-loaded BLD.TIM (b_konami.c:43 Map_EffectTexturesLoad(')
out.append(' * NO_VALUE) via D_800A9084 data.c:112 {tPage{0,11}, clut (304,0)}),')
out.append(' * NOT the DR_WAVE sheet (page 13; the V32-C "content not on disc"')
out.append(' * stand-in superseded). Clut: the mesh quads\' word 0x0293 =')
out.append(' * getClut(304,10) (map5_s00.c:227), the sprites\' 19 = getClut(')
out.append(' * 304,0) (map5_s00.c:160). Holes = the CLUT VALUE 0x0000 on the')
out.append(' * semi-trans prims (30% of the window): sprite palette row 0 ->')
out.append(' * nibbles 14 AND 15; mesh palette row 10 -> nibble 15 only (14')
out.append(' * = 0x8002 draws); fx_blit_water_quad gates on the value. */')
out.append('static unsigned char g_bldRippleIdx[96][32] = {')
for y in range(ROWS):
    out.append('    {' + ','.join('%d' % v for v in px[y]) + '},')
out.append('};')
out.append('/* [0] = the sprite palette (BLD clut row 0), [1] = the mesh')
out.append(' * palette (BLD clut row 10) */')
out.append('static unsigned short g_bldRippleClut[2][16] = {')
for r in range(2):
    out.append('    {' + ','.join('0x%04X' % v for v in rows[r]) + '},')
out.append('};')

open(OUT, 'w').write('\n'.join(out) + '\n')
log.info('wrote %s (%d lines)', OUT, len(out))
nz = sum(1 for y in range(ROWS) for x in range(COLS) if px[y][x])
log.debug('nonzero texels: %d of %d', nz, ROWS * COLS)
