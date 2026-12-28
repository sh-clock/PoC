#!/usr/bin/env python3
"""Extract DR_WAVE.TIM -> embedded C arrays for fog_poc.c (the water tile).
Emits: g_drWaveIdx[64][128] (u8 nibbles) + g_drWaveClut[2][16] (u16 5bit).
Layout (from the decomp):
 - upload: s_FsImageDesc D_800A908C {tPage 13 (x832,y0), u0, v0, clut(224,0)}
   (src/bodyprog/screen/data.c:118 NTSC) -> page-relative u 0..127, v 0..63.
 - left 64x64 (u 0..63) = the func_8008E5B4 scroll SOURCE (two 32x32
   windows: (u 0..31, v (ctr>>1)&31..+31) and (u ((ctr+1)>>2)&31..+31,
   v 8..39)) -- verified periodic rows 0/32, 8/40 identical.
 - right half (u 64..127): content tiles at v 0..31, blank at v 32..63.
 - clut row 0 = grayscale ramp (0,29,42,5A,63,73); row 1 = purple-tint.

Source: input/DR_WAVE.TIM (repo-relative default; md5-identical to
 /home/z/my-project/test_assets/dr_rip/TIM/DR_WAVE.TIM).
Run:  python3 tools/extract_dr_wave_tim.py [DR_WAVE.TIM] [src/dr_wave_data.h]
"""
import logging
import struct
import sys

log = logging.getLogger("extract_dr_wave_tim")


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
TIM = _argv[0] if len(_argv) > 0 else 'input/DR_WAVE.TIM'
OUT = _argv[1] if len(_argv) > 1 else 'src/dr_wave_data.h'
data = open(TIM, 'rb').read()

off = 8
clen, cx, cy, cw, ch = struct.unpack_from('<IHHHH', data, off); off += 12
clut = data[off:off + clen - 12]; off += clen - 12
blen, bx, by, bw, bh = struct.unpack_from('<IHHHH', data, off); off += 12
W, H = bw * 4, bh

px = []
p = off
for y in range(H):
    row = []
    for hw in range(bw):
        w = struct.unpack_from('<H', data, p)[0]; p += 2
        for k in range(4):
            row.append((w >> (k * 4)) & 0xF)
    px.append(row)

# v45 contract: the arrays are the compiled-in DEFAULTS that the
# SH1X.envEffects.waterRefract extras block OVERRIDES AT LOAD
# (src/sh1_scene.c:1408-1426 writes g_drWaveIdx/g_drWaveClut) — they
# must stay NON-const.  The old generator emitted `static const` (the
# v32 form), so a regen broke the build and reverted the v45 header;
# the emitted header now matches the committed src/dr_wave_data.h
# byte-for-byte (regen is idempotent).
out = []
out.append('/* v32: DR_WAVE.TIM (gamefiles/TIM) — the sewer water tile, VERBATIM')
out.append(' * pixel data. Upload (engine): s_FsImageDesc D_800A908C')
out.append(' * {tPage 13, u 0, v 0, clut (224,0)} (screen/data.c:118 NTSC);')
out.append(' * left 64x64 = the func_8008E5B4 scroll source; clut row 0 = the')
out.append(' * WATER_CLUT (224,0) grayscale ramp used by the two scroll polys.')
out.append(' * v45: NON-const — these arrays are the compiled-in DEFAULTS (the')
out.append(' * authentic TIM bytes); the SH1X.envEffects.waterRefract extras block')
out.append(' * (the v45 GLBs — the same bytes, b64) overrides them at load, the same')
out.append(' * contract as water_tim_data.h/g_waterTexIdx. */')
out.append('static unsigned char g_drWaveIdx[64][128] = {')
for y in range(H):
    out.append('    {' + ','.join('%d' % v for v in px[y]) + '},')
out.append('};')
out.append('static unsigned short g_drWaveClut[2][16] = {')
for r in range(2):
    vals = []
    for c in range(16):
        w = struct.unpack_from('<H', clut, (r * cw + c) * 2)[0]
        vals.append('0x%04X' % w)
    out.append('    {' + ','.join(vals) + '},')
out.append('};')

open(OUT, 'w').write('\n'.join(out) + '\n')
log.info('wrote %s (%d lines)', OUT, len(out))
# sanity: periodicity check of the left scroll source. The claim (the
# docstring, lines 7-9) is about the LEFT 64 columns ONLY (u 0..63, the
# func_8008E5B4 windows) — the right half (u 64..127, the glint tiles) is
# NOT periodic, so the old full-width compare always printed False even
# on the authentic TIM. W89-a: compare the left half.
same = all(px[y][:64] == px[y + 32][:64] for y in range(32))
log.debug('left-half 32-row periodicity: %s', same)
