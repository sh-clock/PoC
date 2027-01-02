#!/usr/bin/env python3
"""tools/extract_elast_tim.py — W134-A5: extract ELAST.TIM + ELAST2.TIM,
the map7_s03 ritual-room static/lightning sprite sheets, into
src/elast_tim_data.h (the raw VRAM byte image + CLUT rows — the same
byte-faithful emission form tools/extract_tv_tim.py established in W87).
W237: EF1.TIM + ELAST3.TIM join the emission — the two remaining sheets
of the same func_800D9394 boot load (the ending emitter family's assets,
the W234 verdict's unextracted inventory).

Ground truth (decomp, src/maps/map7_s03/map7_s03_3.c:1948-1963 —
func_800D9394, the map7_s03 FX boot load):
    ELAST.TIM  -> tPage[1]=55 (0x37), u=0, v=0, clutX=80,  clutY=0
    ELAST2.TIM -> tPage[1]=56 (0x38), u=0, v=0, clutX=96,  clutY=0
    EF1.TIM    -> tPage[1]=54 (0x36), u=0, v=0, clutX=64,  clutY=0 (W237)
    ELAST3.TIM -> tPage[1]=57 (0x39), u=0, v=0, clutX=112, clutY=0 (W237)
Fs_QueuePostLoadTim relocates the pixel rect to (u + (tPage&0xF)<<6,
v + ((tPage<<4)&0x100)) and the CLUT to (clutX, clutY).

THE CONSUMERS (the W134-A5 static families):
  - the static-on-Harry 400-slot sprites (func_800DB288, map7_s03_3.c:
    2874-2897): ptr->field_0 = &D_800EC680[Rng_Rand16()/Q12(1.0f)] — a
    16-entry flattened view over TWO 9-node s_800F3D48_0 arrays
    (0x800EC680 / 0x800EC6EC), whose next_4 pointers select
    s_800F3D48_0_0 descriptors {u,v,w,h,tpage,clut,uExt,vExt} — ALL of
    set A (tpage 0x37, clut 5: 8 patches of 64x96 over u 0..255 v
    0..191 on the 256x256 ELAST sheet) and set B (tpage 0x38, clut 6:
    8 patches of 32x96, u 0..255 v 0..95 — wait, v 0..96 on ELAST2's
    own 256x256 sheet).
  - the epilogue D_800ED8B0 dolly-row static (func_800DA550 ->
    func_800D905C slot, descriptor cycle func_800D88E8) — the same
    D_800EC680/6EC node arrays, the same draw law (func_800D8954 ==
    func_800DADE0's twin).

The node/descriptor tables were decoded VERBATIM from
sh1_assets/VIN/MAP7_S03.BIN at the W120-A1 overlay law offset
(VA - 0x800C9578): nodes at 0x800EC680 (BIN 0x23108), descriptors at
0x800EC2FC (BIN 0x22D84) — see src/sh1_lightning.c's table cites.

Run: python3 tools/extract_elast_tim.py [TIM_DIR] [src/elast_tim_data.h]
"""
import logging
import struct
import sys

log = logging.getLogger("extract_elast_tim")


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
TIM_DIR = _argv[0] if len(_argv) > 0 else \
    '/home/z/my-project/sh1_assets/TIM'
OUT = _argv[1] if len(_argv) > 1 else 'src/elast_tim_data.h'


def parse_tim(name):
    d = open('%s/%s.TIM' % (TIM_DIR, name), 'rb').read()
    magic, flags = struct.unpack_from('<II', d, 0)
    assert magic == 0x10
    assert (flags & 8) and (flags & 3) == 0, \
        'expected 4bpp CLUT TIM (PMODE bits 0-1 == 0, CLT bit 3)'
    o = 8
    clen = struct.unpack_from('<I', d, o)[0]; o += 4
    cx, cy, cw, ch = struct.unpack_from('<4H', d, o); o += 8
    rows = [struct.unpack_from('<%dH' % cw, d, o + r * cw * 2)
            for r in range(ch)]
    o += clen - 12
    plen = struct.unpack_from('<I', d, o)[0]; o += 4
    px, py, pw, ph = struct.unpack_from('<4H', d, o); o += 8
    # raw VRAM byte image: each halfword (pw per row) = 2 bytes = 4 texels
    # at 4bpp (low nibble = even u) — the consumer takes nibbles.
    texels = []
    for y in range(ph):
        row = []
        for hw in range(pw):
            w = struct.unpack_from('<H', d, o + (y * pw + hw) * 2)[0]
            row.append(w & 0xFF)
            row.append((w >> 8) & 0xFF)
        texels.append(row)
    return dict(name=name, clut_rows=rows, texels=texels, w=pw * 2, h=ph)


def emit():
    out = []
    out.append('/* W134-A5: ELAST.TIM + ELAST2.TIM — the map7_s03 ritual-room')
    out.append(' * static/lightning sprite sheets, VERBATIM raw VRAM bytes')
    out.append(' * (2 per halfword — the 4bpp texel quads, low nibble first)')
    out.append(' * + CLUT rows. Upload (engine): func_800D9394')
    out.append(' * (map7_s03_3.c:1948-1963) — ELAST -> tpage 55, clut (80,0);')
    out.append(' * ELAST2 -> tpage 56, clut (96,0). W237: EF1 -> tpage 54,')
    out.append(' * clut (64,0) + ELAST3 -> tpage 57, clut (112,0) — the two')
    out.append(' * remaining sheets of the same boot load (the ending emitter')
    out.append(' * family: the D_800CAE30[3]/D_800EC1B8 static-emitter chains,')
    out.append(' * map7_s03_3.c:3535/:2660 — each sheet carries TWO clut rows;')
    out.append(' * the D8954 clut register = desc.clut + (field_E = arg<<6),')
    out.append(' * i.e. +64 register units = +1 clut ROW per arg, :1692).')
    out.append(' * Consumed through the')
    out.append(' * D_800EC680/D_800EC6EC node->descriptor walk (the static-')
    out.append(' * on-Harry sprites + the epilogue dolly-row static — see')
    out.append(' * src/sh1_lightning.c). Regenerate:')
    out.append(' *   python3 tools/extract_elast_tim.py')
    out.append(' * Do not edit by hand. */')
    out.append('#ifndef FOG_POC_ELAST_TIM_DATA_H')
    out.append('#define FOG_POC_ELAST_TIM_DATA_H')
    for sheet in ('ELAST', 'ELAST2', 'EF1', 'ELAST3'):
        t = parse_tim(sheet)
        low = sheet.lower()
        out.append('')
        out.append('/* %s.TIM: %d bytes x %d rows raw (4bpp -> %d x %d texels),'
                   ' %d CLUT row(s) */'
                   % (sheet, t['w'], t['h'], t['w'] * 2, t['h'],
                      len(t['clut_rows'])))
        out.append('static const unsigned char g_%sIdx[%d][%d] = {'
                   % (low, t['h'], t['w']))
        for y, row in enumerate(t['texels']):
            out.append('    {' + ','.join('%d' % b for b in row) + '},')
        out.append('};')
        for r, row in enumerate(t['clut_rows']):
            out.append('static const unsigned short g_%sClut%d[16] = {'
                       % (low, r))
            out.append('    ' + ','.join('0x%04X' % v for v in row) + ',')
            out.append('};')
    out.append('')
    out.append('#endif /* FOG_POC_ELAST_TIM_DATA_H */')
    open(OUT, 'w').write('\n'.join(out) + '\n')
    log.info('wrote %s', OUT)


if __name__ == '__main__':
    emit()
