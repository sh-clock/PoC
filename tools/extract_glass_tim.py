#!/usr/bin/env python3
"""extract_glass_tim.py — the GLASS.TIM effect sheet for the glass particle
family (src/maps/common/particles/glass.c), emitted as a C header
(glass_tim_data.h) for embedding into fog_poc. Mirrors extract_fire_tim.py.

Ground truth (silent-hill-decomp):
  - Map_EffectTexturesLoad env_effects.c:130-135 + :197-198 (the MAP0_S01 row,
    EffectTextureFlag_Glass = 1 << 1 while Savegame_EventFlagGet(EventFlag_47)
    is UNSET — the cafe Air Screamer cutscene breaks the window):
      D_800A908C.v = 0; clutY = 0;
      Fs_QueueStartReadTim(FILE_TIM_GLASS_TIM, ..., &D_800A908C)
    D_800A908C (data.c:113, NTSC) = { tPage {0, 13}, u 0, v 0, clutX 224,
    clutY 0 }. Fs_QueuePostLoadTim (fs_queue.c:651-661) relocates the image
    to (u + (tPage[1] & 0xF) * 64, v + ((tPage[1] << 4) & 0x100)) = VRAM
    (832, 0) — 4bpp texture page 13 (tpage attribute X = 13) — and the CLUT to
    (224, 0). MAP7_S01 reloads the same TIM (map7_s01_2.c:905).
  - The draw (sharedFunc_800CD1F8_0_s01, glass.c:273-280) addresses the sheet
    through the packed UV/tpage stores of field_B (u8 = 0x80 + 16*k + r):
        u0 = (field_B & 3) << 4            -> u  = 0 / 16 / 32 / 48
        v0 = ((field_B << 10) & 0x3000) >> 8 -> v  = 0 / 16 / 32 / 48
        u1 = u0 + 15, v1 = v0; u2 = u0, v2 = v0 + 15; u3 = u0 + 15, v3 = v0 + 15
        clut = 0x000E (VRAM (224, 0)) in the u0 store — ONE row
        tpage = 0x002D (X 13, ABR-1 = B + F, 4bpp) in the u1 store
    i.e. a 4x4 grid of 16x16-texel shard sprites on a 64x64 sheet; the sprite
    cell is the random low nibble r = Rng_GenerateUInt(0, 15) of field_B
    (glass.c:134): bits 0-1 the column, bits 2-3 the row.

Modes:
  1. VERBATIM:  python3 tools/extract_glass_tim.py <path/GLASS.TIM> [src/glass_tim_data.h]
     decodes the original 4bpp CLUT TIM (low nibble = even u, TimFile layout)
     into g_glassTimIdx[64][64] + g_glassTimClut[16] (raw 15-bit + STP), the
     top-left 64x64 texels of the image and CLUT row 0 (the only row the
     prim addresses).
  2. FALLBACK (no TIM argument — the state of this repo's input/ set, which
     carries no GLASS.TIM): a DOCUMENTED procedural stand-in sheet with the
     same layout — 16 shard sprites (an irregular translucent sliver per
     cell, a pale blue-white body with a brighter rim and a dark edge), one
     16-entry CLUT (0 = transparent 0x0000, 1..15 a cool gray -> white ramp
     with STP set, the fire sheet's convention). It is NOT the original art;
     it exists so the glass driver's geometry, blending and physics can be
     exercised before the real TIM is ripped. A future SH1X.glassTex EXTRAs
     block can OVERRIDE these defaults at load exactly like fireTex /
     waterTex.

Output safety (V1-A4 — the W89-b THE-REMAINS-5 class closed for glass too,
the fire extractor's pattern): with NO TIM argument and NO explicit out
path, the FALLBACK sheet goes to stdout and the status line to stderr — it
must never rewrite src/glass_tim_data.h in place (the old default; benign
ONLY because the committed header IS the deterministic fallback sheet — any
future fallback-art change would silently diverge the header, and a CWD
other than the repo root would scatter a src/glass_tim_data.h anywhere).
The FALLBACK takes ZERO TIM arguments, so the positional out (arg 2, which
requires a TIM first) can never reach it — a minimal -o/--out PATH option
(no argparse) gives the fallback an explicit target; it wins over the
positional out. In the FALLBACK branch an EXISTING target is refused
outright (w89-g's belt-and-braces guard: pick a fresh path, or remove the
file first; `-` means stdout and is never a file). The VERBATIM default
(src/glass_tim_data.h) is unchanged. Regen/proof of the committed header:
  python3 tools/extract_glass_tim.py | cmp - src/glass_tim_data.h
(the committed header IS the fallback sheet — byte-identical by construction).
"""

import logging
import os
import struct
import sys

log = logging.getLogger("extract_glass_tim")

W, H = 64, 64


def parse_tim(data):
    if len(data) < 8:
        raise ValueError("TIM too small")
    magic, flag = struct.unpack_from("<II", data, 0)
    if magic != 0x10:
        raise ValueError("not a TIM (magic %08x)" % magic)
    bpp = flag & 3
    if bpp != 0:
        raise ValueError("GLASS.TIM must be 4bpp (bpp field %d)" % bpp)
    if not (flag & 0x08):
        raise ValueError("TIM has no CLUT")
    off = 8
    # PsyQ TIM block header (verbatim, the acid extractor's proven layout
    # — TimFile/lm.ksy agree): len(4) x(2) y(2) w(2) h(2) = 12 bytes, then
    # the data.  The old `off + 12` read took (cw, ch) from the FIRST TWO
    # CLUT ENTRIES (offsets 20/22 are the block's DATA, not its header), so
    # the VERBATIM path crashed on every real GLASS.TIM (struct.error) and
    # had never run — the committed header is the FALLBACK sheet.
    (blen, _cx, _cy, cw, ch) = struct.unpack_from("<IHHHH", data, off)
    clut = []
    for r in range(ch):
        clut.append(list(struct.unpack_from("<%dH" % cw, data, off + 12 + r * cw * 2)))
    off = 8 + blen
    pw, ph = struct.unpack_from("<HH", data, off + 8)
    pix_off = off + 12
    pixels = []
    for y in range(ph):
        words = struct.unpack_from("<%dH" % pw, data, pix_off + y * pw * 2)
        row = []
        for w in words:
            row += [w & 0xF, (w >> 4) & 0xF, (w >> 8) & 0xF, (w >> 12) & 0xF]
        pixels.append(row)
    # the image width is the IMAGE block's halfword width * 4 (pw), NOT the
    # CLUT block's cw*4 (the fire extractor's twin bug — see the fix note
    # there; this file only passed its gate by coincidence 16*4 == 64).
    return pixels, clut, pw * 4, ph


def emit(idx, clut, note, out_path):
    lines = []
    lines.append("/* %s" % note)
    lines.append(" * Generated by tools/extract_glass_tim.py — do not edit by hand.")
    lines.append(" * Layout: g_glassTimIdx[v][u] = the 4bpp nibble index at SHEET texel")
    lines.append(" * (u, v) = (VRAM x - 832, VRAM y) — the D_800A908C upload origin (tpage")
    lines.append(" * 13, (0, 0)); low nibble = even u (TIM packing). g_glassTimClut[k] =")
    lines.append(" * the raw 15-bit CLUT entry (bit 15 = STP) of CLUT row (224, 0) — the")
    lines.append(" * single row the glass prim's clut attribute 0x000E addresses.")
    lines.append(" * Regions: a 4x4 grid of 16x16-texel shard sprites — cell (col, row) =")
    lines.append(" * (r & 3, r >> 2) of the spawn's random nibble r (glass.c:134/:273-280).")
    lines.append(" * A future SH1X.glassTex EXTRAs block can OVERRIDE these at load. */")
    lines.append("static const unsigned char g_glassTimIdx[%d][%d] = {" % (H, W))
    for v in range(H):
        lines.append("    {" + ",".join(str(x) for x in idx[v]) + "},")
    lines.append("};")
    lines.append("static const unsigned short g_glassTimClut[16] = {")
    lines.append("    " + ",".join("0x%04X" % (c & 0xFFFF) for c in clut[:16]) + ",")
    lines.append("};")
    # V1-A4 (the W89-b rule): "-" = sys.stdout — NEVER open the /dev/stdout
    # symlink in "w" mode for this (a redirected stdout is a REGULAR file:
    # "w"'s O_TRUNC then clobbers the earlier bytes of the same stream's
    # buffered writes).  An explicit "/dev/stdout" is the same target and
    # also goes through sys.stdout (POSIX-correct; /dev/stdout is a
    # non-portable symlink).
    if out_path in ("-", "/dev/stdout"):
        sys.stdout.write("\n".join(lines) + "\n")
    else:
        with open(out_path, "w") as f:
            f.write("\n".join(lines) + "\n")


def fallback():
    # --- the one CLUT row: 0 = fully transparent (0x0000), 1..15 a cool
    # gray -> pale cyan -> white ramp (STP set, the fire sheet's convention).
    # The engine modulates the texel by the prim color (F = texel * prim >> 7)
    # where the prim is the fog/tint depth-cue color (func_80055A90), so the
    # sheet carries the shard's own shading only.
    ramp = [(6, 8, 10), (10, 12, 15), (14, 17, 21), (18, 21, 26), (22, 26, 31),
            (25, 29, 31), (28, 31, 31), (31, 31, 31), (31, 31, 31), (24, 28, 31),
            (20, 24, 29), (16, 20, 26), (12, 15, 20), (9, 11, 15), (5, 7, 9)]
    clut = [0] + [0x8000 | (b << 10) | (g << 5) | r for (r, g, b) in ramp]
    idx = [[0] * W for _ in range(H)]

    def hashf(x, y, s):   # deterministic 0..1 noise (fallback art only)
        h = (x * 374761393 + y * 668265263 + s * 2147483647) & 0xFFFFFFFF
        h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
        return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0

    def shard(ox, oy, seed):
        # one 16x16 cell: an irregular triangular sliver with a dark edge
        # (1..3), a pale body (6..11) and a bright highlight facet (12..14)
        cx, cy = 7.5 + (hashf(seed, 1, 3) - 0.5) * 3.0, 7.5 + (hashf(seed, 2, 3) - 0.5) * 3.0
        base = hashf(seed, 3, 5) * 6.283
        angs = [base, base + 2.09 + 0.8 * (hashf(seed, 4, 5) - 0.5),
                base + 4.19 + 0.8 * (hashf(seed, 5, 5) - 0.5)]
        rads = [5.5 + 2.5 * hashf(seed, 6 + k, 7) for k in range(3)]
        pts = [(cx + rads[k] * __import__("math").cos(a), cy + rads[k] * __import__("math").sin(a))
               for k, a in enumerate(angs)]
        def inside(px, py):
            # barycentric on the 3-gon; returns (in, edgeDist, u, v)
            (x0, y0), (x1, y1), (x2, y2) = pts
            d = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
            if abs(d) < 1e-9:
                return False, 99.0, 0.0, 0.0
            a = ((y1 - y2) * (px - x2) + (x2 - x1) * (py - y2)) / d
            b = ((y2 - y0) * (px - x2) + (x0 - x2) * (py - y2)) / d
            c = 1.0 - a - b
            return (a >= 0 and b >= 0 and c >= 0), min(a, b, c), a, b
        for yy in range(16):
            for xx in range(16):
                px, py = xx + 0.5, yy + 0.5
                ok, e, a, b = inside(px, py)
                if not ok:
                    # a 1-texel dark outline just outside the sliver (edge glint)
                    ok2, e2, _, _ = inside(px + 0.9, py)
                    ok3, e3, _, _ = inside(px - 0.9, py)
                    ok4, e4, _, _ = inside(px, py + 0.9)
                    ok5, e5, _, _ = inside(px, py - 0.9)
                    if ok2 or ok3 or ok4 or ok5:
                        idx[oy + yy][ox + xx] = 2
                    continue
                # the rim: dark edge (3..4), then the body, a bright facet
                if e < 0.12:
                    k = 3
                else:
                    n = hashf(xx, yy, seed)
                    k = 6 + int(round(3.0 * n))
                    # a highlight facet along one side of the sliver
                    if a < 0.35 and e > 0.2:
                        k = 12 + int(round(2.0 * hashf(yy, xx, seed + 9)))
                    elif b < 0.3 and e > 0.25:
                        k = 10 + int(round(2.0 * n))
                    # a few interior cracks (transparent holes) for the
                    # broken-glass look
                    if hashf(xx * 3, yy * 5, seed + 13) < 0.06 and e > 0.3:
                        k = 0
                idx[oy + yy][ox + xx] = k

    for r in range(16):
        shard((r & 3) * 16, (r >> 2) * 16, 100 + r * 7)
    return idx, clut


def main():
    # V1-A4 (the fire tool's pattern): the FALLBACK takes ZERO TIM
    # arguments, so the positional out (arg 2, which requires a TIM first)
    # could never reach it — a minimal -o/--out PATH option (no argparse)
    # gives the fallback an explicit target; it wins over the positional out.
    args = sys.argv[1:]
    opt_out = None
    pos = []
    i = 0
    while i < len(args):
        if args[i] in ("-o", "--out"):
            if i + 1 >= len(args):
                raise SystemExit("%s needs an output path" % args[i])
            opt_out = args[i + 1]
            i += 2
        elif args[i] in ("-v", "--verbose"):
            log.setLevel(logging.INFO)
            i += 1
        elif args[i] in ("-vv", "--debug"):
            log.setLevel(logging.DEBUG)
            i += 1
        else:
            pos.append(args[i])
            i += 1
    args = pos
    # log law (W155): the -v/-vv loop above already set the level; default
    # WARNING (quiet success), -v INFO, -vv DEBUG.
    logging.basicConfig(
        level=(log.getEffectiveLevel()
                if log.level != logging.NOTSET else logging.WARNING),
        format="%(levelname)s %(message)s")
    out = opt_out if opt_out is not None else (args[1] if len(args) > 1 else None)
    if args:
        pixels, clut, w, h = parse_tim(open(args[0], "rb").read())
        if w < W or h < H or len(clut) < 1 or len(clut[0]) < 16:
            raise SystemExit("GLASS.TIM is %dx%d clut %dx%d — smaller than the addressed %dx%d sheet"
                             % (w, h, len(clut), len(clut[0]) if clut else 0, W, H))
        # the VERBATIM default (unchanged): src/glass_tim_data.h
        if out is None:
            out = "src/glass_tim_data.h"
        idx = [[pixels[v][u] for u in range(W)] for v in range(H)]
        row = [clut[0][k] & 0xFFFF for k in range(16)]
        note = ("glass_tim_data.h — GLASS.TIM VERBATIM (the glass effect sheet, 4bpp,\n"
                " * uploaded at VRAM (832,0) tpage 13, CLUT row (224,0); the top-left\n"
                " * 64x64 texels the prim addresses).")
    else:
        idx, row = fallback()
        # V1-A4 (the W89-b THE-REMAINS-5 class closed for glass): the no-arg
        # FALLBACK used to rewrite src/glass_tim_data.h in place — with no
        # explicit out path it goes to stdout ("-", status to stderr).
        if out is None:
            out = "-"
            log.warning("no GLASS.TIM given — emitting the FALLBACK sheet "
                        "to stdout (the committed src/glass_tim_data.h IS "
                        "this sheet; pass an explicit -o/--out path to "
                        "write a file, or the GLASS.TIM path for the "
                        "VERBATIM sheet)")
        # V1-A2 (w89-g's refuse-guard, composed per V9): the defaulting
        # above runs FIRST so the guard never sees the deferred None, and a
        # stdout target is never a file — os.path.exists("/dev/stdout") is
        # True on Linux, so BOTH aliases are exempt or the guard would refuse
        # stdout.
        if out not in ("-", "/dev/stdout") and os.path.exists(out):
            raise SystemExit(
                "refusing to overwrite '%s' with the FALLBACK sheet (no GLASS.TIM "
                "given); a procedural stand-in must never replace an existing file "
                "— pick a fresh output path or remove the existing file first" % out)
        note = ("glass_tim_data.h — GLASS.TIM FALLBACK SHEET (the original GLASS.TIM is\n"
                " * not in this repo's input/ set). PROCEDURAL STAND-IN, not the game\n"
                " * art: same 64x64 4bpp layout (4x4 grid of 16x16 shard cells) + the\n"
                " * one CLUT row the engine addresses (see tools/extract_glass_tim.py).\n"
                " * Override: a SH1X.glassTex EXTRAs block or re-run the tool with the\n"
                " * original GLASS.TIM.")
    emit(idx, row, note, out)
    # V1-A1: when the header itself went to stdout, the status line must go
    # to STDERR (a redirected run must stay pure compilable C).
    log.info("wrote %s (%s)", "stdout" if out in ("-", "/dev/stdout") else out,
             "verbatim GLASS.TIM" if args else "FALLBACK sheet")


if __name__ == "__main__":
    main()
