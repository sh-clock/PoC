#!/usr/bin/env python3
"""extract_ufo_tim.py — the ENBAN.TIM effect sheet for the UFO particle
family (src/maps/common/particles/ufo.c), emitted as a C header
(ufo_tim_data.h) for embedding into fog_poc.

Ground truth (silent-hill-decomp, read in full):
  - The five Channeling-Stone cutscene drivers load the sheet per map:
      MAP1_S03  map1_s03.c:1479   Fs_QueueStartReadTim(FILE_TIM_ENBAN_TIM,
                                FS_BUFFER_1, &D_800E2004)
      MAP4_S05  map4_s05.c:360   (&D_800D7D64)
      MAP5_S01  map5_s01.c:830   (&D_800F0178)   [per the W87-F catalog row]
      MAP6_S01  map6_s01_2.c:724 (&D_800D410C)
      MAP6_S02  map6_s02_2.c:423 (&D_800D3B70)
    Fs_QueuePostLoadTim (fs_queue.c:643-678) relocates the TIM image to the
    descriptor's (tPage, u, v) and the CLUT to (clutX, clutY). The
    descriptors themselves are overlay .data (binary-only), but the DRAW
    code fixes the layout exactly (ufo.c:145-151):
      setUV0AndClutSum(*poly, 128, polyV, getClut(768, 128))   — the CLUT row
        is at VRAM (768, 128) (getClut libgpu.h:263-264);
      setUV1AndTPageSum(*poly, 255, polyV, 44)                 — the tpage
        word 44 = 0b0101100, decoded through dumpTPage's own field split
        (libgpu.h:266-270: bits 7-8 TP, bits 5-6 ABR, bit 4 the y page,
        bits 0-3 the x page): bits 0-3 = 12 (page x-base 12*64 = 768),
        bit 4 = 0 (page y-base 0), bits 5-6 = 1 (ABR-1 = B + F additive),
        bits 7-8 = 0 (4bpp);
      u0/u3 = 128/255 (page-LOCAL u) and v polyV..polyV+63 (0 or 64) — the
        sprite samples the page-12 texels u 128..255 x v 0..127 = VRAM
        x 896..1023, y 0..127. Fs_QueuePostLoadTim's own x = u +
        ((tPage[1] & 0xF) << 6) (fs_queue.c:657) = u + 768 and y = v +
        ((tPage[1] << 4) & 0x100) (fs_queue.c:660) = v + 0 ((0x2C << 4) =
        704 = 0b1011000000 carries NO bit 8), so the 128-TEXEL-wide sheet
        covers the sprite's u window EXACTLY at u = 128 TEXELS: the sheet
        sits at VRAM (896, 0) — the D_* descriptor is the inferred
        {tPage {0,12}, u=128, v=0, clutX=768, clutY=128} — with TWO 128x64
        sprite frames stacked
        (polyV = (Rng_GenerateUInt(0,1) == 0) << 6 selects the row pair,
        ufo.c:112-117).
  - ENBAN.TIM (input/ENBAN.TIM = the rip's TIM/ENBAN.TIM) is 4bpp, 128x128 texels (the
    pixel block w=32 halfwords, h=128), ONE 16-entry CLUT row — a grayscale
    ramp (entry 0 = 0x0000 the hole; entries 1..15 all carry the STP bit 15
    so every drawn texel blends through the prim's RECT_BLEND).

Modes:
  1. VERBATIM (default): python3 tools/extract_ufo_tim.py [ENBAN.TIM]
     [src/ufo_tim_data.h] decodes input/ENBAN.TIM (the repo's base rip
     staging, md5 c264b7ff5cf1d999f7fb50a66e17d370; an explicit path
     overrides) into g_ufoTimIdx[128][128] (the 4bpp nibble per texel, low
     nibble = even u, TimFile packing) + g_ufoTimClut[16] (the raw 15-bit +
     STP entries of the ONE row the prim addresses). The checked-in
     src/ufo_tim_data.h regenerates BYTE-IDENTICALLY from it; an implicit
     out path only writes when the checked-in header exists at that path
     (the W89-b refuse-guard contract), and there is NO procedural
     fallback — the family's sheet is the verbatim disc data or nothing.
     The same sheet the ripper emits as the SH1X.ufoTex EXTRAs (W149,
     _room_ufo_tex) — byte-faithful by construction.

Output safety (the extract_fire_tim.py W89-b contract): status lines go to
stderr so a redirected `> file.h` receives ONLY the sheet bytes; an out
path equal to the INPUT TIM is refused (never clobber the source asset).
"""

import logging
import os
import struct
import sys

log = logging.getLogger("extract_ufo_tim")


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

W, H = 128, 128          # the sheet's texel size (u 0..127, v 0..127)


def parse_tim(data):
    if len(data) < 8:
        raise ValueError("TIM too small")
    magic, flag = struct.unpack_from("<II", data, 0)
    if magic != 0x10:
        raise ValueError("not a TIM (magic %08x)" % magic)
    bpp = flag & 3
    if bpp != 0:
        raise ValueError("ENBAN.TIM must be 4bpp (bpp field %d)" % bpp)
    if not (flag & 0x08):
        raise ValueError("TIM has no CLUT")
    off = 8
    # CLUT block: u32 length, RECT {x,y,w,h} (4 x u16), then the rows.
    (blen,) = struct.unpack_from("<I", data, off)
    _dx, _dy, cw, ch = struct.unpack_from("<HHHH", data, off + 4)
    rows = struct.unpack_from("<%dH" % (cw * ch), data, off + 12)
    off += blen
    # Pixel block: u32 length, RECT {x,y,w,h}, then the packed nibbles.
    (plen,) = struct.unpack_from("<I", data, off)
    _px, _py, iw, ih = struct.unpack_from("<HHHH", data, off + 4)
    pix = data[off + 12:off + plen]
    if len(pix) < iw * 2 * ih:
        raise ValueError("TIM pixel block truncated (%d < %d)"
                         % (len(pix), iw * 2 * ih))
    return list(rows), list(pix), iw, ih, cw, ch


def main():
    args = _log_setup(sys.argv[1:])
    out = args[1] if len(args) > 1 else None
    # the sibling default (extract_acid_tim.py): the repo's input/ENBAN.TIM
    tim_path = args[0] if args else os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "input", "ENBAN.TIM")
    if not os.path.exists(tim_path):
        log.error("ENBAN.TIM not found at %s — the VERBATIM sheet has "
                  "no procedural fallback (pass the rip's TIM/ENBAN.TIM "
                  "explicitly)", tim_path)
        return 2
    if out and os.path.abspath(out) == os.path.abspath(tim_path):
        log.error("refusing: the out path IS the input TIM "
                  "(never clobber the source asset)")
        return 2
    # W89-b A2 (the refuse-guard): the implicit VERBATIM default only
    # writes when the checked-in header exists at that path.
    if out is None:
        out = "src/ufo_tim_data.h"
        if not os.path.exists(out):
            raise SystemExit("refusing: %s does not exist — run from the "
                             "repo root or pass an explicit out path" % out)
    data = open(tim_path, "rb").read()
    clut, pix, iw, ih, cw, ch = parse_tim(data)
    if iw != W // 4 or ih != H:
        log.warning("ENBAN.TIM is %dx%d texels (expect %dx%d) — emitting "
                    "as-is", iw * 4, ih, W, H)
    # sheet texel (u, v) -> the nibble (low nibble = even u, TimFile packing)
    # iw is the DIM width in HALFWORDS (parse_tim): one 4bpp row is iw*2
    # BYTES = iw*4 texels (2 per byte), so the byte loop must run over
    # iw*2 — the WHOLE row (capped at the fixed W-texel table for the
    # off-spec warning path), never just its first iw bytes (the audit
    # half-decode: iw bytes = W/2 texels left the right half all-zero).
    idx = [[0] * W for _ in range(H)]
    for v in range(min(ih, H)):
        row = pix[v * iw * 2:(v + 1) * iw * 2]
        for ub in range(min(iw * 2, W // 2)):
            idx[v][ub * 2] = row[ub] & 0xF
            idx[v][ub * 2 + 1] = row[ub] >> 4
    if out is None:
        log.info("no out path — writing to stdout")
        outw = sys.stdout
    else:
        outw = open(out, "w")
    nclut = min(cw * ch, 16)   # ONE row of 16 entries (cw=16, ch=1)
    p = outw.write
    p("/* ufo_tim_data.h — ENBAN.TIM VERBATIM (the UFO family sheet, 4bpp,\n")
    p(" * uploaded at VRAM (896,0) page 12 (page-local u 128), CLUT row\n")
    p(" * (768,128)).\n")
    shown = tim_path.replace(os.getcwd() + os.sep, "")
    p(" * Source: %s (the engine disc file TIM/ENBAN.TIM,\n" % shown)
    p(" * FILE_TIM_ENBAN_TIM, the five Channeling-Stone cutscene loads —\n")
    p(" * map1_s03.c:1479 / map4_s05.c:360 / map5_s01.c:830 /\n")
    p(" * map6_s01_2.c:724 / map6_s02_2.c:423).\n")
    p(" * Generated by tools/extract_ufo_tim.py — do not edit by hand.\n")
    p(" * Layout: g_ufoTimIdx[v][u] = the 4bpp nibble index at SHEET texel\n")
    p(" * (u, v) = (page-12 u - 128, v) — the VRAM (896,0) upload origin;\n")
    p(" * low nibble = even u (TIM packing). g_ufoTimClut[k] = the raw\n")
    p(" * 15-bit CLUT entry (bit 15 = STP) of the ONE row at (768, 128).\n")
    p(" * Regions: TWO 128x64 sprite frames stacked — v 0..63 (polyV 0) and\n")
    p(" * v 64..127 (polyV 64), selected per quad by (Rng_GenerateUInt(0,1)\n")
    p(" * == 0) << 6 (ufo.c:112-117).\n")
    p(" * The SH1X.ufoTex EXTRAs (W149 ripper) OVERRIDE this at load.\n")
    p(" */\n")
    p("static const unsigned char g_ufoTimIdx[%d][%d] = {\n" % (H, W))
    for v in range(H):
        p("    {" + ",".join(str(idx[v][u]) for u in range(W)) + "},\n")
    p("};\n\n")
    p("static const unsigned short g_ufoTimClut[%d] = {\n" % nclut)
    for k in range(nclut):
        p("    0x%04X%s\n" % (clut[k] & 0xFFFF, "," if k + 1 < nclut else ""))
    p("};\n")
    if outw is not sys.stdout:
        outw.close()
    log.info("wrote %s (%dx%d texels, %d CLUT entries)",
             out if out else "stdout", W, H, nclut)
    return 0


if __name__ == "__main__":
    sys.exit(main())
